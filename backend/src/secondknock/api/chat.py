"""The customer's web chat, open to everyone.

Whoever knows the random ID of a conversation can read it and write in it. Nothing here looks at
the session cookie of the desk, so a request from another site could gain nothing by it.
The voice call has its own routes in calls.py.
"""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from enum import StrEnum
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, FastAPI, Request
from pydantic import BaseModel, ConfigDict, Field

from secondknock.api.errors import ApiError
from secondknock.channels.visitor import NoDemo, Visitors
from secondknock.channels.webchat import Chat, TelegramState, WhatsAppState, read_chat
from secondknock.contracts import Language, Reason
from secondknock.conversation.engine import ConversationEnded, Engine
from secondknock.conversation.store import UnknownConversation
from secondknock.db.models import Channel
from secondknock.safety.throttle import Throttle, visitor_key
from secondknock.tms.errors import TmsError

# The proxy gives up after 90 seconds.
START_SECONDS = 40.0
MESSAGE_SECONDS = 70.0

_log = logging.getLogger(__name__)


class ChatEvent(StrEnum):
    STARTED = "chat_started"
    THROTTLED = "chat_throttled"


class NewChat(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: Reason
    language: Language
    # The browser keeps it until it has an answer, so that trying again is harmless.
    client_request_id: UUID


class NewMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # The engine answers a message over 500 characters with a request for a shorter one.
    text: str = Field(max_length=10_000)
    client_message_id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,64}$")


class _Limits:
    """For each visitor's address, which a whole office can share."""

    def __init__(self) -> None:
        self.starts = Throttle(30, 60 * 60)
        self.messages = Throttle(30, 60)
        # An open page reads 15 times a minute.
        self.reads = Throttle(300, 60)


@asynccontextmanager
async def _open_chat(app: FastAPI) -> AsyncIterator[None]:
    app.state.chat_limits = _Limits()
    app.state.visitors = Visitors(app.state.engine)
    yield


def from_our_page(request: Request) -> None:
    """Browsers set this header themselves and a page cannot change it."""
    if request.headers.get("Sec-Fetch-Site") == "cross-site":
        raise ApiError(403, "cross_site", "Please use our own page.")


def json_only(request: Request) -> None:
    """A form on another site can send text, but not JSON."""
    kind = request.headers.get("Content-Type", "").partition(";")[0]
    if kind.strip().lower() != "application/json":
        raise ApiError(415, "json_only", "Please send JSON.")


router = APIRouter(prefix="/api/chat", lifespan=_open_chat, dependencies=[Depends(from_our_page)])


def _engine(request: Request) -> Engine:
    engine: Engine = request.app.state.conversations
    return engine


def _limits(request: Request) -> _Limits:
    limits: _Limits = request.app.state.chat_limits
    return limits


def _visitors(request: Request) -> Visitors:
    visitors: Visitors = request.app.state.visitors
    return visitors


Conversations = Annotated[Engine, Depends(_engine)]
Limits = Annotated[_Limits, Depends(_limits)]


@router.post("", status_code=201, dependencies=[Depends(json_only)])
async def start(
    body: NewChat,
    request: Request,
    engine: Conversations,
    limits: Limits,
    visitors: Annotated[Visitors, Depends(_visitors)],
) -> Chat:
    take(limits.reads, request, engine)
    request_id = body.client_request_id
    try:
        async with visitors.lock(request_id):
            tenant_id = await visitors.tenant()
            conversation_id = await visitors.find(tenant_id, request_id)
            if conversation_id is None:
                # A repeated request is not a new try, so only now.
                take(limits.starts, request, engine)
                conversation_id = await visitors.open(
                    engine, tenant_id, request_id, body.reason, body.language, START_SECONDS
                )
                extra = {"reason": body.reason, "language": body.language}
                _log.info(ChatEvent.STARTED, extra=extra)
    except NoDemo:
        raise ApiError(503, "chat_unavailable", "The demo chat is not available now.") from None
    except TmsError:
        raise ApiError(
            503,
            "courier_unavailable",
            "The courier does not answer. Please try again.",
            headers={"Retry-After": "10"},
        ) from None
    return await show(request, conversation_id)


@router.get("/{conversation_id}")
async def read(
    conversation_id: str, request: Request, engine: Conversations, limits: Limits
) -> Chat:
    take(limits.reads, request, engine)
    return await show(request, conversation_id)


@router.post("/{conversation_id}/messages", dependencies=[Depends(json_only)])
async def receive(
    conversation_id: str,
    body: NewMessage,
    request: Request,
    engine: Conversations,
    limits: Limits,
) -> Chat:
    """Answers after the courier has confirmed what the message asked for."""
    take(limits.messages, request, engine)
    try:
        await engine.receive(
            conversation_id,
            body.text,
            channel=Channel.WEB_CHAT,
            client_message_id=body.client_message_id,
            seconds=MESSAGE_SECONDS,
        )
    except UnknownConversation:
        raise unknown() from None
    except ConversationEnded:
        raise ApiError(
            409, "conversation_ended", "A newer conversation has replaced this one."
        ) from None
    return await show(request, conversation_id)


async def show(request: Request, conversation_id: str) -> Chat:
    # Postgres cannot even compare text with a NUL in it.
    if "\0" in conversation_id:
        raise unknown()
    try:
        async with request.app.state.sessions() as session:
            chat = await read_chat(session, conversation_id)
    except UnknownConversation:
        raise unknown() from None
    # The page asks every 4 seconds, so the money is only counted for a chat that could use it.
    chat.can_call = chat.can_call and await request.app.state.voice.may_ring()
    if request.app.state.bot and not chat.ended and chat.telegram is TelegramState.OFF:
        chat.telegram = TelegramState.OFFERED
    is_free = chat.whatsapp is WhatsAppState.OFF and chat.telegram is not TelegramState.CONNECTED
    if request.app.state.twilio and not chat.ended and is_free:
        chat.whatsapp = WhatsAppState.OFFERED
    return chat


def unknown() -> ApiError:
    return ApiError(404, "unknown_conversation", "There is no such conversation.")


def take(limit: Throttle, request: Request, engine: Engine) -> None:
    visitor = visitor_key(request.client.host if request.client else None)
    wait = limit.take(visitor, engine.couriers.times.clock.now())
    if wait:
        _log.info(ChatEvent.THROTTLED)
        headers = {"Retry-After": str(wait)}
        raise ApiError(429, "slow_down", "Too many tries. Please wait.", headers=headers)
