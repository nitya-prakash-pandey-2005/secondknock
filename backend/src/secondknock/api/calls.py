"""The voice call in the customer's own page. There is no phone line behind it.

Whoever knows the random ID of a conversation can take its call, just as they can write in it.
The sound of a turn is read into memory, recognised and forgotten. It is not stored or logged.
"""

import logging
import re
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager, contextmanager
from enum import StrEnum
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, FastAPI, Query, Request
from pydantic import BaseModel, ConfigDict

from secondknock.api.chat import Conversations, from_our_page, json_only, show, take, unknown
from secondknock.api.errors import ApiError
from secondknock.channels.webchat import Chat
from secondknock.contracts import Language
from secondknock.conversation.engine import ConversationEnded
from secondknock.conversation.store import UnknownConversation
from secondknock.db.models import CONVERSATION_ID_PATTERN, CallOutcome
from secondknock.replies.speech import CallLine, Spoken, say_line
from secondknock.safety.throttle import Throttle
from secondknock.voice.audio import LONGEST_BYTES, BadAudio
from secondknock.voice.calls import CallOver, NoCall, OtherPage, Step, Voice

AUDIO_TYPE = "audio/pcm"

_log = logging.getLogger(__name__)


class CallEvent(StrEnum):
    RINGING = "call_ringing"
    ANSWERED = "call_answered"


class HangUp(StrEnum):
    """What the page may give as the reason. The rest only the server can know."""

    DECLINED = "declined"
    MISSED = "missed"
    HUNG_UP = "hung_up"
    NO_MICROPHONE = "no_microphone"
    SILENT = "silent"
    NOT_HEARD = "not_heard"
    LOST = "lost"
    TYPED = "typed"


class AnswerCall(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # Chosen by the page, so that a second window cannot speak in the same call.
    device: UUID


class EndCall(BaseModel):
    model_config = ConfigDict(extra="forbid")

    device: UUID
    reason: HangUp


class SpokenView(BaseModel):
    text: str
    # What the voice says, and in which language. For Hinglish this is the Hindi sentence.
    aloud: str
    voice: Language
    # The pieces of it with an audio file each, in this order. Empty: there is none.
    parts: list[str]
    # Only a voice inside the device may read it.
    is_private: bool


class Prompts(BaseModel):
    """What the page says by itself, without asking us."""

    say_again: SpokenView
    still_there: SpokenView
    moment: SpokenView
    trouble: SpokenView


class CallStep(BaseModel):
    chat: Chat
    language: Language
    heard: str | None
    say: list[SpokenView]
    is_over: bool
    prompts: Prompts


class _Limits:
    """For each visitor's address, which a whole office can share."""

    def __init__(self) -> None:
        self.calls = Throttle(10, 60 * 60)
        self.answers = Throttle(30, 60)
        # A turn takes some seconds of speaking, so nobody needs more.
        self.turns = Throttle(20, 60)
        # A turn of three seconds costs 2.5 paise, so one address uses up about two rupees of
        # the ten that everybody shares in a day.
        self.turns_a_day = Throttle(80, 24 * 60 * 60)


@asynccontextmanager
async def _open_calls(app: FastAPI) -> AsyncIterator[None]:
    app.state.call_limits = _Limits()
    yield


def _looks_like_an_id(conversation_id: str) -> None:
    """Postgres cannot even compare text with a NUL in it."""
    if re.fullmatch(CONVERSATION_ID_PATTERN, conversation_id) is None:
        raise unknown()


router = APIRouter(
    prefix="/api/chat/{conversation_id}/call",
    lifespan=_open_calls,
    dependencies=[Depends(from_our_page), Depends(_looks_like_an_id)],
)


def _voice(request: Request) -> Voice:
    voice: Voice = request.app.state.voice
    return voice


def _limits(request: Request) -> _Limits:
    limits: _Limits = request.app.state.call_limits
    return limits


Calls = Annotated[Voice, Depends(_voice)]
Limits = Annotated[_Limits, Depends(_limits)]


@router.post("", dependencies=[Depends(json_only)])
async def ring(
    conversation_id: str, request: Request, engine: Conversations, voice: Calls, limits: Limits
) -> Chat:
    """For "Do not reply, and let it call me". A second press finds the same call."""
    take(limits.calls, request, engine)
    chat = await show(request, conversation_id)
    if chat.call is None:
        if chat.can_call and await voice.ring_now(conversation_id):
            _log.info(CallEvent.RINGING)
        # Somebody else may have started it at the same moment.
        chat = await show(request, conversation_id)
        if chat.call is None:
            raise ApiError(409, "cannot_call", "There is nothing to call about now.")
    return chat


@router.post("/answer", dependencies=[Depends(json_only)])
async def answer(
    conversation_id: str,
    body: AnswerCall,
    request: Request,
    engine: Conversations,
    voice: Calls,
    limits: Limits,
) -> CallStep:
    take(limits.answers, request, engine)
    with _problems():
        step = await voice.answer(conversation_id, body.device)
    _log.info(CallEvent.ANSWERED, extra={"language": step.language})
    return await _show_step(request, conversation_id, step)


@router.post("/turns")
async def turn(
    conversation_id: str,
    device: Annotated[UUID, Query()],
    client_message_id: Annotated[str, Query(pattern=r"^[A-Za-z0-9_-]{1,64}$")],
    request: Request,
    engine: Conversations,
    voice: Calls,
    limits: Limits,
) -> CallStep:
    """One turn of the customer as bare 16-bit samples, 16,000 a second. Answers with what the
    voice says next, after the courier has confirmed what the customer asked for."""
    take(limits.turns, request, engine)
    take(limits.turns_a_day, request, engine)
    pcm = await _read_audio(request)
    with _problems():
        step = await voice.turn(conversation_id, device, pcm, client_message_id)
    return await _show_step(request, conversation_id, step)


@router.post("/end", dependencies=[Depends(json_only)])
async def end(
    conversation_id: str,
    body: EndCall,
    request: Request,
    engine: Conversations,
    voice: Calls,
    limits: Limits,
) -> Chat:
    """Ending a call that is over changes nothing."""
    take(limits.answers, request, engine)
    with _problems():
        await voice.end(conversation_id, CallOutcome(body.reason), body.device)
    return await show(request, conversation_id)


async def _read_audio(request: Request) -> bytes:
    """Stops reading as soon as it is too much."""
    kind = request.headers.get("Content-Type", "").partition(";")[0]
    if kind.strip().lower() != AUDIO_TYPE:
        raise ApiError(415, "audio_only", "Please send the sound of one turn.")
    pcm = bytearray()
    async for chunk in request.stream():
        pcm += chunk
        if len(pcm) > LONGEST_BYTES:
            raise ApiError(413, "too_much_audio", "This is longer than one turn may be.")
    return bytes(pcm)


@contextmanager
def _problems() -> Iterator[None]:
    try:
        yield
    except UnknownConversation:
        raise unknown() from None
    except (NoCall, CallOver, ConversationEnded):
        raise ApiError(409, "call_over", "This call is over.") from None
    except OtherPage:
        raise ApiError(409, "other_window", "The call is in another window.") from None
    except BadAudio:
        raise ApiError(422, "bad_audio", "This is not the sound of one turn.") from None


async def _show_step(request: Request, conversation_id: str, step: Step) -> CallStep:
    def line(name: CallLine) -> SpokenView:
        return _view(say_line(name, step.language))

    return CallStep(
        chat=await show(request, conversation_id),
        language=step.language,
        heard=step.heard,
        say=[_view(spoken) for spoken in step.say],
        is_over=step.outcome is not None,
        prompts=Prompts(
            say_again=line(CallLine.SAY_AGAIN),
            still_there=line(CallLine.STILL_THERE),
            moment=line(CallLine.MOMENT),
            trouble=line(CallLine.TROUBLE),
        ),
    )


def _view(spoken: Spoken) -> SpokenView:
    return SpokenView(
        text=spoken.text,
        aloud=spoken.aloud,
        voice=spoken.voice,
        parts=list(spoken.parts),
        is_private=spoken.is_private,
    )
