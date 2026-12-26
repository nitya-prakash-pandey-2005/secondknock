"""Sends the outbox to the courier, one write at a time, and finds out what really happened.

Nobody but this module calls `Courier.write`. How each answer is treated:

    answer with the requested values   settled
    answer with other values           read the shipment; proof settles it, else try again
    unknown result                     read the shipment; proof settles it, else try again
    refused (422, 409) or 404          refused, but only if no earlier round is in doubt. Else
                                       read the shipment: proof settles it, no trace means
                                       refused, anything between means try again
    unavailable                        nothing was written, so wait and try again. The courier
                                       may be down now and back in a minute
    401, or no key at all              handed over at once. A wrong key does not repair itself,
                                       and without a key we cannot even read
    answer about another shipment      handed over at once, because this key can never work

"Try again" always means the same key and the same body, which can never act twice. After
MAX_ROUNDS a person gets the write, with what the courier shows.

A write that the customer has taken back is never sent again. Each round only reads the
shipment: proof settles it, no trace drops it, anything between means look again. That read comes
at least FIRST_PAUSE_SECONDS after the last request ended, so a slow one has had time to arrive.

If they then ask for the same again, and the first one was done after all, we read before we
write. If the courier still shows it, that settles the new write too, and nothing is sent.
"""

import asyncio
import logging
import time
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable, Collection, Sequence
from enum import StrEnum
from functools import partial

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from secondknock.contracts import WriteIntent, WriteOp
from secondknock.outbox.store import (
    FIRST_PAUSE_SECONDS,
    Claim,
    Delay,
    Doubt,
    Drop,
    HandOver,
    Outcome,
    Queue,
    Refuse,
    Report,
    Result,
    Settle,
    Store,
    TakenBack,
    Trouble,
    Wait,
)
from secondknock.outbox.verify import (
    Proof,
    Verdict,
    confirmation,
    disagreement,
    judge_read,
    shows,
)
from secondknock.outbox.wanted import asking
from secondknock.tms.errors import (
    TmsError,
    TmsNotFound,
    TmsRejected,
    TmsUnauthorized,
    TmsUnavailable,
    TmsUnknownResult,
    TmsWrongShipment,
)
from secondknock.tms.limiter import ReadTime, database_time
from secondknock.tms.port import DEFAULT_TOTAL_SECONDS, Courier

# One round, the write and the read after it, ends by then.
ROUND_SECONDS = DEFAULT_TOTAL_SECONDS
# A claim lasts this much longer than its round, so that a slow save is still in time.
CLAIM_MARGIN_SECONDS = 30.0
# A write that starts with less time than this would only end in doubt.
SHORTEST_ROUND_SECONDS = 2.0
POLL_SECONDS = 0.5

# Returns the courier client of a tenant, with priority "background", or None if there is no
# key for it any more. For a temporary problem, raise: the write stays in the queue.
type ClientFor = Callable[[uuid.UUID], Awaitable[Courier | None]]

_log = logging.getLogger(__name__)


class WriterEvent(StrEnum):
    CLAIM_LOST = "outbox_claim_lost"
    RECOVER_FAILED = "outbox_recover_failed"


class Outbox:
    """`timer` and `sleep` must be those of the courier client, because they share deadlines."""

    def __init__(
        self,
        engine: AsyncEngine,
        *,
        read_time: ReadTime = database_time,
        timer: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        self._store = Store(engine, read_time)
        self._timer = timer
        self._sleep = sleep

    async def enqueue(
        self,
        session: AsyncSession,
        conversation_id: str,
        shipment_id: uuid.UUID,
        writes: Sequence[WriteIntent],
    ) -> uuid.UUID:
        """Store a confirmed decision and return its ID. Nothing is sent.

        Call it in the transaction that saves the new conversation state, and drain only after
        the commit. `writes` must be in courier order, as `decide` returns them.
        """
        return await self._store.enqueue(session, conversation_id, shipment_id, writes)

    async def hurry(self, session: AsyncSession, shipment_id: uuid.UUID) -> None:
        """The customer is waiting, so do not sit out a long pause between two tries. The next
        one comes in FIRST_PAUSE_SECONDS at the latest, and the pauses after it grow as before.

        Call it with the conversation locked, like `withdraw`, which does this too.
        """
        await self._store.hurry(session, shipment_id)

    async def withdraw(
        self,
        session: AsyncSession,
        conversation_id: str,
        shipment_id: uuid.UUID,
        ops: Collection[WriteOp],
    ) -> list[TakenBack]:
        """The customer does not want these actions any more. Returns every write that has been
        taken back, now or earlier, in decisions that `mark_reported` has not seen yet.

        A write that was surely never sent will not be sent. One that may be with the courier is
        looked up until we know. Either way `drain` and `recover` report the decision, as
        `Withdrawn`, or as `Unresolved` if nobody could find out.

        Call it in the transaction that stores the customer's message, with the conversation
        locked. It holds up the queue of the shipment until that transaction ends.
        """
        return await self._store.withdraw(session, conversation_id, shipment_id, ops)

    async def drain(
        self, conversation_id: str, client: Courier, deadline: float
    ) -> tuple[Result, ...]:
        """Send what is queued, and return the outcome of each decision of this conversation
        that `mark_reported` has not seen yet, oldest first.

        Older writes for the same shipment go first, even from another conversation. Ends when
        all writes of this conversation are finished, or at the deadline. If the caller is
        cancelled, the worker finishes the work once the claim has run out.
        """
        queue = await self._store.find_queue(conversation_id)
        await self._work(queue, client, deadline, conversation_id)
        reports = await self._store.conversation_reports(conversation_id)
        return tuple(report.result for report in reports)

    async def recover(self, client_for: ClientFor, *, limit: int = 50) -> AsyncIterator[Report]:
        """One pass of the worker: finish what others left behind.

        Yields every finished decision that the customer has not been told about. The same one
        comes again in the next pass until the engine calls `mark_reported`, so a crash between
        the two loses nothing.
        """
        for report in await self._store.forgotten_reports(limit):
            yield report
        for queue in await self._store.due(limit):
            try:
                client = await client_for(queue.tenant_id)
                await self._work(queue, client, self._timer() + ROUND_SECONDS)
                reports = await self._store.queue_reports(queue)
            except Exception:
                # One broken shipment must not stop the others.
                _log.exception(WriterEvent.RECOVER_FAILED, extra={"tenant_id": queue.tenant_id})
                continue
            for report in reports:
                if report.is_final:
                    yield report

    async def mark_reported(
        self, session: AsyncSession, tenant_id: uuid.UUID, decision_id: uuid.UUID
    ) -> bool:
        """Note that the engine has applied a final result. True for the first caller only.

        Call it in the transaction that saves the state and the message to the customer, before
        changing anything. On False, another process has done all that: change nothing.
        """
        return await self._store.mark_reported(session, tenant_id, decision_id)

    async def _work(
        self,
        queue: Queue,
        client: Courier | None,
        deadline: float,
        conversation_id: str | None = None,
    ) -> None:
        """Send until nothing is left or the deadline comes. For one conversation this also
        waits for the next try, if that is the short first pause: a customer who hears "not
        confirmed yet" now is better off than one who waits a minute for the same words. The
        worker (no conversation) comes back later instead."""
        while deadline - self._timer() >= SHORTEST_ROUND_SECONDS:
            end = min(deadline, self._timer() + ROUND_SECONDS)
            seconds = end - self._timer() + CLAIM_MARGIN_SECONDS
            claim = await self._store.claim(queue, seconds, conversation_id)
            if claim is None:
                return
            if isinstance(claim, Wait):
                pause = claim.seconds or 0
                too_late = self._timer() + pause > deadline - SHORTEST_ROUND_SECONDS
                if conversation_id is None or too_late or pause > FIRST_PAUSE_SECONDS:
                    return
                # Look again soon, because another process may finish the write.
                await self._sleep(min(claim.seconds or POLL_SECONDS, POLL_SECONDS))
                continue

            outcome = await self._send(queue.awb, claim, client, end)
            event = await self._store.save(queue, claim, outcome)
            extra = {"outbox_id": claim.row_id, "op": claim.write.op}
            _log.info(event or WriterEvent.CLAIM_LOST, extra=extra)

    async def _send(self, awb: str, claim: Claim, client: Courier | None, end: float) -> Outcome:
        """One round. No transaction is open here: this can take more than a minute."""
        if client is None:
            return HandOver(Trouble.NO_API_KEY, nothing_written=not claim.in_doubt)
        if claim.withdrawn:
            return await _find_out(awb, claim, client, end)
        write = claim.write
        if claim.may_be_done:
            try:
                state = await client.get_shipment(awb, deadline=end)
            except TmsUnauthorized:
                return HandOver(Trouble.UNAUTHORIZED, nothing_written=not claim.in_doubt)
            except TmsError:
                return Doubt(Trouble.NO_ANSWER) if claim.in_doubt else Delay()
            if shows(write, state):
                return Settle(confirmation(write, state, Proof.READ))
        trouble: str = Trouble.NO_ANSWER
        refused = False
        try:
            with asking(partial(self._store.is_wanted, claim)):
                answer = await client.write(awb, write.op, write.payload, claim.key, deadline=end)
        except TmsWrongShipment:
            return HandOver(Trouble.WRONG_SHIPMENT)
        except TmsUnauthorized:
            return HandOver(Trouble.UNAUTHORIZED, nothing_written=not claim.in_doubt)
        except TmsUnknownResult:
            pass
        except TmsUnavailable:
            if not claim.in_doubt:
                return Delay()
        except (TmsRejected, TmsNotFound) as error:
            trouble = error.code if isinstance(error, TmsRejected) else Trouble.NOT_FOUND
            if not claim.in_doubt:
                return Refuse(trouble)
            refused = True
        else:
            if shows(write, answer):
                return Settle(confirmation(write, answer, Proof.ANSWER), answer.replayed)
            trouble = Trouble.MISMATCH

        try:
            state = await client.get_shipment(awb, deadline=end)
        except TmsError:
            return Doubt(trouble)
        verdict = judge_read(write, state, claim.since)
        if verdict is Verdict.DONE:
            return Settle(confirmation(write, state, Proof.READ))
        if verdict is Verdict.NOT_DONE and refused:
            return Refuse(trouble)
        return Doubt(trouble, disagreement(write, state))


async def _find_out(awb: str, claim: Claim, client: Courier, end: float) -> Outcome:
    """One round for a write that the customer has taken back, but that may have happened."""
    try:
        state = await client.get_shipment(awb, deadline=end)
    except TmsUnauthorized:
        return HandOver(Trouble.UNAUTHORIZED)
    except TmsError:
        return Doubt(Trouble.NO_ANSWER)
    match judge_read(claim.write, state, claim.since):
        case Verdict.DONE:
            return Settle(confirmation(claim.write, state, Proof.READ))
        case Verdict.NOT_DONE:
            return Drop()
        case Verdict.UNCLEAR:
            return Doubt(Trouble.MISMATCH, disagreement(claim.write, state))
