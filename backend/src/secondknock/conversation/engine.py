"""The conversation engine: the only code that changes a conversation.

For the chat, the desk and the worker (parts C and D). Make one with `open_engine`; the API has
it at `app.state.conversations`.

    start(tenant_id, event, channel=, source=)        Started(conversation_id, messages)
        One conversation for each failed attempt. Asking again returns the same one.
    receive(conversation_id, text, channel=, client_message_id=)    the replies, as texts
        Ends when the courier has confirmed everything, or when the time is up.
    remind(conversation_id, version)                  True if the reminder was sent
    hand_over(conversation_id, version)               True if the desk has it now
        For timers. `version` is the one the timer saw: if anything has happened since, they do
        nothing. So does a second reminder.
    apply(report)                                     for each report of `outbox.recover(...)`
    take_over / give_back(conversation_id, user_id, version)        False: it has changed
    say_as_person(conversation_id, user_id, text, client_message_id)
        Raises NotYours or OptedOut. Check the text for promises before calling it.

The worker needs `engine.outbox.recover(engine.background_client)`, and now and then
`engine.couriers.delete_old_keys()`.

How one message is handled:

    1. transaction: store it. A STOP is decided here, whatever else is going on.
    2. finish older writes, then understand it (rules, perhaps the LLM) and check the pincode
    3. transaction: decide, and save the new state, our reply and the courier writes
    4. send the writes
    5. transaction for each result: save the new state and tell the customer

No transaction is open in steps 2 and 4. The process may die anywhere: a message counts as
read only in step 3, so the next request does steps 2 to 5 again, and the worker finds
everything after step 3 in the outbox. If two requests work on one message, the first to reach
step 3 wins, and the other finds the message read.

In the database: `conversations.pending` is {"decision_id", "writes"}, where the ID is null for a
proposal. `conversations.closed_at` means that a newer conversation has replaced this one.
Timeline kinds from here: conversation_started, message_received, message_read, message_sent,
opted_out, handed_over, taken_over, given_back, conversation_replaced.
"""

import re
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass, replace
from datetime import datetime
from typing import overload

import httpx
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from secondknock.clock import IST
from secondknock.config import Settings
from secondknock.contracts import (
    ConversationState,
    Decision,
    Intent,
    Lifecycle,
    PincodeStatus,
    Reason,
    TemplateRef,
    Understanding,
    WriteOp,
)
from secondknock.conversation import store
from secondknock.conversation.couriers import Couriers
from secondknock.conversation.ledger import DatabaseLedger
from secondknock.conversation.opening import open_for
from secondknock.conversation.store import Arrival, UnknownConversation
from secondknock.db.engine import session_factory
from secondknock.db.models import (
    CONVERSATION_ID_PATTERN,
    Actor,
    Brand,
    Channel,
    ConfirmedDecision,
    Conversation,
    Holder,
    Message,
    NdrSource,
    OutboxState,
    Shipment,
    Understood,
)
from secondknock.db.models import NdrEvent as NdrEventRow
from secondknock.decisions.decide import decide, on_rejected, on_settled, on_silence, on_unclear
from secondknock.decisions.state import (
    IN_FLIGHT,
    expects_address,
    forget,
    known_address,
    returned_to_bot,
)
from secondknock.outbox.store import Refused, Report, Settled
from secondknock.outbox.writer import Outbox
from secondknock.safety.masking import KnownValues
from secondknock.tms.client import DEFAULT_TOTAL_SECONDS, TmsClient
from secondknock.tms.errors import TmsError, TmsUnauthorized, TmsUnavailable
from secondknock.tms.models import NdrEvent, ShipmentState
from secondknock.understanding.llm import LlmProvider, make_provider
from secondknock.understanding.optout import is_opt_out
from secondknock.understanding.pipeline import MessageContext, understand
from secondknock.understanding.rules import understand_by_rules

LONGEST_MESSAGE = 500
# Of a longer one we keep the beginning, for the desk.
LONGEST_STORED = 2_000
# An earlier yes gets this long to finish before we answer a new message.
EARLIER_WRITE_SECONDS = 20.0
# Kept back from the caller's time, for the database work after the last courier call.
SAVE_SECONDS = 2.0
_EARLIER_MESSAGES = 2
# Only true once the courier has confirmed everything that the customer agreed to.
_CLAIMS = frozenset({"already_booked", "return_already_sent"})


class ConversationEnded(Exception):
    """A newer conversation about the same shipment has replaced this one."""


class NotYours(Exception):
    """Another person, or the bot, holds the conversation."""


class OptedOut(Exception):
    """The customer said STOP."""


@dataclass(frozen=True, slots=True)
class Started:
    conversation_id: str
    messages: tuple[str, ...]


@asynccontextmanager
async def open_engine(
    settings: Settings, db: AsyncEngine, http: httpx.AsyncClient
) -> AsyncIterator["Engine"]:
    """`http` is the courier client from `open_http`."""
    # Without the proxy settings of the environment: they could send the text elsewhere.
    async with httpx.AsyncClient(trust_env=False) as llm_http:
        yield Engine(db, Couriers(settings, db, http), make_provider(settings, llm_http))


class Engine:
    def __init__(self, db: AsyncEngine, couriers: Couriers, provider: LlmProvider) -> None:
        times = couriers.times
        self.couriers = couriers
        self.outbox = Outbox(db, read_time=times.read_time, timer=times.timer, sleep=times.sleep)
        self._sessions = session_factory(db)
        self._provider = provider
        self._clock = times.clock
        self._timer = times.timer

    async def background_client(self, tenant_id: uuid.UUID) -> TmsClient | None:
        return await self.couriers.client_for(tenant_id, "background")

    # --- starting ------------------------------------------------------------------------

    async def start(
        self,
        tenant_id: uuid.UUID,
        event: NdrEvent,
        *,
        channel: Channel,
        source: NdrSource,
        simulated: bool = False,
        seconds: float = DEFAULT_TOTAL_SECONDS,
    ) -> Started:
        """Open the conversation about a failed attempt, or return the one that exists.

        An evaluator may play the same shipment again: once the customer has said something,
        the next start opens a new conversation. Raises TmsError if the courier must be asked
        and does not answer.
        """
        end = self._timer() + seconds
        async with self._sessions() as session:
            earlier = await _latest(session, tenant_id, event.awb)
            if earlier and await _is_same(session, earlier, event, channel):
                return Started(earlier.id, await store.bot_texts(session, earlier.id))
        if earlier:
            await self._finish_writes(tenant_id, earlier.id, end - SAVE_SECONDS)
        shipment = None
        # Evaluators share the courier's limit of 30 calls a minute with us. A new failure that
        # is still open tells enough, so there we save this call.
        if earlier or channel is not Channel.EVALUATION or event.status != "open":
            client = await self.couriers.client_for(tenant_id)
            if client is None:
                raise TmsUnauthorized
            shipment = await client.get_shipment(event.awb, deadline=end - SAVE_SECONDS)
        async with self._sessions.begin() as session:
            return await self._open(session, tenant_id, event, shipment, channel, source, simulated)

    async def _open(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        event: NdrEvent,
        shipment: ShipmentState | None,
        channel: Channel,
        source: NdrSource,
        simulated: bool,
    ) -> Started:
        # Two starts at the same moment go one after the other. Not with a lock on the
        # shipment: everyone else locks the conversation first, and that would be a deadlock.
        name = func.hashtextextended(f"start:{tenant_id}:{event.awb}", 0)
        await session.execute(select(func.pg_advisory_xact_lock(name)))
        earlier = await _latest(session, tenant_id, event.awb)
        if earlier:
            earlier = await store.lock(session, earlier.id)
            if await _is_same(session, earlier, event, channel):
                return Started(earlier.id, await store.bot_texts(session, earlier.id))
            if await store.has_open_decision(session, earlier.id):
                # A yes may still be on its way to the courier. We cannot say how things stand.
                raise TmsUnavailable

        shipment_id = await self._save_shipment(session, tenant_id, event, shipment)
        event_id = await _save_event(session, tenant_id, shipment_id, event, source)
        if earlier:
            _replace(session, earlier, self._clock.now())

        saved = await session.get_one(Shipment, shipment_id, populate_existing=True)
        policy = await store.policy_of(session, saved.brand_id)
        opening = open_for(event, shipment, policy, self._clock.now().astimezone(IST).date())
        row = Conversation(
            tenant_id=tenant_id,
            shipment_id=shipment_id,
            ndr_event_id=event_id,
            channel=channel.value,
            holder=Holder.BOT.value,
            simulated=simulated,
        )
        store.write_state(row, opening.state)
        session.add(row)
        await session.flush()
        store.note(session, row, Actor.SYSTEM, "conversation_started")
        if shipment and shipment.opted_out and not await store.is_blocked(session, row):
            await store.block(session, row)
        # If they said STOP before, the conversation exists but stays silent.
        store.write_state(row, await store.read_state(session, row))
        await store.say(session, row, opening.replies, reply_to=None)
        return Started(row.id, await store.bot_texts(session, row.id))

    async def _save_shipment(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        event: NdrEvent,
        shipment: ShipmentState | None,
    ) -> uuid.UUID:
        address = shipment.address if shipment else event.address
        booking = shipment.next_attempt if shipment else None
        brand = select(Brand.id).where(Brand.tenant_id == tenant_id, Brand.name == event.brand)
        values = {
            "brand_id": await session.scalar(brand),
            "status": clean(shipment.status) if shipment else "NDR",
            "payment_mode": clean((shipment or event).payment_mode),
            "cod_amount": event.cod_amount,
            "customer_name": clean(event.customer.name),
            "phone_hash": self.couriers.secrets.phone_hash(event.customer.phone),
            "preferred_language": clean(event.customer.preferred_language),
            "line1": clean(address.line1),
            "landmark": clean(address.landmark),
            "city": clean(address.city),
            "pincode": clean(address.pincode),
            "next_attempt_date": booking.date if booking else None,
            "next_attempt_slot": clean(booking.slot) if booking else None,
            "opted_out": shipment.opted_out if shipment else False,
            "read_at": self._clock.now(),
        }
        statement = (
            insert(Shipment)
            .values(id=uuid.uuid4(), tenant_id=tenant_id, awb=event.awb, **values)
            .on_conflict_do_update(index_elements=["tenant_id", "awb"], set_=values)
            .returning(Shipment.id)
        )
        return (await session.execute(statement)).scalar_one()

    # --- a message of the customer -------------------------------------------------------

    async def receive(
        self,
        conversation_id: str,
        text: str,
        *,
        channel: Channel,
        client_message_id: str | None = None,
        seconds: float = DEFAULT_TOTAL_SECONDS,
    ) -> tuple[str, ...]:
        """Act on one message and return what the customer has to read now.

        The same `client_message_id` again returns the same answer and does nothing new.
        Raises UnknownConversation or ConversationEnded.
        """
        end = self._timer() + seconds - SAVE_SECONDS
        text, client_message_id = clean(text), clean(client_message_id)
        arrival = await self._take_in(conversation_id, channel, text, client_message_id)
        tenant_id = arrival.tenant_id
        while True:
            # First what others left behind, so that we decide on how things really stand.
            soon = min(end, self._timer() + EARLIER_WRITE_SECONDS)
            await self._finish_writes(tenant_id, conversation_id, soon)
            async with self._sessions() as session:
                message = await store.next_unread(session, conversation_id, up_to=arrival.seq)
            if message is None:
                break
            await self._read(message, end)
        await self._finish_writes(tenant_id, conversation_id, end)
        await self._tell_waiting(conversation_id)
        async with self._sessions() as session:
            return await store.answers_to(session, arrival)

    async def _take_in(
        self, conversation_id: str, channel: Channel, text: str, client_message_id: str | None
    ) -> Arrival:
        if re.fullmatch(CONVERSATION_ID_PATTERN, conversation_id) is None:
            raise UnknownConversation
        stop = says_stop(text)
        async with self._sessions.begin() as session:
            row = await store.lock(session, conversation_id, channel)
            stored = text[:LONGEST_STORED]
            if repeat := await store.find_repeat(session, row, stored, client_message_id):
                return repeat
            if row.closed_at and not stop:
                raise ConversationEnded
            arrival = await store.add_customer_message(session, row, stored, client_message_id)
            state = await store.read_state(session, row)
            if stop:
                u = _only_stop(text, row, state)
                await self._decide(session, row, state, u, arrival.message_id)
            elif row.holder == Holder.HUMAN or state.lifecycle in _SILENT:
                store.mark_read(session, row, arrival.message_id)
        return arrival

    async def _read(self, message: Message, end: float) -> None:
        """Steps 2 and 3 for one message. If the conversation changed so much meanwhile that
        our reading may be wrong, nothing is saved and the caller comes again."""
        async with self._sessions() as session:
            row = await session.get_one(Conversation, message.conversation_id)
            state = await store.read_state(session, row)
            context = await self._message_context(session, row, state, message)
        too_long = len(message.text) > LONGEST_MESSAGE
        silent = row.holder == Holder.HUMAN or state.lifecycle in _SILENT
        if too_long or silent:
            u, pincode = None, PincodeStatus.UNCHECKED
        elif not message.text.strip():
            u, pincode = _NOTHING_SAID, PincodeStatus.UNCHECKED
        else:
            ledger = DatabaseLedger(self._sessions, row.tenant_id, row.id, message.id)
            u = await understand(message.text, context, self._provider, ledger)
            pincode = await self._check_pincode(row.tenant_id, u, end)

        async with self._sessions.begin() as session:
            row = await store.lock(session, message.conversation_id)
            if not await store.is_unread(session, message.id):
                return
            state = await store.read_state(session, row)
            if row.holder == Holder.HUMAN or state.lifecycle in _SILENT:
                store.mark_read(session, row, message.id)
            elif too_long:
                store.mark_read(session, row, message.id)
                refs = (TemplateRef("message_too_long"),)
                await store.say(session, row, refs, reply_to=message.id)
            elif u and expects_address(state) == context.expecting_address:
                asked = state.lifecycle is Lifecycle.AWAITING_CONFIRMATION
                if asked and await store.has_spoken_since(session, message):
                    # Their yes crossed with our question, so it is no answer to it. Ask again.
                    u = replace(u, intents=u.intents - {Intent.CONFIRM})
                await self._decide(session, row, state, u, message.id, pincode)

    async def _message_context(
        self, session: AsyncSession, row: Conversation, state: ConversationState, message: Message
    ) -> MessageContext:
        shipment = await session.get_one(Shipment, row.shipment_id)
        told = known_address(state)
        parts = (
            *(shipment.line1, shipment.landmark, shipment.city, shipment.pincode, shipment.awb),
            *(told.line1, told.landmark, told.pincode),
        )
        return MessageContext(
            # We do not store the phone number. The patterns of the mask find it.
            known=KnownValues(shipment.customer_name, None, tuple(p for p in parts if p)),
            language=state.language,
            expecting_address=expects_address(state),
            earlier=await store.earlier_texts(session, message, _EARLIER_MESSAGES),
            question=await store.last_question(session, row.id),
        )

    async def _check_pincode(
        self, tenant_id: uuid.UUID, u: Understanding, end: float
    ) -> PincodeStatus:
        if u.address is None or u.address.pincode is None:
            return PincodeStatus.UNCHECKED
        client = await self.couriers.client_for(tenant_id)
        if client is None:
            return PincodeStatus.UNCHECKED
        try:
            return await client.check_pincode(u.address.pincode, deadline=end)
        except TmsError:
            # The courier checks it again when we write.
            return PincodeStatus.UNCHECKED

    # --- deciding and saving, inside a transaction ----------------------------------------

    async def _decide(
        self,
        session: AsyncSession,
        row: Conversation,
        state: ConversationState,
        u: Understanding,
        message_id: uuid.UUID,
        pincode: PincodeStatus = PincodeStatus.UNCHECKED,
    ) -> None:
        context = await store.context_of(session, row, self._clock.now(), pincode)
        decision = decide(state, u, context)
        claims = any(ref.key in _CLAIMS for ref in decision.replies)
        if claims and await store.has_open_decision(session, row.id):
            decision = _without_claims(decision)
        store.mark_read(session, row, message_id, u)
        await self._save(session, row, decision, message_id, Understood(u.source))

    async def _save(
        self,
        session: AsyncSession,
        row: Conversation,
        decision: Decision,
        message_id: uuid.UUID,
        understood_by: Understood,
        *,
        late: bool = False,
    ) -> bool:
        """Save the state, the courier writes and our reply together. True if there are writes."""
        replies, decision_id = decision.replies, None
        if decision.writes:
            decision_id = await self.outbox.enqueue(
                session, row.id, row.shipment_id, decision.writes
            )
            session.add(
                ConfirmedDecision(
                    id=decision_id,
                    tenant_id=row.tenant_id,
                    conversation_id=row.id,
                    message_id=message_id,
                    understood_by=understood_by.value,
                    replies={
                        "on_settled": store.refs_to_json(decision.on_settled),
                        "on_unresolved": store.refs_to_json(decision.on_unresolved),
                    },
                )
            )
            if decision.on_settled == decision.on_unresolved:
                # True whatever the courier says, like the goodbye after STOP. So say it now.
                replies = decision.on_settled
        stopped = (
            decision.state.lifecycle is Lifecycle.OPTED_OUT and row.lifecycle != Lifecycle.OPTED_OUT
        )
        store.write_state(row, decision.state, decision.writes, decision_id)
        if stopped:
            await store.block(session, row)
        if decision.handover_reason:
            row.handover_reason = decision.handover_reason
            data = {"reason": str(decision.handover_reason)}
            store.note(session, row, Actor.BOT, "handed_over", data)
        await store.say(session, row, replies, reply_to=message_id, late=late)
        return bool(decision.writes)

    # --- the courier's answers -----------------------------------------------------------

    async def _finish_writes(
        self, tenant_id: uuid.UUID, conversation_id: str, deadline: float
    ) -> None:
        """Send what is queued for this conversation and tell the customer about each result."""
        more = True
        while more:
            async with self._sessions() as session:
                if not await store.has_open_decision(session, conversation_id):
                    return
            client = await self.couriers.client_for(tenant_id)
            if client is None:
                return  # The worker hands it over.
            more = False
            for result in await self.outbox.drain(conversation_id, client, deadline):
                more |= await self.apply(Report(tenant_id, conversation_id, result))

    async def apply(self, report: Report) -> bool:
        """Save a final result and tell the customer, together and once.

        Reports that are not final, or that another process has applied, change nothing. True
        if the result led to a new write, which is now in the queue.
        """
        if not report.is_final:
            return False
        result, decision_id = report.result, report.result.decision_id
        async with self._sessions.begin() as session:
            row = await store.lock(session, report.conversation_id)
            if not await self.outbox.mark_reported(session, report.tenant_id, decision_id):
                return False
            saved = await session.get_one(ConfirmedDecision, decision_id)
            writes = await store.writes_of(session, decision_id)
            await store.note_confirmed(session, row, writes)

            state = await store.read_state(session, row)
            owner = store.pending_decision(row)
            newer = state.pending if owner not in (None, decision_id) else None
            if owner != decision_id and not isinstance(result, Settled):
                # The customer had moved on, and we had noted this one as done.
                undone = [WriteOp(w.op) for w in writes if w.state != OutboxState.SETTLED]
                state = replace(forget(state, undone), pending=None)

            if isinstance(result, Settled):
                replies = store.saved_refs(saved, "on_settled")
                decision = on_settled(state, replies, newer_in_flight=newer is not None)
            elif isinstance(result, Refused):
                unchecked = PincodeStatus.UNCHECKED
                context = await store.context_of(session, row, self._clock.now(), unchecked)
                decision = on_rejected(state, result.op, result.code, context)
            else:
                decision = on_unclear(state, store.saved_refs(saved, "on_unresolved"))
            if newer and decision.state.lifecycle in IN_FLIGHT:
                # A later yes is still in the queue, and its result must find it here.
                decision = replace(decision, state=replace(decision.state, pending=newer))
            late = saved.waiting_told_at is not None
            by = Understood(saved.understood_by)
            return await self._save(session, row, decision, saved.message_id, by, late=late)

    async def _tell_waiting(self, conversation_id: str) -> None:
        """Our time is up and the courier has not confirmed. Say that, and nothing more."""
        async with self._sessions.begin() as session:
            row = await store.lock(session, conversation_id)
            for saved in await store.untold_decisions(session, row):
                saved.waiting_told_at = self._clock.now()
                refs = store.saved_refs(saved, "on_unresolved")
                await store.say(session, row, refs, reply_to=saved.message_id)

    # --- silence, and people -------------------------------------------------------------

    async def remind(self, conversation_id: str, version: int) -> bool:
        """Send the one reminder of this conversation."""
        return await self._on_silence(conversation_id, version, reminded=False)

    async def hand_over(self, conversation_id: str, version: int) -> bool:
        """The customer stayed silent after the reminder. They are told nothing."""
        return await self._on_silence(conversation_id, version, reminded=True)

    async def _on_silence(self, conversation_id: str, version: int, *, reminded: bool) -> bool:
        async with self._sessions.begin() as session:
            row = await store.lock(session, conversation_id)
            if (
                row.version != version
                or row.closed_at
                or row.holder == Holder.HUMAN
                or row.channel == Channel.EVALUATION
                or await store.next_unread(session, conversation_id)
                or (not reminded and await store.has_reminded(session, row))
            ):
                return False
            state = await store.read_state(session, row)
            decision = on_silence(state, reminded)
            if decision == Decision(state):
                return False
            store.write_state(row, decision.state)
            if decision.handover_reason:
                row.handover_reason = decision.handover_reason
                data = {"reason": str(decision.handover_reason)}
                store.note(session, row, Actor.SYSTEM, "handed_over", data)
            await store.say(session, row, decision.replies, reply_to=None)
            return True

    async def take_over(self, conversation_id: str, user_id: uuid.UUID, version: int) -> bool:
        async with self._sessions.begin() as session:
            row = await store.lock(session, conversation_id)
            if row.version != version or row.holder == Holder.HUMAN:
                return False
            row.holder, row.held_by = Holder.HUMAN.value, user_id
            row.version += 1
            store.note(session, row, Actor.HUMAN, "taken_over", user_id=user_id)
            return True

    async def give_back(self, conversation_id: str, user_id: uuid.UUID, version: int) -> bool:
        async with self._sessions.begin() as session:
            row = await store.lock(session, conversation_id)
            if row.version != version or row.held_by != user_id:
                return False
            with_courier = store.pending_decision(row) is not None
            state = await store.read_state(session, row)
            store.write_state(row, returned_to_bot(state, with_courier=with_courier))
            row.holder, row.held_by, row.handover_reason = Holder.BOT.value, None, None
            store.note(session, row, Actor.HUMAN, "given_back", user_id=user_id)
            return True

    async def say_as_person(
        self, conversation_id: str, user_id: uuid.UUID, text: str, client_message_id: str
    ) -> None:
        async with self._sessions.begin() as session:
            row = await store.lock(session, conversation_id)
            if await store.is_blocked(session, row):
                raise OptedOut
            if row.held_by != user_id:
                raise NotYours
            if not await store.has_client_message(session, row, client_message_id):
                await store.add_human_message(session, row, user_id, text, client_message_id)


# --- small helpers -----------------------------------------------------------------------

_SILENT = (Lifecycle.HANDED_OVER, Lifecycle.OPTED_OUT)
_NOTHING_SAID = Understanding(frozenset({Intent.UNKNOWN}), "rule", needs_clarification=True)


@overload
def clean(text: str) -> str: ...
@overload
def clean(text: None) -> None: ...
@overload
def clean(text: str | None) -> str | None: ...
def clean(text: str | None) -> str | None:
    """Remove what Postgres cannot store: NUL, and halves of a broken emoji."""
    if text is None:
        return text
    return text.replace("\0", "").encode("utf-8", "ignore").decode()


# The check for STOP looks at a long message in pieces, because its time grows with the length of
# a sentence. Neighbouring pieces share 24 words, so every sentence is seen with what is around it.
_PIECE_WORDS, _EDGE_WORDS, _STEP_WORDS = 80, 8, 56
# People do not write more than this. Of a longer one we check the beginning and the end.
_CHECKED_START, _CHECKED_END = 16_000, 4_000
_WORD = re.compile(r"\S{1,40}")


def says_stop(text: str) -> bool:
    if len(text) <= LONGEST_MESSAGE:
        return is_opt_out(text)
    if len(text) <= _CHECKED_START + _CHECKED_END:
        return _says_stop_somewhere(text)
    return _says_stop_somewhere(text[:_CHECKED_START], cut_after=True) or _says_stop_somewhere(
        text[-_CHECKED_END:], cut_before=True
    )


def _says_stop_somewhere(text: str, *, cut_before: bool = False, cut_after: bool = False) -> bool:
    words = [match.span() for match in _WORD.finditer(text)]
    for first in range(0, len(words), _STEP_WORDS):
        last = min(first + _PIECE_WORDS, len(words))
        # A piece can begin or end in the middle of a sentence, and "please don't stop" must not
        # become "stop". So the words at a cut are only there as context: without them it must
        # still be a STOP.
        start = first + (_EDGE_WORDS if first or cut_before else 0)
        end = last - (_EDGE_WORDS if last < len(words) or cut_after else 0)
        if start < end:
            with_context = text[words[first][0] : words[last - 1][1]]
            alone = text[words[start][0] : words[end - 1][1]]
            if is_opt_out(with_context) and is_opt_out(alone):
                return True
        if last == len(words):
            break
    return False


def _only_stop(text: str, row: Conversation, state: ConversationState) -> Understanding:
    """What a message with STOP means. A yes counts only if it answers the bot's question."""
    stop = Understanding(frozenset({Intent.OPT_OUT}), "rule")
    if len(text) > LONGEST_MESSAGE or row.holder == Holder.HUMAN or row.closed_at:
        return stop
    u = understand_by_rules(text, expects_address(state))
    return u if Intent.OPT_OUT in u.intents else stop


def _without_claims(decision: Decision) -> Decision:
    """An older yes is still with the courier, so nothing may be called booked or returned."""
    replies = tuple(
        TemplateRef("received") if ref.key in _CLAIMS else ref for ref in decision.replies
    )
    return replace(
        decision, state=replace(decision.state, lifecycle=Lifecycle.WRITING), replies=replies
    )


async def _latest(session: AsyncSession, tenant_id: uuid.UUID, awb: str) -> Conversation | None:
    query = (
        select(Conversation)
        .join(Shipment, Shipment.id == Conversation.shipment_id)
        .where(
            Shipment.tenant_id == tenant_id, Shipment.awb == awb, Conversation.closed_at.is_(None)
        )
        .order_by(Conversation.created_at.desc())
        .limit(1)
    )
    return await session.scalar(query)


async def _is_same(
    session: AsyncSession, row: Conversation, event: NdrEvent, channel: Channel
) -> bool:
    ndr = await session.get(NdrEventRow, row.ndr_event_id) if row.ndr_event_id else None
    if ndr is None or ndr.ndr_id != event.ndr_id or row.channel != channel:
        return False
    return channel is not Channel.EVALUATION or not await store.has_customer_spoken(session, row)


async def _save_event(
    session: AsyncSession,
    tenant_id: uuid.UUID,
    shipment_id: uuid.UUID,
    event: NdrEvent,
    source: NdrSource,
) -> uuid.UUID:
    is_open = event.status == "open"
    statement = (
        insert(NdrEventRow)
        .values(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            shipment_id=shipment_id,
            ndr_id=event.ndr_id,
            reason=Reason.parse(event.reason_code).value,
            attempt_no=event.attempt_no,
            attempted_at=event.attempted_at,
            is_open=is_open,
            source=source.value,
        )
        .on_conflict_do_update(index_elements=["tenant_id", "ndr_id"], set_={"is_open": is_open})
        .returning(NdrEventRow.id)
    )
    return (await session.execute(statement)).scalar_one()


def _replace(session: AsyncSession, row: Conversation, now: datetime) -> None:
    """End an old conversation. A STOP in it still counts."""
    row.closed_at = now
    if row.lifecycle not in (Lifecycle.DONE, Lifecycle.OPTED_OUT):
        row.lifecycle = Lifecycle.CLOSED.value
    row.version += 1
    store.note(session, row, Actor.SYSTEM, "conversation_replaced")
