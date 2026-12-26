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
    take_over(conversation_id, user_id, version)      False: it has changed, or it is over
    give_back(conversation_id, user_id, version, as_admin=)         False: it has changed
        If the customer wrote last, the bot answers that, or asks its question again.
    say_as_person(conversation_id, user_id, text, client_message_id)
        Raises NotYours or OptedOut. Check the text for promises before calling it. The same
        `client_message_id` again changes nothing and raises nothing.
    act_as_person(conversation_id, action, version)
        One courier action by the person who holds the conversation. Raises CannotAct, or TmsError
        if the courier does not say whether it serves a new pincode. The same `action.id` again
        writes nothing new.
    hear(conversation_id, text, call_id=, client_message_id=)      what a customer said in a call
        The same as `receive`, and it returns the replies with their names. voice/ needs those to
        find the audio files.

The worker needs `engine.outbox.recover(engine.background_client)`, and now and then
`engine.couriers.delete_old_keys()`.

How one message is handled:

    1. transaction: store it. A STOP is decided here, whatever else is going on. And if the rules
       see that it takes back a yes which is still being written, that happens here too
    2. understand it (rules, perhaps the LLM) and check the pincode
    3. transaction, only if a yes is being written: take it back if the message says so
    4. finish older writes, so that we decide on how things really stand
    5. transaction: decide, and save the new state, our reply and the courier writes
    6. send the writes
    7. transaction for each result: save the new state and tell the customer

Never send before step 3: "don't book it" must not be overtaken by its own request.

No transaction is open in steps 2, 4 and 6. The process may die anywhere: a message counts as
read only in step 5 (or where it is taken back for good), so the next request does the rest
again, and the worker finds everything after step 5 in the outbox. If two requests work on one
message, the first to reach step 5 wins, and the other finds the message read.

In this process only one request at a time reads the messages of a conversation. Else each of
them would ask the LLM about every message before its own. That saves calls and nothing more:
what is right does not depend on it, so a second process would do no harm.

After a handover the bot still answers while nobody holds the conversation: see
decisions/handover.py. `handover_reason` stays until the case is resolved, even while the bot
is talking again. So the desk needs everything that has a reason, not only `handed_over`.

In the database: `conversations.pending` is {"decision_id", "writes"}, where the ID is null for a
proposal. `decisions.replies["withdrawn"]` names the message that took the decision back.
`conversations.closed_at` means that a newer conversation has replaced this one, or that its texts
were deleted (see forget.py).
Timeline kinds from here: conversation_started, message_received, message_read, message_sent,
opted_out, handed_over, person_promised, handover_resolved, taken_over, given_back,
person_acted, conversation_replaced. And from calls.py: call_ringing, call_answered, call_ended.
"""

import asyncio
import re
import uuid
from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager
from dataclasses import dataclass, replace
from datetime import date, datetime
from itertools import count
from typing import overload
from weakref import WeakValueDictionary

import httpx
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from secondknock.clock import IST
from secondknock.config import Settings
from secondknock.contracts import (
    ConversationState,
    Decision,
    DecisionContext,
    Intent,
    Lifecycle,
    PincodeStatus,
    Reason,
    TemplateRef,
    Understanding,
    WriteIntent,
    WriteOp,
)
from secondknock.conversation import calls, staff, store
from secondknock.conversation.couriers import Couriers
from secondknock.conversation.ledger import DatabaseLedger
from secondknock.conversation.opening import open_for
from secondknock.conversation.staff import CannotAct, StaffAction
from secondknock.conversation.store import Arrival, Said, UnknownConversation
from secondknock.db.engine import session_factory
from secondknock.db.models import (
    CONVERSATION_ID_PATTERN,
    Actor,
    Author,
    Brand,
    CallOutcome,
    Channel,
    ConfirmedDecision,
    Conversation,
    Holder,
    Message,
    NdrSource,
    OutboxState,
    OutboxWrite,
    Shipment,
    Understood,
)
from secondknock.db.models import NdrEvent as NdrEventRow
from secondknock.decisions.decide import decide, on_rejected, on_settled, on_silence, on_unclear
from secondknock.decisions.handover import (
    ask_again,
    is_solved_by_success,
    left_for_the_bot,
    matters_after_stop,
    needs_a_person,
    reopened,
    stronger,
)
from secondknock.decisions.staff import after_answer, before_refusal
from secondknock.decisions.state import (
    IN_FLIGHT,
    HandoverReason,
    as_pending,
    expects_address,
    forget,
    known_address,
    pending_ops,
    record,
    returned_to_bot,
)
from secondknock.decisions.withdrawal import (
    Ending,
    Refusal,
    let_go,
    on_withdrawn,
    refused_after_booking,
    refused_before_booking,
    refused_for_good,
    undo,
    what_is_refused,
    withdrawal,
)
from secondknock.outbox.store import Refused, Report, Settled, Trouble, Withdrawn
from secondknock.outbox.writer import Outbox
from secondknock.safety.masking import KnownValues
from secondknock.tms.brand_name import shown_brand
from secondknock.tms.errors import TmsError, TmsUnauthorized, TmsUnavailable
from secondknock.tms.models import NdrEvent, ShipmentState
from secondknock.tms.port import DEFAULT_TOTAL_SECONDS, Courier
from secondknock.tms.remarks import name_of_remark
from secondknock.understanding.address import must_stay_local
from secondknock.understanding.llm import LlmProvider, make_provider
from secondknock.understanding.optout import is_opt_out
from secondknock.understanding.pipeline import MessageContext, read_with_rules, understand
from secondknock.understanding.rules import understand_by_rules

LONGEST_MESSAGE = 500
# Of a longer one we keep the beginning, for the desk.
LONGEST_STORED = 2_000
# An earlier yes gets this long to finish before we answer a new message.
EARLIER_WRITE_SECONDS = 20.0
# Kept back from the caller's time, for the database work after the last courier call.
SAVE_SECONDS = 2.0
# How often a start looks whether the write that it waits for has ended.
START_POLL_SECONDS = 0.5
# Asked about one message at most this often. It is asked again if the conversation changed so
# much meanwhile that the reading may be wrong.
MOST_READINGS = 2
_EARLIER_MESSAGES = 2
# Only true once the courier has confirmed everything that the customer agreed to.
_CLAIMS = frozenset({"already_booked", "return_already_sent"})
# Answers that nobody can give while one of these writes has no result yet.
_DEPENDS_ON = {
    "answer_amount": {WriteOp.PREPAID},
    "answer_amount_online": {WriteOp.PREPAID},
    "done_prepaid": {WriteOp.PREPAID},
    "answer_not_booked": {WriteOp.REATTEMPT},
}


class ConversationEnded(Exception):
    """A newer conversation about the same shipment has replaced this one."""


class NotYours(Exception):
    """Another person, or the bot, holds the conversation, or it is closed."""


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
        couriers = Couriers(settings, db, http)
        provider = make_provider(settings, llm_http, clock=couriers.times.clock)
        yield Engine(db, couriers, provider)


class Engine:
    def __init__(self, db: AsyncEngine, couriers: Couriers, provider: LlmProvider) -> None:
        times = couriers.times
        self.couriers = couriers
        self.outbox = Outbox(db, read_time=times.read_time, timer=times.timer, sleep=times.sleep)
        self._sessions = session_factory(db)
        self._provider = provider
        self._clock = times.clock
        self._timer = times.timer
        self._sleep = times.sleep
        # An entry disappears with the last request that uses it.
        self._readers: WeakValueDictionary[str, asyncio.Lock] = WeakValueDictionary()

    async def background_client(self, tenant_id: uuid.UUID) -> Courier | None:
        return await self.couriers.client_for(tenant_id, "background")

    def _today(self) -> date:
        """The date in India, to complete "23 December"."""
        return self._clock.now().astimezone(IST).date()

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
        """Open the conversation about a failed attempt, or return the one that exists. For an
        older attempt than the latest one that we know, this is the latest conversation.

        An evaluator may play the same shipment again: once the customer has said something,
        the next start opens a new conversation. Raises TmsError if the courier does not answer,
        or if a yes of the conversation before is still not settled when the time is up.
        """
        end = self._timer() + seconds - SAVE_SECONDS
        while True:
            async with self._sessions() as session:
                earlier = await _latest(session, tenant_id, event.awb)
                if known := await _known(session, tenant_id, earlier, event, channel):
                    return Started(known.id, await store.bot_texts(session, known.id))
            client = await self.couriers.client_for(tenant_id)
            if client is None:
                raise TmsUnauthorized
            if earlier:
                await self._finish_writes(tenant_id, earlier.id, end)
                async with self._sessions() as session:
                    earlier = await session.get_one(Conversation, earlier.id)
            if not earlier or not await self._is_writing(earlier.id):
                # Always, although it costs a call: only the shipment says that the customer has
                # opted out, and the failed attempt does not.
                shipment = await client.get_shipment(event.awb, deadline=end)
                async with self._sessions.begin() as session:
                    started = await self._open(
                        session, tenant_id, event, shipment, channel, source, simulated, earlier
                    )
                if started:
                    return started
            # Another request has just taken a yes. We cannot say how things stand before it ends.
            if self._timer() + START_POLL_SECONDS >= end:
                raise TmsUnavailable
            await self._sleep(START_POLL_SECONDS)

    async def _is_writing(self, conversation_id: str) -> bool:
        async with self._sessions() as session:
            return await store.has_open_decision(session, conversation_id)

    async def _open(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        event: NdrEvent,
        shipment: ShipmentState,
        channel: Channel,
        source: NdrSource,
        simulated: bool,
        seen: Conversation | None,
    ) -> Started | None:
        """None if a yes of the conversation before is still being written, or if that
        conversation has changed since we saw it: then `shipment` may be out of date."""
        # Two starts at the same moment go one after the other. Not with a lock on the
        # shipment: everyone else locks the conversation first, and that would be a deadlock.
        name = func.hashtextextended(f"start:{tenant_id}:{event.awb}", 0)
        await session.execute(select(func.pg_advisory_xact_lock(name)))
        earlier = await _latest(session, tenant_id, event.awb)
        if earlier:
            earlier = await store.lock(session, earlier.id)
        # Once more, because another start may have come in between.
        if known := await _known(session, tenant_id, earlier, event, channel):
            return Started(known.id, await store.bot_texts(session, known.id))
        if earlier:
            if seen is None or (earlier.id, earlier.version) != (seen.id, seen.version):
                return None
            if await store.has_open_decision(session, earlier.id):
                return None

        shipment_id = await self._save_shipment(session, tenant_id, event, shipment)
        event_id = await _save_event(session, tenant_id, shipment_id, event, source)
        if earlier:
            await calls.end_open(session, earlier, CallOutcome.REPLACED, self._clock.now())
            _replace(session, earlier, self._clock.now())

        saved = await session.get_one(Shipment, shipment_id, populate_existing=True)
        policy = await store.policy_of(session, saved.brand_id)
        opening = open_for(event, shipment, policy, self._today())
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
        if shipment.opted_out and not await store.is_blocked(session, row):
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
        shipment: ShipmentState,
    ) -> uuid.UUID:
        address, booking = shipment.address, shipment.next_attempt
        query = select(Brand.name, Brand.id).where(Brand.tenant_id == tenant_id)
        brands = {name: brand_id for name, brand_id in await session.execute(query)}
        # A shop with one brand means that one, whatever the courier calls it.
        only = next(iter(brands.values())) if len(brands) == 1 else None
        values = {
            "brand_id": brands.get(event.brand or "", only),
            "brand_name": shown_brand(event.brand),
            "status": clean(shipment.status),
            "payment_mode": clean(shipment.payment_mode),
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
            "opted_out": shipment.opted_out,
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
        said = await self._receive(conversation_id, text, channel, client_message_id, seconds)
        return tuple(one.text for one in said)

    async def hear(
        self,
        conversation_id: str,
        text: str,
        *,
        call_id: uuid.UUID,
        client_message_id: str,
        seconds: float,
    ) -> tuple[Said, ...]:
        """Act on what the customer said in a call, exactly as if they had written it."""
        return await self._receive(
            conversation_id, text, Channel.WEB_CHAT, client_message_id, seconds, call_id
        )

    async def _receive(
        self,
        conversation_id: str,
        text: str,
        channel: Channel,
        client_message_id: str | None,
        seconds: float,
        call_id: uuid.UUID | None = None,
    ) -> tuple[Said, ...]:
        end = self._timer() + seconds - SAVE_SECONDS
        text, client_message_id = clean(text), clean(client_message_id)
        arrival = await self._take_in(conversation_id, channel, text, client_message_id, call_id)
        async with self._turn(conversation_id, end) as is_our_turn:
            await self._read_up_to(arrival, end, by_rules=not is_our_turn)
        await self._finish_writes(arrival.tenant_id, conversation_id, end)
        await self._tell_waiting(conversation_id)
        async with self._sessions() as session:
            return await store.answers_to(session, arrival)

    @asynccontextmanager
    async def _turn(self, conversation_id: str, end: float) -> AsyncIterator[bool]:
        """Wait until no other request reads this conversation. False if the time is up first."""
        lock = self._readers.setdefault(conversation_id, asyncio.Lock())
        try:
            async with asyncio.timeout(max(end - self._timer(), 0)):
                await lock.acquire()
        except TimeoutError:
            yield False
            return
        try:
            yield True
        finally:
            lock.release()

    async def _read_up_to(self, arrival: Arrival, end: float, *, by_rules: bool) -> None:
        """Read what is unread, oldest first, and this message last."""
        reading: uuid.UUID | None = None
        first_attempt = 0
        for attempt in count(1):
            async with self._sessions() as session:
                message = await store.next_unread(
                    session, arrival.conversation_id, up_to=arrival.seq
                )
            if message is None:
                return
            if message.id != reading:
                reading, first_attempt = message.id, attempt
            # Reading by rules always ends with an answer, so this loop ends too.
            in_a_hurry = attempt - first_attempt >= MOST_READINGS or self._timer() >= end
            await self._read(message, end, by_rules=by_rules or in_a_hurry)

    async def _take_in(
        self,
        conversation_id: str,
        channel: Channel,
        text: str,
        client_message_id: str | None,
        call_id: uuid.UUID | None = None,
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
            if call_id is None:
                # They would rather write, and the assistant answers them there.
                await calls.end_open(session, row, CallOutcome.TYPED, self._clock.now())
            arrival = await store.add_customer_message(
                session, row, stored, client_message_id, call_id
            )
            state = await store.read_state(session, row)
            if stop:
                question = await self._last_question(session, row, state)
                u = _only_stop(text, row, state, self._today(), question)
                state, _ = await self._take_back(session, row, state, u, text, arrival.message_id)
                await self._decide(session, row, state, u, arrival.message_id)
            elif _is_silent(row, state):
                # Nobody answers, but "don't book it" still counts.
                u = _NOTHING_SAID
                await self._take_back(session, row, state, u, text, arrival.message_id)
                store.mark_read(session, row, arrival.message_id)
                # So nobody can give the chat back without having seen this.
                row.version += 1
            elif reading := _sure_reading(text, state, self._today()):
                _, is_answered = await self._take_back(
                    session, row, state, reading, text, arrival.message_id
                )
                if is_answered:
                    store.mark_read(session, row, arrival.message_id, reading)
        return arrival

    async def _read(self, message: Message, end: float, *, by_rules: bool) -> None:
        """Steps 2 to 5 for one message. If the conversation changed so much meanwhile that
        our reading may be wrong, nothing is saved and the caller comes again. Not with
        `by_rules`: then we read it once more on the spot, without the LLM."""
        async with self._sessions() as session:
            row = await session.get_one(Conversation, message.conversation_id)
            state = await store.read_state(session, row)
            context = await self._message_context(session, row, state, message)
        too_long = len(message.text) > LONGEST_MESSAGE
        if too_long or _is_silent(row, state) or not message.text.strip():
            u, pincode = _NOTHING_SAID, PincodeStatus.UNCHECKED
        else:
            if state.lifecycle is Lifecycle.HANDED_OVER and needs_a_person(row.handover_reason):
                by_rules = True  # Whatever it says, a person must answer it.
            u = await self._understand(message, row, context, end, by_rules=by_rules)
            pincode = await self._check_pincode(row.tenant_id, u, end)

        if await self._is_writing(message.conversation_id):
            async with self._sessions.begin() as session:
                row = await store.lock(session, message.conversation_id)
                if not await store.is_unread(session, message.id):
                    return
                state = await store.read_state(session, row)
                _, is_answered = await self._take_back(
                    session, row, state, u, message.text, message.id
                )
                if is_answered:
                    store.mark_read(session, row, message.id, u)
                    return
            soon = min(end, self._timer() + EARLIER_WRITE_SECONDS)
            await self._finish_writes(message.tenant_id, message.conversation_id, soon)

        async with self._sessions.begin() as session:
            row = await store.lock(session, message.conversation_id)
            if not await store.is_unread(session, message.id):
                return
            state = await store.read_state(session, row)
            if row.closed_at or _is_silent(row, state):
                store.mark_read(session, row, message.id)
                return
            # Once more, because a yes may have come in from somewhere else since.
            state, is_answered = await self._take_back(
                session, row, state, u, message.text, message.id
            )
            if is_answered:
                store.mark_read(session, row, message.id, u)
                return
            if expects_address(state) != context.expecting_address and not too_long:
                if not by_rules:
                    return
                u = understand_by_rules(message.text, expects_address(state), self._today())
                pincode = PincodeStatus.UNCHECKED
            if state.lifecycle is Lifecycle.HANDED_OVER:
                policy = (await store.context_of(session, row, self._clock.now(), pincode)).policy
                opened = reopened(state, u, row.handover_reason, policy)
                if opened is None:
                    store.mark_read(session, row, message.id, u)
                    await self._promise_person(session, row, message.id)
                    return
                state = opened
            if too_long:
                store.mark_read(session, row, message.id)
                refs = (TemplateRef("message_too_long"),)
                await store.say(session, row, refs, reply_to=message.id)
                return
            asked = state.lifecycle is Lifecycle.AWAITING_CONFIRMATION
            if asked and await store.has_proposed_since(session, message):
                # Their yes crossed with our question, so it is no answer to it. Ask again.
                u = replace(u, intents=u.intents - {Intent.CONFIRM})
            if state.lifecycle is Lifecycle.WRITING:
                # A "no" that takes something back was handled above. "Don't cancel", for one,
                # agrees with what we are doing.
                u = replace(u, intents=u.intents - {Intent.DENY})
            refused = what_is_refused(message.text)
            await self._decide(session, row, state, u, message.id, pincode, refused=refused)

    async def _understand(
        self,
        message: Message,
        row: Conversation,
        context: MessageContext,
        end: float,
        *,
        by_rules: bool,
    ) -> Understanding:
        if not by_rules:
            ledger = DatabaseLedger(self._sessions, row.tenant_id, row.id, message.id)
            try:
                async with asyncio.timeout(max(end - self._timer(), 0)):
                    return await understand(message.text, context, self._provider, ledger)
            except TimeoutError:
                pass  # The rules read it in no time.
        return read_with_rules(
            message.text, context.expecting_address, context.today, context.question
        )

    async def _promise_person(
        self, session: AsyncSession, row: Conversation, message_id: uuid.UUID
    ) -> None:
        """Say that a person will answer, once after each handover. Then stay silent."""
        if not await store.has_promised_person(session, row):
            store.note(session, row, Actor.BOT, "person_promised")
            await store.say(session, row, (TemplateRef("handover"),), reply_to=message_id)

    async def _take_back(
        self,
        session: AsyncSession,
        row: Conversation,
        state: ConversationState,
        u: Understanding,
        text: str,
        message_id: uuid.UUID,
    ) -> tuple[ConversationState, bool]:
        """If the message takes back a yes that is still being written, do that now.

        Returns the state to go on with, and True if the message needs no other answer than the
        result of what it took back. The caller has locked the conversation, and `withdraw` locks
        the queue. So a worker either claimed the write before this, and will tell us what became
        of it, or it finds nothing to send.
        """
        sending = await store.open_ops(session, row.id)
        if not sending:
            return state, False
        now, before = self._clock.now(), state
        context = await store.context_of(session, row, now, PincodeStatus.UNCHECKED)
        if row.holder == Holder.HUMAN:
            # Only clear words count here: a bare "no" may answer the person.
            heard = replace(state, lifecycle=Lifecycle.HANDED_OVER)
        else:
            if state.lifecycle is Lifecycle.HANDED_OVER:
                state = reopened(state, u, row.handover_reason, context.policy) or state
            heard = state
        refused = what_is_refused(text) if len(text) <= LONGEST_MESSAGE else None
        wish = withdrawal(heard, u, context, sending, refused=refused)
        if wish is None:
            return before, False
        taken = await self.outbox.withdraw(session, row.id, row.shipment_id, wish.ops)
        if not taken:
            return before, False

        is_answer = wish.for_good and not u.intents & {Intent.HUMAN, Intent.OPT_OUT}
        decisions = {one.decision_id for one in taken}
        await store.note_withdrawal(
            session, decisions, message_id, now, for_good=wish.for_good, is_answer=is_answer
        )
        owner = store.pending_decision(row) if state.lifecycle in IN_FLIGHT else None
        # `decide` noted these as done when the customer moved on from them.
        noted = [one.write for one in taken if one.is_new and one.decision_id != owner]
        if noted:
            state = undo(state, noted, await store.confirmed_booking(session, row))
        mine = [one for one in taken if one.decision_id == owner]
        # A return that may be under way is not a wish that they can change. `decide` gives it
        # to a person.
        is_returning = any(one.in_doubt and one.write.op is WriteOp.RTO for one in mine)
        if wish.for_good:
            state = refused_for_good(state, u, context.policy)
        elif mine and state.lifecycle is Lifecycle.WRITING and not is_returning:
            state = let_go(state, [one.write for one in mine])
        if state != before:
            store.write_state(row, state)
        return state, is_answer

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
            question=await self._last_question(session, row, state),
            today=self._today(),
        )

    async def _last_question(
        self, session: AsyncSession, row: Conversation, state: ConversationState
    ) -> tuple[TemplateRef, ...]:
        """Our latest message. The stored one leaves the new address out, and we need it to
        see that "yes, 46-A is right" only repeats what we showed."""
        told = known_address(state)
        address = ", ".join(part for part in (told.line1, told.landmark, told.pincode) if part)
        refs = await store.last_question(session, row.id)
        if state.lifecycle is not Lifecycle.AWAITING_CONFIRMATION:
            # A person had the chat meanwhile, so what we proposed before is void. "Tomorrow
            # evening" is then a new wish, and no yes to that proposal.
            refs = tuple(ref for ref in refs if ref.key != "confirm")
        return tuple(
            replace(ref, params={**ref.params, "address": address})
            if ref.key in ("detail_address", "detail_address_part")
            else ref
            for ref in refs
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
        *,
        refused: Refusal | None = None,
    ) -> None:
        context = await store.context_of(session, row, self._clock.now(), pincode)
        if refused and await store.has_open_decision(session, row.id):
            refused = None  # We do not know yet what is booked.
        decision = (
            refused_after_booking(state, u, context, refused)
            or refused_before_booking(state, u, context, refused)
            or decide(state, u, context)
        )
        claims = any(ref.key in _CLAIMS for ref in decision.replies)
        if claims and await store.has_open_decision(session, row.id):
            decision = _without_claims(decision)
        if any(ref.key in _DEPENDS_ON for ref in decision.replies):
            decision = _without_guesses(decision, await store.unreported_ops(session, row.id))
        store.mark_read(session, row, message_id, u)
        await self._save(session, row, decision, message_id, Understood(u.source))

    async def _save(
        self,
        session: AsyncSession,
        row: Conversation,
        decision: Decision,
        message_id: uuid.UUID | None,
        understood_by: Understood,
        *,
        late: bool = False,
        action: StaffAction | None = None,
        while_held: bool = False,
    ) -> bool:
        """Save the state, the courier writes and our reply together. True if there are writes.

        With `action`, a person has decided this, and no message of the customer.
        """
        user_id = action.user_id if action else None
        replies, decision_id = decision.replies, None
        if decision.writes:
            # These have to wait for any older write that is still in doubt.
            await self.outbox.hurry(session, row.shipment_id)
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
                    user_id=user_id,
                    basis=action.basis.value if action else None,
                    action_id=action.id if action else None,
                    # The customer has asked nothing here, so nobody tells them to wait.
                    waiting_told_at=self._clock.now() if action else None,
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
            await store.block(session, row, by_person=user_id)
            if row.handover_reason and not matters_after_stop(row.handover_reason):
                self._resolve_handover(session, row)
        if decision.handover_reason:
            self._note_handover(session, row, Actor.BOT, HandoverReason(decision.handover_reason))
        await store.say(
            session, row, replies, reply_to=message_id, late=late, while_held=while_held
        )
        if stopped:
            # After the goodbye, because the voice says that one too.
            await calls.end_open(session, row, CallOutcome.STOPPED, self._clock.now())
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
            taken = {WriteOp(w.op) for w in writes if w.error_code == Trouble.WITHDRAWN}
            if isinstance(result, Refused) or not (
                owner == decision_id or isinstance(result, Settled | Withdrawn)
            ):
                state = _without_undone(state, writes, taken, is_awaited=owner == decision_id)

            if isinstance(result, Withdrawn):
                newer = None  # `on_withdrawn` looks after it.
                dropped = [w for w in writes if w.error_code == Trouble.EARLIER_FAILED]
                if dropped and owner != decision_id:
                    # `decide` noted the booking as done when the customer moved on.
                    unwritten = [WriteIntent(WriteOp(w.op), w.payload) for w in dropped]
                    booked = await store.confirmed_booking(session, row)
                    state = undo(state, unwritten, booked)
                ending = Ending(
                    writes=[WriteIntent(WriteOp(w.op), w.payload) for w in writes],
                    done=result.done,
                    too_late=result.too_late,
                    for_good=store.is_withdrawn_for_good(saved),
                    is_awaited=owner == decision_id,
                    has_newer_wish=await self._has_newer_wish(session, row, state, decision_id),
                    others_open=await store.has_open_decision(session, row.id),
                    earlier_failed=bool(dropped),
                )
                unchecked = PincodeStatus.UNCHECKED
                context = await store.context_of(session, row, self._clock.now(), unchecked)
                decision = on_withdrawn(state, ending, context)
            elif isinstance(result, Settled):
                replies = store.saved_refs(saved, "on_settled")
                decision = on_settled(state, replies, newer_in_flight=newer is not None)
            elif isinstance(result, Refused):
                unchecked = PincodeStatus.UNCHECKED
                context = await store.context_of(session, row, self._clock.now(), unchecked)
                asked = before_refusal(state) if saved.user_id else state
                decision = on_rejected(asked, result.op, result.code, context)
            else:
                if owner == decision_id:
                    # What the courier did confirm before that is known, and must not be asked
                    # for or written again.
                    done = [w for w in writes if w.state == OutboxState.SETTLED]
                    state = record(state, [WriteIntent(WriteOp(w.op), w.payload) for w in done])
                decision = on_unclear(state, store.saved_refs(saved, "on_unresolved"))
            if newer and decision.state.lifecycle in IN_FLIGHT:
                # A later yes is still in the queue, and its result must find it here.
                decision = replace(decision, state=replace(decision.state, pending=newer))
            # Good news about what a person has done is the one thing that we say while they hold
            # the conversation.
            is_news = saved.user_id is not None and isinstance(result, Settled)
            if saved.user_id and not isinstance(result, Withdrawn):
                is_held = row.holder == Holder.HUMAN
                decision = after_answer(decision, state, is_done=is_news, is_held=is_held)
            late = saved.waiting_told_at is not None
            by, reply_to = Understood(saved.understood_by), store.answered_message(saved)
            has_writes = await self._save(
                session, row, decision, reply_to, by, late=late, while_held=is_news
            )
            if isinstance(result, Settled) and decision.state.lifecycle is Lifecycle.DONE:
                self._close_handover(session, row, {WriteOp(w.op) for w in writes})
            return has_writes

    async def _has_newer_wish(
        self,
        session: AsyncSession,
        row: Conversation,
        state: ConversationState,
        decision_id: uuid.UUID,
    ) -> bool:
        """True if they want another day, or a return, by now, and still want it."""
        if pending_ops(state).isdisjoint({WriteOp.REATTEMPT, WriteOp.RTO}):
            return False
        if state.lifecycle not in IN_FLIGHT:
            return state.lifecycle is Lifecycle.AWAITING_CONFIRMATION
        owner = store.pending_decision(row)
        if owner is None or owner == decision_id:
            return False
        newer = await session.get_one(ConfirmedDecision, owner)
        return not store.is_withdrawn_for_good(newer)

    def _close_handover(self, session: AsyncSession, row: Conversation, ops: set[WriteOp]) -> None:
        """The bot has solved it after all, so no person has to look at it any more."""
        is_solved = not ops.isdisjoint({WriteOp.REATTEMPT, WriteOp.RTO})
        if not is_solved or row.holder == Holder.HUMAN:
            return
        if is_solved_by_success(row.handover_reason):
            self._resolve_handover(session, row)

    def _note_handover(
        self, session: AsyncSession, row: Conversation, actor: Actor, reason: HandoverReason
    ) -> None:
        row.handover_reason = stronger(row.handover_reason, reason)
        store.note(session, row, actor, "handed_over", {"reason": str(reason)})

    def _resolve_handover(self, session: AsyncSession, row: Conversation) -> None:
        data = {"reason": row.handover_reason}
        store.note(session, row, Actor.BOT, "handover_resolved", data)
        row.handover_reason = None

    async def _tell_waiting(self, conversation_id: str) -> None:
        """Our time is up and the courier has not confirmed. Say that, and nothing more."""
        async with self._sessions.begin() as session:
            row = await store.lock(session, conversation_id)
            answered = set()
            for saved in await store.untold_decisions(session, row):
                saved.waiting_told_at = self._clock.now()
                refs = store.saved_refs(saved, "on_unresolved")
                reply_to = store.answered_message(saved)
                if reply_to != saved.message_id:
                    # One message can take back two decisions. It gets one answer.
                    refs = () if reply_to in answered else (TemplateRef("received"),)
                    answered.add(reply_to)
                await store.say(session, row, refs, reply_to=reply_to)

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
                or await calls.open_call(session, conversation_id)
            ):
                return False
            return await self.after_silence(session, row, reminded=reminded)

    async def after_silence(
        self, session: AsyncSession, row: Conversation, *, reminded: bool
    ) -> bool:
        """The reminder, or a person. In the transaction of the caller, who has locked the row
        and has checked that the customer really owes us an answer."""
        state = await store.read_state(session, row)
        decision = on_silence(state, reminded)
        if decision == Decision(state):
            return False
        store.write_state(row, decision.state)
        if decision.handover_reason:
            reason = HandoverReason(decision.handover_reason)
            self._note_handover(session, row, Actor.SYSTEM, reason)
        await store.say(session, row, decision.replies, reply_to=None)
        return True

    async def ask_in_call(self, session: AsyncSession, row: Conversation) -> tuple[Said, ...]:
        """Say the open question once more, because a call has just begun. The same conditions."""
        state = await store.read_state(session, row)
        if state.lifecycle is Lifecycle.AWAITING_CONFIRMATION and state.pending:
            # What the reminder says about an open proposal, without its first line.
            decision = on_silence(state, reminded=False)
            decision = replace(decision, replies=decision.replies[1:])
        else:
            unchecked = PincodeStatus.UNCHECKED
            context = await store.context_of(session, row, self._clock.now(), unchecked)
            decision = ask_again(state, context)
        store.write_state(row, decision.state)
        await store.say(session, row, decision.replies, reply_to=None)
        return await store.last_said(session, row.id)

    async def take_over(self, conversation_id: str, user_id: uuid.UUID, version: int) -> bool:
        async with self._sessions.begin() as session:
            row = await store.lock(session, conversation_id)
            if row.version != version or row.holder == Holder.HUMAN or row.closed_at:
                return False
            is_stopped = (await store.read_state(session, row)).lifecycle is Lifecycle.OPTED_OUT
            if is_stopped and row.handover_reason is None:
                # Nobody may write to them any more. With a reason, somebody still has to look
                # at it and close the case, and `say_as_person` refuses every message.
                return False
            await calls.end_open(session, row, CallOutcome.TAKEN_OVER, self._clock.now())
            row.holder, row.held_by = Holder.HUMAN.value, user_id
            row.version += 1
            store.note(session, row, Actor.HUMAN, "taken_over", user_id=user_id)
            return True

    async def give_back(
        self, conversation_id: str, user_id: uuid.UUID, version: int, *, as_admin: bool = False
    ) -> bool:
        """With `as_admin`, also if somebody else holds it: that user may be disabled by now.
        The caller checks that this user is an admin."""
        async with self._sessions.begin() as session:
            row = await store.lock(session, conversation_id)
            is_theirs = row.held_by == user_id or as_admin
            if row.version != version or row.holder != Holder.HUMAN or not is_theirs:
                return False
            with_courier = store.pending_decision(row) is not None
            state = await store.read_state(session, row)
            store.write_state(row, returned_to_bot(state, with_courier=with_courier))
            # If the courier's answer was unclear, only the person knows how things stand.
            was_unclear = row.handover_reason == HandoverReason.COURIER_UNCLEAR
            row.holder, row.held_by, row.handover_reason = Holder.BOT.value, None, None
            store.note(session, row, Actor.HUMAN, "given_back", user_id=user_id)
            await self._answer_what_was_left(session, row, was_unclear=was_unclear)
            return True

    async def _answer_what_was_left(
        self, session: AsyncSession, row: Conversation, *, was_unclear: bool
    ) -> None:
        """If the customer wrote last, nobody has answered them, and nothing else ever would. The
        same if our last word was "we will confirm it here" and the result came meanwhile, or if
        the person has only corrected something, and nobody has asked for a day since.

        A clear request gets the proposal that it would have got from the bot. If there is none,
        we ask our own question again. A "yes" is never one: it may have been meant for the person.
        """
        message = await store.last_message(session, row.id)
        if message is None or message.author == Author.HUMAN or row.closed_at:
            return
        said = (message.template_key or "").split("+")
        owes_result = "received" in said
        state = await store.read_state(session, row)
        owes_question = state.needs_slot and said[-1].startswith("done_")
        if message.author == Author.BOT and not owes_result and not owes_question:
            return
        if state.lifecycle is Lifecycle.OPTED_OUT or await store.has_open_decision(session, row.id):
            return  # Silence, or the result of the write is the answer.
        while unread := await store.next_unread(session, row.id):
            store.mark_read(session, row, unread.id)
        # The courier checks a new pincode when we write. Nothing is asked in a transaction.
        unchecked = PincodeStatus.UNCHECKED
        context = await store.context_of(session, row, self._clock.now(), unchecked)
        decision = await self._decide_what_was_left(session, row, state, context)
        if decision is None:
            decision = ask_again(state, context, owes_result=owes_result and not was_unclear)
        reply_to = message.id if message.author == Author.CUSTOMER else None
        await self._save(session, row, decision, reply_to, Understood.RULE, late=owes_result)

    async def _decide_what_was_left(
        self,
        session: AsyncSession,
        row: Conversation,
        state: ConversationState,
        context: DecisionContext,
    ) -> Decision | None:
        """Take in, one after the other, what they wrote to the person: "Monday", "in the evening".
        By the rules only, because the LLM must not be asked while the conversation is locked."""
        decision: Decision | None = None
        for message in await store.unanswered(session, row):
            if len(message.text) > LONGEST_MESSAGE or state.lifecycle is Lifecycle.HANDED_OVER:
                continue
            u = read_with_rules(message.text, expects_address(state), self._today(), ())
            if (wish := left_for_the_bot(u)) is None:
                continue
            refused = what_is_refused(message.text)
            decision = (
                refused_after_booking(state, wish, context, refused)
                or refused_before_booking(state, wish, context, refused)
                or decide(state, wish, context)
            )
            state = decision.state
            store.mark_read(session, row, message.id, wish)
        return decision

    async def say_as_person(
        self, conversation_id: str, user_id: uuid.UUID, text: str, client_message_id: str
    ) -> None:
        async with self._sessions.begin() as session:
            row = await store.lock(session, conversation_id)
            if await store.has_client_message(session, row, client_message_id):
                # It was sent, whoever holds the conversation by now.
                return
            if await store.is_blocked(session, row):
                raise OptedOut
            # Where a conversation has been replaced, the customer cannot answer any more.
            if row.closed_at or row.held_by != user_id:
                raise NotYours
            await store.add_human_message(session, row, user_id, text, client_message_id)

    async def act_as_person(
        self,
        conversation_id: str,
        action: StaffAction,
        version: int,
        *,
        seconds: float = DEFAULT_TOTAL_SECONDS,
    ) -> None:
        """From here on it is a decision like any other: queued with its key, sent once, proved
        by the courier's own record, and finished by the worker if we do not live to see it."""
        end = self._timer() + seconds - SAVE_SECONDS
        async with self._sessions() as session:
            row = await session.get_one(Conversation, conversation_id)
            is_new = not await staff.is_known(session, row, action)
            if is_new:
                try:
                    await staff.check(session, row, action, version, self._clock.now())
                except CannotAct:
                    # A second click must not be refused because the first one was saved just
                    # after we had looked.
                    if not await staff.is_known(session, row, action):
                        raise
                    is_new = False
        if is_new:
            pincode = await self._must_be_served(row.tenant_id, action.write, end)
            async with self._sessions.begin() as session:
                row = await store.lock(session, conversation_id)
                if not await staff.is_known(session, row, action):
                    now = self._clock.now()
                    decision = await staff.check(session, row, action, version, now, pincode)
                    data = {"op": action.write.op.value, "basis": action.basis.value}
                    user_id = action.user_id
                    store.note(session, row, Actor.HUMAN, "person_acted", data, user_id=user_id)
                    by = Understood.PERSON
                    await self._save(session, row, decision, None, by, action=action)
        await self._finish_writes(row.tenant_id, conversation_id, end)

    async def _must_be_served(
        self, tenant_id: uuid.UUID, write: WriteIntent, end: float
    ) -> PincodeStatus:
        """What the courier says about the pincode of a new address. A customer may go on if it
        does not answer, because the bot asks again later. A person wants to know it now."""
        pincode = write.payload.get("pincode")
        if write.op is not WriteOp.ADDRESS or pincode is None:
            return PincodeStatus.UNCHECKED
        client = await self.couriers.client_for(tenant_id)
        if client is None:
            raise TmsUnauthorized
        return await client.check_pincode(pincode, deadline=end)


# --- small helpers -----------------------------------------------------------------------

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


def _is_silent(row: Conversation, state: ConversationState) -> bool:
    return row.holder == Holder.HUMAN or state.lifecycle is Lifecycle.OPTED_OUT


def _sure_reading(text: str, state: ConversationState, today: date) -> Understanding | None:
    """What the message means, if the LLM will not be asked about it, or if it must not wait for
    the LLM because it says "don't come"."""
    if len(text) > LONGEST_MESSAGE:
        return None
    expecting = expects_address(state)
    u = understand_by_rules(text, expecting, today)
    if not u.needs_clarification or must_stay_local(text, expecting):
        return u
    return u if what_is_refused(text) is Refusal.VISIT else None


def _without_undone(
    state: ConversationState,
    writes: Sequence[OutboxWrite],
    taken: set[WriteOp],
    *,
    is_awaited: bool,
) -> ConversationState:
    """The state in which a refusal, or no answer at all, makes sense.

    If the customer had moved on, we had noted the decision as done, and must forget that. What
    they took back was never noted, and must not be called done because a later write failed.
    """
    if not is_awaited:
        undone = {WriteOp(w.op) for w in writes if w.state != OutboxState.SETTLED}
        return replace(forget(state, undone - taken), pending=None)
    wanted = state.pending.writes if state.pending else ()
    return replace(state, pending=as_pending(tuple(w for w in wanted if w.op not in taken)))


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


def _only_stop(
    text: str,
    row: Conversation,
    state: ConversationState,
    today: date,
    question: Sequence[TemplateRef],
) -> Understanding:
    """What a message with STOP means. A yes counts only if it answers the bot's question."""
    stop = Understanding(frozenset({Intent.OPT_OUT}), "rule")
    if len(text) > LONGEST_MESSAGE or row.holder == Holder.HUMAN or row.closed_at:
        return stop
    u = read_with_rules(text, expects_address(state), today, question)
    return u if Intent.OPT_OUT in u.intents else stop


def _without_claims(decision: Decision) -> Decision:
    """An older yes is still with the courier, so nothing may be called booked or returned."""
    replies = tuple(
        TemplateRef("received") if ref.key in _CLAIMS else ref for ref in decision.replies
    )
    return replace(
        decision, state=replace(decision.state, lifecycle=Lifecycle.WRITING), replies=replies
    )


def _without_guesses(decision: Decision, unreported: frozenset[WriteOp]) -> Decision:
    """The answer to a question may depend on a write that has no result yet."""
    replies: list[TemplateRef] = []
    for ref in decision.replies:
        is_known = unreported.isdisjoint(_DEPENDS_ON.get(ref.key, ()))
        answer = ref if is_known else TemplateRef("received")
        if answer not in replies:
            replies.append(answer)
    return replace(decision, replies=tuple(replies))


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


async def _known(
    session: AsyncSession,
    tenant_id: uuid.UUID,
    latest: Conversation | None,
    event: NdrEvent,
    channel: Channel,
) -> Conversation | None:
    """The conversation that makes a new one about this attempt needless. News can arrive late
    and in any order: it must never close a conversation about a later attempt."""
    if latest is None:
        return None
    ndr = await session.get(NdrEventRow, latest.ndr_event_id) if latest.ndr_event_id else None
    is_same = ndr is not None and ndr.ndr_id == event.ndr_id and latest.channel == channel
    if channel is Channel.EVALUATION:
        # An evaluator may play the same attempt again.
        return latest if is_same and not await store.has_customer_spoken(session, latest) else None
    if is_same:
        return latest
    if ndr and ndr.attempted_at and event.attempted_at and event.attempted_at < ndr.attempted_at:
        return latest
    query = (
        select(Conversation)
        .join(NdrEventRow, NdrEventRow.id == Conversation.ndr_event_id)
        .where(
            Conversation.tenant_id == tenant_id,
            Conversation.shipment_id == latest.shipment_id,
            Conversation.channel == channel,
            NdrEventRow.ndr_id == event.ndr_id,
        )
        .order_by(Conversation.created_at.desc())
        .limit(1)
    )
    return await session.scalar(query)


async def _save_event(
    session: AsyncSession,
    tenant_id: uuid.UUID,
    shipment_id: uuid.UUID,
    event: NdrEvent,
    source: NdrSource,
) -> uuid.UUID:
    is_open, remark = event.status == "open", name_of_remark(event.courier_remark)
    statement = (
        insert(NdrEventRow)
        .values(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            shipment_id=shipment_id,
            ndr_id=event.ndr_id,
            reason=Reason.parse(event.reason_code).value,
            remark=remark,
            attempt_no=event.attempt_no,
            attempted_at=event.attempted_at,
            is_open=is_open,
            source=source.value,
        )
        .on_conflict_do_update(
            index_elements=["tenant_id", "ndr_id"], set_={"is_open": is_open, "remark": remark}
        )
        .returning(NdrEventRow.id)
    )
    return (await session.execute(statement)).scalar_one()


def _replace(session: AsyncSession, row: Conversation, now: datetime) -> None:
    """End an old conversation. A STOP in it still counts, but it is no case for the desk any
    more. That somebody was needed stays in the timeline."""
    row.closed_at = now
    row.holder, row.held_by, row.handover_reason = Holder.BOT.value, None, None
    if row.lifecycle not in (Lifecycle.DONE, Lifecycle.OPTED_OUT):
        row.lifecycle = Lifecycle.CLOSED.value
    row.version += 1
    store.note(session, row, Actor.SYSTEM, "conversation_replaced")
