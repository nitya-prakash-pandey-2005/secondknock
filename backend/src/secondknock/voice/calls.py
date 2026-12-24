"""The voice call from the first ring to the goodbye.

`Caller` rings and hangs up. The worker needs no more: it calls who did not answer the reminder,
and it ends the calls that nobody answers. `Voice` also listens and answers, for the API.

One turn:

    1. transaction: is this call still going on, and is this the page that answered it?
    2. the speech service turns the sound into text. No transaction is open
    3. `Engine.hear` does what it does with a written message. The yes rule, STOP and the courier
       writes know nothing about calls
    4. transaction: does the call go on?

If an answer gets lost, the page sends the same turn again with the same ID. What was understood
the first time counts, so a "yes" books once and is paid for once.

A call ends with its reason in the timeline. If the customer has no answer by then, the case goes
to a person, as it does after a reminder that nobody answers.
"""

import asyncio
import logging
import uuid
from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from weakref import WeakValueDictionary

import httpx
from sqlalchemy import ColumnElement, and_, or_, select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from secondknock.config import Settings
from secondknock.contracts import Language, Lifecycle, TemplateRef, WriteOp
from secondknock.conversation import calls, store
from secondknock.conversation.engine import Engine
from secondknock.conversation.store import Said
from secondknock.db.engine import session_factory
from secondknock.db.models import (
    Call,
    CallAsker,
    CallOutcome,
    CallState,
    Channel,
    Conversation,
    Holder,
    SpeechOutcome,
)
from secondknock.decisions.state import pending_ops
from secondknock.replies.render import RenderError
from secondknock.replies.speech import (
    ABOUT_ADDRESS,
    CallLine,
    Spoken,
    say_line,
    say_private,
    say_reply,
)
from secondknock.voice import audio
from secondknock.voice.ledger import SpeechLedger
from secondknock.voice.recogniser import Recogniser, make_recogniser

ENGINE_SECONDS = 60.0

_log = logging.getLogger(__name__)


class VoiceEvent(StrEnum):
    NOT_RECORDED = "speech_cost_not_recorded"


class NoCall(Exception):
    """This conversation has no call."""


class CallOver(Exception):
    """It ended before this request came in."""


class OtherPage(Exception):
    """The customer answered it in another window."""


@dataclass(frozen=True, slots=True)
class Step:
    """What the voice says now. With an outcome, the call is over after it."""

    language: Language
    say: tuple[Spoken, ...]
    heard: str | None = None
    outcome: CallOutcome | None = None


class Caller:
    def __init__(self, db: AsyncEngine, engine: Engine) -> None:
        self._sessions = session_factory(db)
        self._engine = engine
        self._ledger = SpeechLedger(self._sessions)
        self._clock = engine.couriers.times.clock

    async def may_ring(self) -> bool:
        """False when today's money is nearly spent. Then everything goes on without calls."""
        return await self._ledger.may_start(self._clock.now())

    async def ring(self, conversation_id: str, version: int) -> bool:
        """The reminder has had no answer. False: something has happened, or they had a call."""
        async with self._sessions.begin() as session:
            row = await store.lock(session, conversation_id)
            if row.version != version or not await calls.may_ring(session, row):
                return False
            if not await store.has_reminded(session, row):
                return False
            calls.ring(session, row, CallAsker.SILENCE, self._clock.now())
            return True

    async def ring_now(self, conversation_id: str) -> bool:
        """For a visitor who does not want to wait. Both waits are skipped and nothing else, so
        the reminder still comes before the call."""
        async with self._sessions.begin() as session:
            row = await store.lock(session, conversation_id, Channel.WEB_CHAT)
            if not await calls.may_ring(session, row):
                return False
            if not await store.has_reminded(session, row):
                await self._engine.after_silence(session, row, reminded=False)
            calls.ring(session, row, CallAsker.VISITOR, self._clock.now())
            return True

    async def end(
        self, conversation_id: str, outcome: CallOutcome, device: uuid.UUID | None = None
    ) -> None:
        """End the call, if there is one. Another window cannot end it once it is answered."""
        async with self._sessions.begin() as session:
            row = await store.lock(session, conversation_id, Channel.WEB_CHAT)
            call = await calls.open_call(session, conversation_id)
            if call is None:
                return
            if call.state == CallState.ACTIVE and call.device != device:
                raise OtherPage
            await self._end(session, row, call, outcome)

    async def abandoned(self) -> Sequence[str]:
        """The calls that nobody has answered in time, and those whose page is gone."""
        async with self._sessions() as session:
            query = select(Call.conversation_id).where(self._is_abandoned())
            return (await session.scalars(query)).all()

    async def end_abandoned(self, conversation_id: str) -> bool:
        """False: they have answered, or said something, a moment ago."""
        async with self._sessions.begin() as session:
            row = await store.lock(session, conversation_id)
            query = select(Call).where(Call.conversation_id == row.id, self._is_abandoned())
            call = await session.scalar(query)
            if call is None:
                return False
            is_missed = call.state == CallState.RINGING
            outcome = CallOutcome.MISSED if is_missed else CallOutcome.LOST
            await self._end(session, row, call, outcome)
            return True

    def _is_abandoned(self) -> ColumnElement[bool]:
        now = self._clock.now()
        return or_(
            and_(Call.state == CallState.RINGING, Call.created_at <= now - calls.RING_FOR),
            and_(Call.state == CallState.ACTIVE, Call.heard_at <= now - calls.LOST_AFTER),
        )

    async def _end(
        self, session: AsyncSession, row: Conversation, call: Call, outcome: CallOutcome
    ) -> None:
        calls.end(session, row, call, outcome, self._clock.now())
        # While a message is being answered, that answer comes first. If it leads nowhere, the
        # timer finds the silence after it.
        if (
            outcome in calls.NEEDS_A_PERSON
            and row.closed_at is None
            and row.holder == Holder.BOT
            and await store.next_unread(session, row.id) is None
        ):
            await self._engine.after_silence(session, row, reminded=True)


class Voice(Caller):
    """Calls with somebody listening. Without a recogniser there are none."""

    def __init__(self, db: AsyncEngine, engine: Engine, recogniser: Recogniser | None) -> None:
        super().__init__(db, engine)
        self._recogniser = recogniser
        # An entry disappears with the last request that uses it.
        self._turns: WeakValueDictionary[str, asyncio.Lock] = WeakValueDictionary()

    @property
    def is_on(self) -> bool:
        return self._recogniser is not None

    async def may_ring(self) -> bool:
        return self.is_on and await super().may_ring()

    async def answer(self, conversation_id: str, device: uuid.UUID) -> Step:
        """The customer has pressed "Answer" on this page. Pressing it again changes nothing."""
        async with self._sessions.begin() as session:
            row = await store.lock(session, conversation_id, Channel.WEB_CHAT)
            call = await self._call_for(session, conversation_id, device)
            step = await self._first_step(session, row, call, device)
        # Only now, so that the end of the call is saved.
        if step is None:
            raise CallOver
        return step

    async def _first_step(
        self, session: AsyncSession, row: Conversation, call: Call, device: uuid.UUID
    ) -> Step | None:
        if (await store.read_state(session, row)).lifecycle not in calls.WAITING:
            # They said STOP in another conversation while it was ringing.
            await self._end(session, row, call, CallOutcome.STOPPED)
            return None
        if call.state == CallState.RINGING:
            calls.answer(session, row, call, device, self._clock.now())
            said = await self._engine.ask_in_call(session, row)
        else:
            said = await store.last_said(session, row.id)
        state = await store.read_state(session, row)
        language = state.language
        greeting = say_line(CallLine.GREETING, language)
        if WriteOp.ADDRESS in pending_ops(state) or _is_about_address(said):
            await self._end(session, row, call, CallOutcome.ADDRESS_IN_CHAT)
            line = say_line(CallLine.ADDRESS_IN_CHAT, language)
            return Step(language, (greeting, line), outcome=CallOutcome.ADDRESS_IN_CHAT)
        return Step(language, (greeting, *_spoken(said, language)))

    async def turn(
        self, conversation_id: str, device: uuid.UUID, pcm: bytes, client_message_id: str
    ) -> Step:
        """Listen to one turn. Raises BadAudio, NoCall, CallOver or OtherPage."""
        audio.check(pcm)
        lock = self._turns.setdefault(conversation_id, asyncio.Lock())
        async with lock:
            async with self._sessions.begin() as session:
                await store.lock(session, conversation_id, Channel.WEB_CHAT)
                known = await store.heard_before(session, conversation_id, client_message_id)
                if known and known.call_id:
                    call_id, text = known.call_id, known.text
                else:
                    call = await self._call_for(session, conversation_id, device)
                    if call.state != CallState.ACTIVE:
                        raise CallOver
                    call.heard_at = self._clock.now()
                    call.turns += 1
                    call_id, text = call.id, None
            if text is None:
                text = await self._listen(conversation_id, call_id, pcm)
            if isinstance(text, CallOutcome):
                return await self._nothing_heard(conversation_id, text)
            said = await self._engine.hear(
                conversation_id,
                text,
                call_id=call_id,
                client_message_id=client_message_id,
                seconds=ENGINE_SECONDS,
            )
            return await self._go_on(conversation_id, text, said)

    async def _call_for(
        self, session: AsyncSession, conversation_id: str, device: uuid.UUID
    ) -> Call:
        call = await calls.call_of(session, conversation_id)
        if call is None:
            raise NoCall
        if call.device is not None and call.device != device:
            raise OtherPage
        if call.state == CallState.ENDED:
            raise CallOver
        return call

    async def _listen(
        self, conversation_id: str, call_id: uuid.UUID, pcm: bytes
    ) -> str | CallOutcome:
        """The words, or why the call would have to end if this goes on."""
        if audio.is_silence(pcm):
            return CallOutcome.NOT_HEARD
        if self._recogniser is None or not await self._ledger.may_go_on(self._clock.now()):
            return CallOutcome.NO_BUDGET
        async with self._sessions() as session:
            row = await session.get_one(Conversation, conversation_id)
        heard = await self._recogniser.hear(pcm, Language(row.language))
        try:
            await self._ledger.record(row.tenant_id, call_id, heard, self._clock.now())
        except Exception:
            # A lost record must not cost the customer the answer.
            _log.error(VoiceEvent.NOT_RECORDED, extra={"conversation_id": conversation_id})
        if heard.outcome is SpeechOutcome.OK:
            return heard.text
        is_empty = heard.outcome is SpeechOutcome.EMPTY
        return CallOutcome.NOT_HEARD if is_empty else CallOutcome.SPEECH_FAILED

    async def _nothing_heard(self, conversation_id: str, why: CallOutcome) -> Step:
        """Ask again, but not for ever."""
        async with self._sessions.begin() as session:
            row = await store.lock(session, conversation_id)
            call = await calls.open_call(session, conversation_id)
            if call is None:
                raise CallOver
            call.misses += 1
            language = Language(row.language)
            if why is CallOutcome.NO_BUDGET or call.misses >= calls.MOST_MISSES:
                await self._end(session, row, call, why)
                return Step(language, (say_line(CallLine.PERSON, language),), outcome=why)
            failed = why is CallOutcome.SPEECH_FAILED
            line = CallLine.TROUBLE if failed else CallLine.SAY_AGAIN
            return Step(language, (say_line(line, language),))

    async def _go_on(self, conversation_id: str, text: str, said: Sequence[Said]) -> Step:
        """Say the answer. Then end the call, unless there is something left to ask."""
        async with self._sessions.begin() as session:
            row = await store.lock(session, conversation_id)
            state = await store.read_state(session, row)
            language = state.language
            call = await calls.call_of(session, conversation_id)
            if call is None:
                raise NoCall
            say = _spoken(said, language)
            outcome = CallOutcome(call.outcome) if call.outcome else None
            if outcome is None:
                call.misses = 0
                call.heard_at = now = self._clock.now()
                needs_address = _is_about_address(said) or WriteOp.ADDRESS in pending_ops(state)
                outcome = _how_it_ends(state.lifecycle, call, now, needs_address=needs_address)
                if outcome:
                    await self._end(session, row, call, outcome)
            if last := _LAST_LINES.get(outcome) if outcome else None:
                say = (*say, say_line(last, language))
            return Step(language, say, text, outcome)


# After the answer. A STOP and a handover have an approved last sentence of their own.
_LAST_LINES = {
    CallOutcome.COMPLETED: CallLine.GOODBYE,
    CallOutcome.ADDRESS_IN_CHAT: CallLine.ADDRESS_IN_CHAT,
    CallOutcome.TOO_LONG: CallLine.PERSON,
}


def _how_it_ends(
    lifecycle: Lifecycle, call: Call, now: datetime, *, needs_address: bool
) -> CallOutcome | None:
    """None: there is still something to ask."""
    match lifecycle:
        case Lifecycle.OPTED_OUT:
            return CallOutcome.STOPPED
        case Lifecycle.HANDED_OVER:
            return CallOutcome.HANDED_OVER
        case Lifecycle.DONE | Lifecycle.WRITING | Lifecycle.CLOSED:
            return CallOutcome.COMPLETED
    if needs_address:
        return CallOutcome.ADDRESS_IN_CHAT
    started = call.answered_at or now
    is_long = call.turns >= calls.MOST_TURNS or now - started >= calls.LONGEST_CALL
    return CallOutcome.TOO_LONG if is_long else None


def _is_about_address(said: Sequence[Said]) -> bool:
    return any(_is_address(ref) for one in said for ref in one.refs)


def _is_address(ref: TemplateRef) -> bool:
    return ref.key in ABOUT_ADDRESS


def _spoken(said: Sequence[Said], language: Language) -> tuple[Spoken, ...]:
    """The sentences of our messages, without those about an address."""
    spoken: list[Spoken] = []
    for one in said:
        try:
            sentences = [say_reply(ref, language) for ref in one.refs if not _is_address(ref)]
        except RenderError:
            sentences = []
        if any(_is_address(ref) for ref in one.refs):
            spoken += (sentence for sentence in sentences if not sentence.is_private)
        elif "\n".join(sentence.text for sentence in sentences) == one.text:
            spoken += sentences
        else:
            # A value is hidden here, or the conversation has changed its language since.
            spoken.append(say_private(one.text, language))
    return tuple(spoken)


@asynccontextmanager
async def open_voice(settings: Settings, db: AsyncEngine, engine: Engine) -> AsyncIterator[Voice]:
    # Without the proxy settings of the environment: they could send the sound elsewhere.
    async with httpx.AsyncClient(trust_env=False) as client:
        yield Voice(db, engine, make_recogniser(settings, client))
