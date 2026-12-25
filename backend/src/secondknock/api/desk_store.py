"""What the desk reads. Every query has the tenant of the session, and nothing is changed here."""

import base64
import uuid
from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from itertools import accumulate
from typing import Any

from sqlalchemy import (
    ColumnElement,
    DateTime,
    Uuid,
    and_,
    func,
    literal,
    not_,
    select,
    tuple_,
)
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.ext.asyncio import AsyncSession

from secondknock.contracts import Language, Lifecycle, Reason
from secondknock.db.models import (
    Author,
    Brand,
    ConfirmedDecision,
    Conversation,
    Holder,
    Message,
    OutboxState,
    OutboxWrite,
    Shipment,
    TimelineEvent,
    User,
)
from secondknock.metrics.groups import (
    DISPUTED,
    NEEDS_PERSON,
    Outcome,
    contacted,
    outcome,
    results,
)
from secondknock.metrics.period import Period
from secondknock.outbox.store import Trouble

# Far more than a real conversation has. It keeps one hostile chat from slowing the desk down.
MOST_MESSAGES = 500
# Hiding private words takes the more time the longer the text is, and nobody else gets an
# answer meanwhile. A normal conversation has about a tenth of this.
MOST_CHARACTERS = 12_000
MOST_EVENTS = 1_000

_DONE = Conversation.lifecycle.in_([Lifecycle.DONE, Lifecycle.CLOSED, Lifecycle.OPTED_OUT])


@dataclass(frozen=True, slots=True)
class Filters:
    status: Lifecycle | None = None
    needs_human: bool | None = None
    disputed: bool = False
    # Those of a period, as the flow of the overview counts them.
    outcome: Outcome | None = None
    contacted: Period | None = None
    # The counts follow these four and not the ones above.
    reason: Reason | None = None
    language: Language | None = None
    brand_id: uuid.UUID | None = None
    awb: str | None = None


@dataclass(frozen=True, slots=True)
class Cursor:
    """The last row of a page. The next page starts after it."""

    updated_at: datetime
    ref: uuid.UUID
    # Those who need a person come before all others.
    needs_human: bool = False

    def encode(self) -> str:
        text = f"{self.updated_at.isoformat()} {self.ref}{' !' if self.needs_human else ''}"
        return base64.urlsafe_b64encode(text.encode()).decode()

    @classmethod
    def decode(cls, text: str) -> "Cursor":
        """Raises ValueError if we did not make this one."""
        time, _, rest = base64.urlsafe_b64decode(text.encode()).decode().partition(" ")
        ref, mark = rest.removesuffix(" !"), rest.endswith(" !")
        updated_at = datetime.fromisoformat(time)
        if updated_at.tzinfo is None:
            raise ValueError("a time without an offset")
        try:
            return cls(updated_at.astimezone(UTC), uuid.UUID(ref), mark)
        except OverflowError:
            raise ValueError("a time out of range") from None


@dataclass(frozen=True, slots=True)
class Case:
    """A conversation with what the desk shows beside it."""

    row: Conversation
    shipment: Shipment
    brand: str | None
    holder_login: str | None


@dataclass(frozen=True, slots=True)
class Line:
    """What the list says about a conversation beside its row."""

    last: Message | None
    last_by_customer: Message | None
    outcome: Outcome
    # Since when it waits for a person. Nothing if the desk took it over by itself.
    waiting_since: datetime | None


@dataclass(frozen=True, slots=True)
class Counted:
    needs_human: int
    active: int
    done: int


async def find_page(
    db: AsyncSession, tenant_id: uuid.UUID, filters: Filters, after: Cursor | None, size: int
) -> list[Case]:
    """Those who need a person, then all others, and the newest first in both. Asks for one more
    than `size`, so the caller knows if there is a next page."""
    if filters.needs_human is not None:
        return await _newest(db, tenant_id, filters, after, size + 1)
    # Two questions, because each of them can walk along its own index.
    found: list[Case] = []
    if after is None or after.needs_human:
        waiting = replace(filters, needs_human=True)
        found = await _newest(db, tenant_id, waiting, after, size + 1)
        after = None
    if len(found) <= size:
        others = replace(filters, needs_human=False)
        found += await _newest(db, tenant_id, others, after, size + 1 - len(found))
    return found


async def _newest(
    db: AsyncSession, tenant_id: uuid.UUID, filters: Filters, after: Cursor | None, limit: int
) -> list[Case]:
    query = _cases(tenant_id).where(
        NEEDS_PERSON if filters.needs_human else not_(NEEDS_PERSON),
        *_conditions(tenant_id, filters),
    )
    if filters.status:
        query = query.where(Conversation.lifecycle == filters.status)
    if filters.disputed:
        query = query.where(DISPUTED)
    if filters.contacted:
        query = query.where(
            Conversation.id.in_(_of_period(tenant_id, filters.contacted, filters.outcome))
        )
    if after:
        place = tuple_(
            literal(after.updated_at, DateTime(timezone=True)), literal(after.ref, Uuid())
        )
        query = query.where(tuple_(Conversation.updated_at, Conversation.ref) < place)
    query = query.order_by(Conversation.updated_at.desc(), Conversation.ref.desc())
    return [Case(*row) for row in await db.execute(query.limit(limit))]


def _of_period(tenant_id: uuid.UUID, period: Period, wanted: Outcome | None) -> Any:
    group = contacted(tenant_id, period)
    if wanted is None:
        return select(group.c.conversation_id)
    found = results(tenant_id)
    end = outcome(found, group.c.needs_person, group.c.lifecycle)
    return (
        select(group.c.conversation_id)
        .select_from(group.outerjoin(found, found.c.conversation_id == group.c.conversation_id))
        .where(end == wanted)
    )


def needs_person(row: Conversation) -> bool:
    """The same rule as NEEDS_PERSON, for a row that is here already."""
    return (
        row.lifecycle == Lifecycle.HANDED_OVER
        or row.holder == Holder.HUMAN
        or row.handover_reason is not None
    )


async def count(db: AsyncSession, tenant_id: uuid.UUID, filters: Filters) -> Counted:
    query = select(
        func.count().filter(NEEDS_PERSON),
        func.count().filter(not_(NEEDS_PERSON), not_(_DONE)),
        func.count().filter(not_(NEEDS_PERSON), _DONE),
    ).where(Conversation.tenant_id == tenant_id, *_conditions(tenant_id, filters))
    return Counted(*(await db.execute(query)).one())


async def find_case(db: AsyncSession, tenant_id: uuid.UUID, ref: uuid.UUID) -> Case | None:
    row = (await db.execute(_cases(tenant_id).where(Conversation.ref == ref))).one_or_none()
    return Case(*row) if row else None


async def find_id(db: AsyncSession, tenant_id: uuid.UUID, ref: uuid.UUID) -> str | None:
    """The secret ID, only to pass it to the engine."""
    query = select(Conversation.id).where(
        Conversation.tenant_id == tenant_id, Conversation.ref == ref
    )
    return await db.scalar(query)


async def lines(db: AsyncSession, tenant_id: uuid.UUID, cases: Sequence[Case]) -> dict[str, Line]:
    if not cases:
        return {}
    ids = [case.row.id for case in cases]
    last = await _last_messages(db, tenant_id, ids)
    by_customer = await _last_messages(db, tenant_id, ids, Author.CUSTOMER)
    found = results(tenant_id, [case.row.shipment_id for case in cases])
    end = outcome(found, NEEDS_PERSON, Conversation.lifecycle)
    query = (
        select(Conversation.id, end)
        .outerjoin(found, found.c.conversation_id == Conversation.id)
        .where(Conversation.tenant_id == tenant_id, Conversation.id.in_(ids))
    )
    ends = {row_id: Outcome(name) for row_id, name in await db.execute(query)}
    since = await waiting_since(db, tenant_id, Conversation.id.in_(ids))
    return {
        row_id: Line(
            last.get(row_id), by_customer.get(row_id), ends[row_id], waiting_since=since.get(row_id)
        )
        for row_id in ids
        # Gone since the list was read.
        if row_id in ends
    }


async def _last_messages(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    conversation_ids: Sequence[str],
    by: Author | None = None,
) -> dict[str, Message]:
    query = (
        select(Message)
        .where(Message.tenant_id == tenant_id, Message.conversation_id.in_(conversation_ids))
        .ext(distinct_on(Message.conversation_id))
        .order_by(Message.conversation_id, Message.seq.desc())
    )
    if by:
        query = query.where(Message.author == by)
    return {message.conversation_id: message for message in await db.scalars(query)}


async def waiting_since(
    db: AsyncSession, tenant_id: uuid.UUID, which: ColumnElement[bool] | None = None
) -> dict[str, datetime]:
    """When each conversation that needs a person was handed over. One that was settled in
    between counts from the time after that."""
    query = (
        select(Conversation.id, TimelineEvent.kind, TimelineEvent.at)
        .join(
            TimelineEvent,
            and_(
                TimelineEvent.tenant_id == Conversation.tenant_id,
                TimelineEvent.conversation_id == Conversation.id,
            ),
        )
        .where(
            Conversation.tenant_id == tenant_id,
            NEEDS_PERSON,
            TimelineEvent.kind.in_(("handed_over", "handover_resolved", "given_back")),
        )
        .order_by(TimelineEvent.seq)
    )
    if which is not None:
        query = query.where(which)
    since: dict[str, datetime] = {}
    for conversation_id, kind, at in await db.execute(query):
        if kind == "handed_over":
            since.setdefault(conversation_id, at)
        else:
            since.pop(conversation_id, None)
    return since


async def latest_decisions(
    db: AsyncSession, tenant_id: uuid.UUID, size: int
) -> list[tuple[Case, Message, list[tuple[OutboxWrite, ConfirmedDecision]]]]:
    """
    The newest decisions of customers of which the courier has confirmed every part, each with
    the message that said yes. What our team decided is not here. What the customer took back too
    late is confirmed as well, but it is no longer their decision.
    """
    confirmed_at = func.max(OutboxWrite.finished_at)
    newest = (
        select(OutboxWrite.decision_id, OutboxWrite.conversation_id)
        .join(
            ConfirmedDecision,
            and_(
                ConfirmedDecision.tenant_id == OutboxWrite.tenant_id,
                ConfirmedDecision.id == OutboxWrite.decision_id,
            ),
        )
        .where(OutboxWrite.tenant_id == tenant_id, ConfirmedDecision.message_id.is_not(None))
        .group_by(OutboxWrite.decision_id, OutboxWrite.conversation_id)
        .having(
            func.bool_and(OutboxWrite.state == OutboxState.SETTLED),
            func.bool_and(OutboxWrite.error_code.is_distinct_from(Trouble.WITHDRAWN)),
        )
        .order_by(confirmed_at.desc().nulls_last(), OutboxWrite.decision_id)
        .limit(size)
    )
    order = [(decision, conversation) for decision, conversation in await db.execute(newest)]
    rows = _cases(tenant_id).where(Conversation.id.in_([conversation for _, conversation in order]))
    cases = {case.row.id: case for case in (Case(*row) for row in await db.execute(rows))}
    found = []
    for decision_id, conversation_id in order:
        case = cases[conversation_id]
        writes = [w for w in await writes_of(db, case.row) if w[1].id == decision_id]
        yes = writes[0][2] if writes else None
        if yes:
            found.append((case, yes, [(write, decision) for write, decision, *_ in writes]))
    return found


async def messages_before(db: AsyncSession, yes: Message, size: int) -> list[Message]:
    """The newest ones before this message, oldest first."""
    query = (
        select(Message)
        .where(
            Message.tenant_id == yes.tenant_id,
            Message.conversation_id == yes.conversation_id,
            Message.seq < yes.seq,
        )
        .order_by(Message.seq.desc())
        .limit(size)
    )
    return list(await db.scalars(query))[::-1]


async def messages_of(db: AsyncSession, row: Conversation) -> tuple[list[Message], bool]:
    """The newest messages, oldest first, and whether older ones are left out."""
    query = (
        select(Message)
        .where(Message.tenant_id == row.tenant_id, Message.conversation_id == row.id)
        .order_by(Message.seq.desc())
        .limit(MOST_MESSAGES + 1)
    )
    newest = list(await db.scalars(query))
    lengths = accumulate(len(message.text) for message in newest[:MOST_MESSAGES])
    # The last message always comes along, however long it is.
    fitting = max(1, sum(length <= MOST_CHARACTERS for length in lengths))
    return newest[:fitting][::-1], len(newest) > fitting


async def timeline_of(db: AsyncSession, row: Conversation) -> list[TimelineEvent]:
    query = (
        select(TimelineEvent)
        .where(TimelineEvent.tenant_id == row.tenant_id, TimelineEvent.conversation_id == row.id)
        .order_by(TimelineEvent.seq.desc())
        .limit(MOST_EVENTS)
    )
    return list(await db.scalars(query))[::-1]


async def writes_of(
    db: AsyncSession, row: Conversation
) -> list[tuple[OutboxWrite, ConfirmedDecision, Message | None, str | None]]:
    """Each courier action with the decision it belongs to, and the message that confirmed it or
    the login of the person who decided it."""
    query = (
        select(OutboxWrite, ConfirmedDecision, Message, User.login)
        .join(
            ConfirmedDecision,
            and_(
                ConfirmedDecision.tenant_id == OutboxWrite.tenant_id,
                ConfirmedDecision.id == OutboxWrite.decision_id,
            ),
        )
        .outerjoin(
            Message,
            and_(
                Message.tenant_id == ConfirmedDecision.tenant_id,
                Message.id == ConfirmedDecision.message_id,
            ),
        )
        .outerjoin(
            User,
            and_(
                User.tenant_id == ConfirmedDecision.tenant_id,
                User.id == ConfirmedDecision.user_id,
            ),
        )
        # The index of this table starts with the shipment.
        .where(
            OutboxWrite.tenant_id == row.tenant_id,
            OutboxWrite.shipment_id == row.shipment_id,
            OutboxWrite.conversation_id == row.id,
        )
        .order_by(OutboxWrite.seq)
    )
    return [
        (write, decision, message, login)
        for write, decision, message, login in await db.execute(query)
    ]


def _cases(tenant_id: uuid.UUID) -> Any:
    return (
        select(Conversation, Shipment, Brand.name, User.login)
        .join(
            Shipment,
            and_(
                Shipment.tenant_id == Conversation.tenant_id,
                Shipment.id == Conversation.shipment_id,
            ),
        )
        .outerjoin(
            Brand, and_(Brand.tenant_id == Shipment.tenant_id, Brand.id == Shipment.brand_id)
        )
        .outerjoin(
            User, and_(User.tenant_id == Conversation.tenant_id, User.id == Conversation.held_by)
        )
        .where(Conversation.tenant_id == tenant_id)
    )


def _conditions(tenant_id: uuid.UUID, filters: Filters) -> list[ColumnElement[bool]]:
    found: list[ColumnElement[bool]] = []
    if filters.reason:
        found.append(Conversation.reason == filters.reason)
    if filters.language:
        found.append(Conversation.language == filters.language)
    if filters.brand_id or filters.awb:
        shipments = select(Shipment.id).where(Shipment.tenant_id == tenant_id)
        if filters.brand_id:
            shipments = shipments.where(Shipment.brand_id == filters.brand_id)
        if filters.awb:
            # Any part of it: people often know only the last digits.
            shipments = shipments.where(Shipment.awb.icontains(filters.awb, autoescape=True))
        found.append(Conversation.shipment_id.in_(shipments))
    return found
