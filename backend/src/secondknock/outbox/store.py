"""The outbox in Postgres. Every method is one short transaction, and none calls the courier.

    queued -> in_flight -> settled       verified
                        -> rejected      refused; the later writes of the decision are dropped
                        -> unknown       tried again later with the same key and body
                        -> queued        nothing was written; tried again later
                        -> handed_over   a person decides

If the customer takes a write back (`withdraw`), what happens depends on whether it may have
left us:

    queued, never sent         -> dropped, in the transaction that stores the customer's message
    may be with the courier    -> marked with Trouble.WITHDRAWN. It keeps its state and is never
                                  sent again, only looked up, until we know: settled (too late)
                                  or dropped. If nobody can find out, a person gets it.

Two decisions of one conversation can wait here together, and the second one builds on the first:
- if a new address or the online payment fails, a booking confirmed after it is dropped. Else a
  van would go to an address that the customer called wrong;
- if the customer goes back to something that they took back too late, it is done already. The
  writer looks before it sends (`Claim.may_be_done`), so that the courier is not asked twice.

Both sides take the same lock: `claim` before anything is sent, and `withdraw`. So a write is
either dropped before it can be claimed, or marked while the claim is running. The writer looks
for the mark once more right before each request leaves (`is_wanted`), because it may have waited
a minute for the courier's limit.

One process at a time works on a shipment's queue: it takes an advisory lock for the length of
a transaction, and a claim on the row for the length of a courier call.
"""

import uuid
from collections.abc import AsyncIterator, Collection, Sequence
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import StrEnum
from typing import Any

from sqlalchemy import ColumnElement, and_, case, exists, func, select, update
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from secondknock.contracts import WriteIntent, WriteOp
from secondknock.db.engine import session_factory
from secondknock.db.models import (
    Actor,
    Conversation,
    OutboxState,
    OutboxWrite,
    Shipment,
    TimelineEvent,
)
from secondknock.decisions.state import in_order
from secondknock.tms.errors import RejectCode
from secondknock.tms.limiter import ReadTime

# Each round is one claim, and holds up to five HTTP attempts of the courier client. With
# these pauses, twelve rounds take about half an hour. Then a person looks at it.
MAX_ROUNDS = 12
FIRST_PAUSE_SECONDS = 5
LONGEST_PAUSE_SECONDS = 300
# The API sends a new decision, and tells its outcome, within moments. The worker steps in only
# after this time, so the two do not race on every decision.
GRACE = timedelta(seconds=15)

UNFINISHED = (OutboxState.QUEUED, OutboxState.IN_FLIGHT, OutboxState.UNKNOWN)


class OutboxEvent(StrEnum):
    """Kinds of timeline events. The same names are used in the log."""

    QUEUED = "write_queued"
    SENT = "write_sent"  # one round; saved before the call, so that a crash leaves a trace
    DELAYED = "write_delayed"  # the courier could not be reached, nothing was written
    UNKNOWN = "write_unknown"
    SETTLED = "write_settled"
    REFUSED = "write_refused"
    DROPPED = "write_dropped"
    HANDED_OVER = "write_handed_over"
    WITHDRAWN = "write_withdrawn"  # taken back by the customer, but it may be with the courier


class Trouble(StrEnum):
    """Why a write is not finished, or why a person got it. Stored beside the reject codes."""

    NO_ANSWER = "NO_ANSWER"
    MISMATCH = "MISMATCH"
    UNAVAILABLE = "UNAVAILABLE"
    NOT_FOUND = "NOT_FOUND"
    UNAUTHORIZED = "UNAUTHORIZED"
    NO_API_KEY = "NO_API_KEY"
    WRONG_SHIPMENT = "WRONG_SHIPMENT"
    # The customer took it back. Stays on the row in every state but "handed_over".
    WITHDRAWN = "WITHDRAWN"
    # What it builds on, a new address or the online payment, was not done. So it was never sent.
    EARLIER_FAILED = "EARLIER_FAILED"


# --- the outcome of a decision, for the engine ------------------------------------------


@dataclass(frozen=True, slots=True)
class Settled:
    """The courier has confirmed every write of the decision."""

    decision_id: uuid.UUID


@dataclass(frozen=True, slots=True)
class Refused:
    """The courier refused `op`. Earlier writes of the decision are confirmed, later ones
    were dropped."""

    decision_id: uuid.UUID
    op: WriteOp
    code: RejectCode


@dataclass(frozen=True, slots=True)
class Unresolved:
    """At least one write is not confirmed, so nobody may say "booked".

    With `handed_over` this is final and a person decides. Without it, the worker goes on.
    """

    decision_id: uuid.UUID
    handed_over: bool


@dataclass(frozen=True, slots=True)
class Withdrawn:
    """At least one write was taken back by the customer, or dropped because an earlier decision
    failed. Nothing of the decision is open any more.

    The courier confirmed `done`, and nothing else happened. `too_late` is the part of `done`
    that the customer had taken back by then.
    """

    decision_id: uuid.UUID
    done: tuple[WriteOp, ...]
    too_late: tuple[WriteOp, ...]


type Result = Settled | Refused | Unresolved | Withdrawn


@dataclass(frozen=True, slots=True)
class TakenBack:
    """One write that the customer does not want any more, in a decision that is still open."""

    decision_id: uuid.UUID
    write: WriteIntent
    # True if this call took it back, False if an earlier one did.
    is_new: bool
    # True if it may be with the courier, so that it can still turn out to be done.
    in_doubt: bool


@dataclass(frozen=True, slots=True)
class Report:
    tenant_id: uuid.UUID
    conversation_id: str
    result: Result

    @property
    def is_final(self) -> bool:
        return not isinstance(self.result, Unresolved) or self.result.handed_over


# --- one round, for the writer ----------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Queue:
    """The writes of one shipment. They go to the courier one at a time, in order."""

    tenant_id: uuid.UUID
    shipment_id: uuid.UUID
    awb: str


@dataclass(frozen=True, slots=True)
class Claim:
    """The right to send one row until the claim runs out."""

    row_id: uuid.UUID
    token: uuid.UUID
    write: WriteIntent
    key: uuid.UUID
    # True if an earlier round may have written, whatever this round is told.
    in_doubt: bool
    since: datetime
    # The customer took it back: find out what happened, and never send it again.
    withdrawn: bool = False
    # The courier did the same for an earlier decision, and nothing has replaced it since.
    may_be_done: bool = False


@dataclass(frozen=True, slots=True)
class Wait:
    """Nothing to send now. `seconds` is None if another process is sending."""

    seconds: float | None


@dataclass(frozen=True, slots=True)
class Settle:
    confirmation: dict[str, Any]
    replayed: bool | None = None  # None: proved by a read


@dataclass(frozen=True, slots=True)
class Refuse:
    code: str


@dataclass(frozen=True, slots=True)
class Delay:
    """Certainly not written, now or before."""


@dataclass(frozen=True, slots=True)
class Drop:
    """The customer took it back, and the courier shows that it did not happen."""


@dataclass(frozen=True, slots=True)
class Doubt:
    trouble: str
    evidence: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class HandOver:
    trouble: str
    evidence: dict[str, Any] = field(default_factory=dict)
    nothing_written: bool = False


type Outcome = Settle | Refuse | Delay | Drop | Doubt | HandOver


class Store:
    """Every time comparison uses `read_time`, by default the database's clock, as in the
    limiter: the API and the worker may run on machines whose clocks differ."""

    def __init__(self, engine: AsyncEngine, read_time: ReadTime) -> None:
        self._sessions = session_factory(engine)
        self._read_time = read_time

    async def enqueue(
        self,
        session: AsyncSession,
        conversation_id: str,
        shipment_id: uuid.UUID,
        writes: Sequence[WriteIntent],
    ) -> uuid.UUID:
        if not writes or tuple(writes) != in_order({write.op: write for write in writes}):
            raise ValueError("a decision needs writes in courier order, each action once")
        # Also refuses a conversation about another shipment.
        found = select(Conversation.tenant_id).where(
            Conversation.id == conversation_id, Conversation.shipment_id == shipment_id
        )
        tenant_id = (await session.scalars(found)).one()
        now = await self._now(session)
        decision_id = uuid.uuid4()
        for position, write in enumerate(writes):
            row = OutboxWrite(
                id=uuid.uuid4(),
                tenant_id=tenant_id,
                conversation_id=conversation_id,
                shipment_id=shipment_id,
                decision_id=decision_id,
                position=position,
                op=write.op.value,
                payload=dict(write.payload),
                idempotency_key=uuid.uuid4(),
                state=OutboxState.QUEUED.value,
                attempts=0,
                next_try_at=now + GRACE,
            )
            session.add(row)
            # One by one, because the queue is sorted by the number each insert gets.
            await session.flush()
            _note(session, row, OutboxEvent.QUEUED, Actor.BOT)
        await session.flush()
        # A failure that the customer has not heard of yet counts for this decision too. The engine
        # calls `hurry` first, which locks the queue, so no failure can be saved unseen meanwhile.
        failed = (
            select(OutboxWrite)
            .where(
                OutboxWrite.conversation_id == conversation_id,
                OutboxWrite.reported_at.is_(None),
                OutboxWrite.op.in_(_BOOKINGS_BUILD_ON),
                OutboxWrite.state.in_((OutboxState.REJECTED, OutboxState.HANDED_OVER)),
            )
            .order_by(OutboxWrite.seq)
            .execution_options(populate_existing=True)
        )
        for row in (await session.scalars(failed)).all():
            await _drop_bookings_after(session, row, now)
        await session.flush()
        return decision_id

    async def hurry(self, session: AsyncSession, shipment_id: uuid.UUID) -> None:
        await _lock_queue(session, shipment_id)
        soon = await self._now(session) + timedelta(seconds=FIRST_PAUSE_SECONDS)
        await session.execute(
            update(OutboxWrite)
            .where(
                OutboxWrite.shipment_id == shipment_id,
                OutboxWrite.state.in_(UNFINISHED),
                OutboxWrite.attempts > 0,
                OutboxWrite.next_try_at > soon,
            )
            .values(next_try_at=soon)
            .execution_options(synchronize_session=False)
        )

    async def withdraw(
        self,
        session: AsyncSession,
        conversation_id: str,
        shipment_id: uuid.UUID,
        ops: Collection[WriteOp],
    ) -> list[TakenBack]:
        await self.hurry(session, shipment_id)
        now = await self._now(session)
        query = (
            select(OutboxWrite)
            .where(
                OutboxWrite.conversation_id == conversation_id,
                OutboxWrite.shipment_id == shipment_id,
                OutboxWrite.reported_at.is_(None),
            )
            .order_by(OutboxWrite.seq)
            # Another process may have changed them before we got the lock.
            .execution_options(populate_existing=True)
        )
        rows = (await session.scalars(query)).all()
        new = set()
        for row in rows:
            # A STOP is never taken back.
            wanted = row.op in ops and row.op != WriteOp.OPT_OUT
            if not wanted or row.state not in UNFINISHED or _is_withdrawn(row):
                continue
            new.add(row.id)
            if row.state == OutboxState.QUEUED and row.in_doubt_since is None:
                _drop_withdrawn(session, row, now)
                continue
            row.error_code = Trouble.WITHDRAWN
            _note(session, row, OutboxEvent.WITHDRAWN, Actor.CUSTOMER)
        await session.flush()
        return [
            TakenBack(
                row.decision_id,
                WriteIntent(WriteOp(row.op), row.payload),
                is_new=row.id in new,
                in_doubt=row.state != OutboxState.DROPPED,
            )
            for row in rows
            if _is_withdrawn(row)
        ]

    async def is_wanted(self, claim: Claim) -> bool:
        """False if the customer took the write back after this claim began."""
        query = select(OutboxWrite.error_code).where(OutboxWrite.id == claim.row_id)
        async with self._sessions() as session:
            return await session.scalar(query) != Trouble.WITHDRAWN

    async def find_queue(self, conversation_id: str) -> Queue:
        same_shipment = and_(
            Conversation.tenant_id == Shipment.tenant_id, Conversation.shipment_id == Shipment.id
        )
        query = (
            select(Shipment.tenant_id, Shipment.id, Shipment.awb)
            .join(Conversation, same_shipment)
            .where(Conversation.id == conversation_id)
        )
        async with self._sessions() as session:
            tenant_id, shipment_id, awb = (await session.execute(query)).one()
            return Queue(tenant_id, shipment_id, awb)

    async def claim(
        self, queue: Queue, seconds: float, conversation_id: str | None = None
    ) -> Claim | Wait | None:
        """Take the next write of the queue for `seconds`. None means there is nothing left,
        for this conversation if one is given."""
        async with self._locked(queue) as (session, now):
            while True:
                if conversation_id and not await _has_unfinished(session, queue, conversation_id):
                    return None
                row = await _head(session, queue)
                if row is None:
                    return None
                ready_at = _ready_at(row)
                if ready_at is not None and ready_at > now:
                    busy = row.state == OutboxState.IN_FLIGHT
                    return Wait(None if busy else (ready_at - now).total_seconds())
                if row.attempts < MAX_ROUNDS:
                    break
                # The process died in the last round, so that round could not give up itself.
                trouble = row.error_code or Trouble.NO_ANSWER
                if _is_withdrawn(row):
                    trouble = Trouble.NO_ANSWER
                await _hand_over(session, row, now, HandOver(trouble))
                await session.flush()

            in_doubt = row.in_doubt_since is not None
            since = row.in_doubt_since or now
            token = uuid.uuid4()
            row.in_doubt_since = since
            row.state = OutboxState.IN_FLIGHT.value
            row.attempts += 1
            row.claimed_until = now + timedelta(seconds=seconds)
            row.claim_token = token
            _note(session, row, OutboxEvent.SENT, Actor.SYSTEM, {"attempt": row.attempts})
            return Claim(
                row.id,
                token,
                WriteIntent(WriteOp(row.op), row.payload),
                row.idempotency_key,
                in_doubt,
                since,
                withdrawn=_is_withdrawn(row),
                may_be_done=await _may_be_done(session, row),
            )

    async def save(self, queue: Queue, claim: Claim, outcome: Outcome) -> OutboxEvent | None:
        """Save how a round ended. None means that the claim ran out and another process has
        taken the row: its result counts, and ours is thrown away."""
        async with self._locked(queue) as (session, now):
            mine = select(OutboxWrite).where(
                OutboxWrite.tenant_id == queue.tenant_id,
                OutboxWrite.id == claim.row_id,
                OutboxWrite.claim_token == claim.token,
            )
            row = await session.scalar(mine)
            if row is None:
                return None
            return await _apply(session, row, now, outcome)

    async def due(self, limit: int) -> list[Queue]:
        """Queues whose next write waits for the worker."""
        # Not _ready_at: a new row is left to the API for a moment.
        due_at = case(
            (OutboxWrite.state == OutboxState.IN_FLIGHT, OutboxWrite.claimed_until),
            else_=OutboxWrite.next_try_at,
        )
        place = func.row_number().over(
            partition_by=(OutboxWrite.tenant_id, OutboxWrite.shipment_id), order_by=_QUEUE_ORDER
        )
        head = (
            select(
                OutboxWrite.tenant_id,
                OutboxWrite.shipment_id,
                due_at.label("due_at"),
                place.label("place"),
            )
            .where(OutboxWrite.state.in_(UNFINISHED))
            .subquery()
        )
        same_shipment = and_(
            head.c.tenant_id == Shipment.tenant_id, head.c.shipment_id == Shipment.id
        )
        async with self._sessions() as session:
            now = await self._now(session)
            rows = await session.execute(
                select(Shipment.tenant_id, Shipment.id, Shipment.awb)
                .join(head, same_shipment)
                .where(head.c.place == 1, head.c.due_at <= now)
                .order_by(head.c.due_at)
                .limit(limit)
            )
            return [Queue(tenant_id, shipment_id, awb) for tenant_id, shipment_id, awb in rows]

    async def conversation_reports(self, conversation_id: str) -> list[Report]:
        async with self._sessions() as session:
            return await _reports(session, OutboxWrite.conversation_id == conversation_id)

    async def queue_reports(self, queue: Queue) -> list[Report]:
        async with self._sessions() as session:
            return await _reports(
                session,
                OutboxWrite.tenant_id == queue.tenant_id,
                OutboxWrite.shipment_id == queue.shipment_id,
            )

    async def forgotten_reports(self, limit: int) -> list[Report]:
        """Decisions that finished a while ago and that the customer has not been told about."""
        async with self._sessions() as session:
            now = await self._now(session)
            finished_at = func.max(OutboxWrite.finished_at)
            decisions = (
                select(OutboxWrite.decision_id)
                .where(OutboxWrite.reported_at.is_(None))
                .group_by(OutboxWrite.decision_id)
                .having(func.bool_and(OutboxWrite.state.not_in(UNFINISHED)))
                .having(finished_at <= now - GRACE)
                .order_by(finished_at)
                .limit(limit)
            )
            return await _reports(session, OutboxWrite.decision_id.in_(decisions))

    async def mark_reported(
        self, session: AsyncSession, tenant_id: uuid.UUID, decision_id: uuid.UUID
    ) -> bool:
        query = (
            select(OutboxWrite)
            .where(OutboxWrite.tenant_id == tenant_id, OutboxWrite.decision_id == decision_id)
            .order_by(OutboxWrite.position)
            # Whoever comes second waits here, and then sees that it is done.
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        rows = (await session.scalars(query)).all()
        if not rows or any(row.state in UNFINISHED for row in rows):
            raise ValueError("only a finished decision can be reported")
        if any(row.reported_at for row in rows):
            return False
        now = await self._now(session)
        for row in rows:
            row.reported_at = now
        await session.flush()
        return True

    @asynccontextmanager
    async def _locked(self, queue: Queue) -> AsyncIterator[tuple[AsyncSession, datetime]]:
        """A transaction that no other process can have for the same queue.

        An advisory lock and not a row lock: the engine may lock the shipment while it holds
        the conversation, and we need the conversation for the timeline. That is a deadlock.
        """
        async with self._sessions.begin() as session:
            await _lock_queue(session, queue.shipment_id)
            # Read the time after getting the lock. Before it, the time could be old.
            yield session, await self._now(session)

    async def _now(self, session: AsyncSession) -> datetime:
        return await self._read_time(await session.connection())


# --- inside a transaction ---------------------------------------------------------------

# A row that may be with the courier blocks the others, even one with a lower number. That can
# happen if two decisions for one shipment were committed at the same moment.
_QUEUE_ORDER = (OutboxWrite.state == OutboxState.QUEUED, OutboxWrite.seq)


async def _lock_queue(session: AsyncSession, shipment_id: uuid.UUID) -> None:
    """Held until the transaction ends. Whoever also locks the conversation does that first."""
    name = func.hashtextextended(f"outbox:{shipment_id}", 0)
    await session.execute(select(func.pg_advisory_xact_lock(name)))


async def _head(session: AsyncSession, queue: Queue) -> OutboxWrite | None:
    query = (
        select(OutboxWrite)
        .where(
            OutboxWrite.tenant_id == queue.tenant_id,
            OutboxWrite.shipment_id == queue.shipment_id,
            OutboxWrite.state.in_(UNFINISHED),
        )
        .order_by(*_QUEUE_ORDER)
        .limit(1)
    )
    return (await session.scalars(query)).one_or_none()


async def _has_unfinished(session: AsyncSession, queue: Queue, conversation_id: str) -> bool:
    found = exists().where(
        OutboxWrite.tenant_id == queue.tenant_id,
        OutboxWrite.conversation_id == conversation_id,
        OutboxWrite.state.in_(UNFINISHED),
    )
    return bool(await session.scalar(select(found)))


def _ready_at(row: OutboxWrite) -> datetime | None:
    if row.state == OutboxState.IN_FLIGHT:
        return row.claimed_until
    return row.next_try_at if row.attempts else None


async def _apply(
    session: AsyncSession, row: OutboxWrite, now: datetime, outcome: Outcome
) -> OutboxEvent:
    row.claim_token = row.claimed_until = None
    is_last_round = row.attempts >= MAX_ROUNDS
    withdrawn = _is_withdrawn(row)
    match outcome:
        case Drop():
            return _drop_withdrawn(session, row, now)
        case Refuse() | Delay() | HandOver(nothing_written=True) if withdrawn:
            # It did not happen, and nobody wants it any more. So there is nothing left to do.
            return _drop_withdrawn(session, row, now)
        case Settle(confirmation, replayed):
            _finish(row, OutboxState.SETTLED, now)
            # The mark stays, because the customer must hear that it was too late.
            row.error_code = Trouble.WITHDRAWN if withdrawn else None
            row.in_doubt_since = None
            row.confirmation, row.replayed = confirmation, replayed
            proof = {"confirmation": confirmation}
            return _note(session, row, OutboxEvent.SETTLED, Actor.COURIER, proof)
        case Refuse(code):
            _finish(row, OutboxState.REJECTED, now)
            row.error_code, row.in_doubt_since = code, None
            _note(session, row, OutboxEvent.REFUSED, Actor.COURIER, {"code": code})
            # All of them, a STOP too: `on_rejected` puts that into the queue again.
            await _drop_later(session, row, now, spare_opt_out=False)
            await _drop_bookings_after(session, row, now)
            return OutboxEvent.REFUSED
        case HandOver():
            return await _hand_over(session, row, now, outcome)
        case Delay():
            if is_last_round:
                gave_up = HandOver(Trouble.UNAVAILABLE, nothing_written=True)
                return await _hand_over(session, row, now, gave_up)
            row.in_doubt_since = None
            _try_later(row, OutboxState.QUEUED, Trouble.UNAVAILABLE, now)
            _note(session, row, OutboxEvent.DELAYED, Actor.SYSTEM, {"code": row.error_code})
            return OutboxEvent.DELAYED
        case Doubt(trouble, evidence):
            if is_last_round:
                return await _hand_over(session, row, now, HandOver(trouble, evidence))
            _try_later(row, OutboxState.UNKNOWN, trouble, now)
            data = {"code": trouble} | _courier(evidence)
            return _note(session, row, OutboxEvent.UNKNOWN, Actor.SYSTEM, data)


async def _hand_over(
    session: AsyncSession, row: OutboxWrite, now: datetime, outcome: HandOver
) -> OutboxEvent:
    """Stop trying. `in_doubt_since` stays if it may have happened: the person must know."""
    _finish(row, OutboxState.HANDED_OVER, now)
    row.claim_token = row.claimed_until = None
    row.error_code = outcome.trouble
    if outcome.nothing_written:
        row.in_doubt_since = None
    data = {
        "code": outcome.trouble,
        "attempts": row.attempts,
        "may_have_happened": row.in_doubt_since is not None,
    }
    _note(session, row, OutboxEvent.HANDED_OVER, Actor.SYSTEM, data | _courier(outcome.evidence))
    # Nobody puts a STOP into the queue again after this, so it still goes to the courier.
    await _drop_later(session, row, now, spare_opt_out=True)
    await _drop_bookings_after(session, row, now)
    return OutboxEvent.HANDED_OVER


async def _drop_later(
    session: AsyncSession, row: OutboxWrite, now: datetime, *, spare_opt_out: bool
) -> None:
    query = (
        select(OutboxWrite)
        .where(
            OutboxWrite.tenant_id == row.tenant_id,
            OutboxWrite.decision_id == row.decision_id,
            OutboxWrite.position > row.position,
            OutboxWrite.state.in_(UNFINISHED),
        )
        .order_by(OutboxWrite.position)
    )
    for later in await session.scalars(query):
        if spare_opt_out and later.op == WriteOp.OPT_OUT:
            continue
        _finish(later, OutboxState.DROPPED, now)
        _note(session, later, OutboxEvent.DROPPED, Actor.SYSTEM)


# Without these the van would come to the wrong place, or for cash that is not there.
_BOOKINGS_BUILD_ON = (WriteOp.ADDRESS, WriteOp.PREPAID)


async def _drop_bookings_after(session: AsyncSession, failed: OutboxWrite, now: datetime) -> None:
    """Drop the bookings that later decisions of this conversation have added to a write that
    was not done, unless one of them has replaced that write too."""
    if failed.op not in _BOOKINGS_BUILD_ON:
        return
    later = and_(
        OutboxWrite.tenant_id == failed.tenant_id,
        OutboxWrite.conversation_id == failed.conversation_id,
        OutboxWrite.seq > failed.seq,
    )
    replaced = await session.scalar(
        select(func.min(OutboxWrite.seq)).where(
            later,
            OutboxWrite.op == failed.op,
            OutboxWrite.state.in_((*UNFINISHED, OutboxState.SETTLED)),
            OutboxWrite.error_code.is_distinct_from(Trouble.WITHDRAWN),
        )
    )
    query = select(OutboxWrite).where(
        later,
        OutboxWrite.op == WriteOp.REATTEMPT,
        OutboxWrite.state == OutboxState.QUEUED,
        OutboxWrite.in_doubt_since.is_(None),
    )
    if replaced is not None:
        query = query.where(OutboxWrite.seq < replaced)
    for row in (await session.scalars(query.order_by(OutboxWrite.seq))).all():
        _finish(row, OutboxState.DROPPED, now)
        row.error_code = Trouble.EARLIER_FAILED
        _note(session, row, OutboxEvent.DROPPED, Actor.SYSTEM, {"code": row.error_code})


async def _may_be_done(session: AsyncSession, row: OutboxWrite) -> bool:
    """True if the last thing the courier did of this kind was the same, and the customer had
    taken it back too late. Normally `decide` knows what is done and writes nothing."""
    visits = (WriteOp.REATTEMPT, WriteOp.RTO)
    query = (
        select(OutboxWrite)
        .where(
            OutboxWrite.tenant_id == row.tenant_id,
            OutboxWrite.conversation_id == row.conversation_id,
            OutboxWrite.op.in_(visits if row.op in visits else (row.op,)),
            OutboxWrite.state == OutboxState.SETTLED,
            OutboxWrite.seq < row.seq,
        )
        .order_by(OutboxWrite.seq.desc())
        .limit(1)
    )
    last = await session.scalar(query)
    if last is None or not _is_withdrawn(last):
        return False
    return (last.op, last.payload) == (row.op, row.payload)


def _is_withdrawn(row: OutboxWrite) -> bool:
    return row.error_code == Trouble.WITHDRAWN


def _drop_withdrawn(session: AsyncSession, row: OutboxWrite, now: datetime) -> OutboxEvent:
    """It has certainly not happened, and now it never will."""
    _finish(row, OutboxState.DROPPED, now)
    row.claim_token = row.claimed_until = row.in_doubt_since = None
    row.error_code = Trouble.WITHDRAWN
    return _note(session, row, OutboxEvent.DROPPED, Actor.CUSTOMER, {"code": row.error_code})


def _finish(row: OutboxWrite, state: OutboxState, now: datetime) -> None:
    row.state, row.finished_at = state.value, now


def _try_later(row: OutboxWrite, state: OutboxState, trouble: str, now: datetime) -> None:
    pause = min(FIRST_PAUSE_SECONDS * 2 ** (row.attempts - 1), LONGEST_PAUSE_SECONDS)
    row.state = state.value
    if not _is_withdrawn(row):
        row.error_code = trouble
    row.next_try_at = now + timedelta(seconds=pause)


def _courier(evidence: dict[str, Any]) -> dict[str, Any]:
    return {"courier": evidence} if evidence else {}


def _note(
    session: AsyncSession,
    row: OutboxWrite,
    kind: OutboxEvent,
    actor: Actor,
    data: dict[str, Any] | None = None,
) -> OutboxEvent:
    """Add a timeline event. The timeline can never be changed, so it gets no address."""
    session.add(
        TimelineEvent(
            tenant_id=row.tenant_id,
            shipment_id=row.shipment_id,
            conversation_id=row.conversation_id,
            outbox_id=row.id,
            actor=actor.value,
            kind=kind.value,
            data={"op": row.op} | (data or {}),
        )
    )
    return kind


async def _reports(session: AsyncSession, *conditions: ColumnElement[bool]) -> list[Report]:
    """One report for each decision that the engine has not marked yet, oldest first."""
    query = (
        select(OutboxWrite)
        .where(OutboxWrite.reported_at.is_(None), *conditions)
        .order_by(OutboxWrite.seq)
    )
    decisions: dict[uuid.UUID, list[OutboxWrite]] = {}
    for row in await session.scalars(query):
        decisions.setdefault(row.decision_id, []).append(row)
    return [
        Report(rows[0].tenant_id, rows[0].conversation_id, _result(decision_id, rows))
        for decision_id, rows in decisions.items()
    ]


def _result(decision_id: uuid.UUID, rows: Sequence[OutboxWrite]) -> Result:
    by_state = {OutboxState(row.state): row for row in rows}
    if not by_state.keys().isdisjoint(UNFINISHED):
        return Unresolved(decision_id, handed_over=False)
    # Before "refused": an opt-out can be refused after a booking that nobody could confirm,
    # and then `on_rejected` would tell the customer that the booking is done.
    if OutboxState.HANDED_OVER in by_state:
        return Unresolved(decision_id, handed_over=True)
    refused = by_state.get(OutboxState.REJECTED)
    if refused:
        code = RejectCode.parse(refused.error_code or "")
        return Refused(decision_id, WriteOp(refused.op), code)
    if any(row.error_code in (Trouble.WITHDRAWN, Trouble.EARLIER_FAILED) for row in rows):
        done = [row for row in rows if row.state == OutboxState.SETTLED]
        return Withdrawn(
            decision_id,
            done=tuple(WriteOp(row.op) for row in done),
            too_late=tuple(WriteOp(row.op) for row in done if _is_withdrawn(row)),
        )
    return Settled(decision_id)
