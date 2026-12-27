"""WhatsApp: the way in from the web chat, and the address that Twilio calls with each message.

Both exist only if the server has the settings for it. See channels/whatsapp.py.
"""

import logging
import re
from html import escape
from urllib.parse import parse_qsl, quote

from fastapi import APIRouter, Depends, FastAPI, Request, Response
from pydantic import BaseModel
from starlette.requests import ClientDisconnect

from secondknock.api.calls import looks_like_an_id
from secondknock.api.chat import Conversations, Limits, from_our_page, json_only, show, take
from secondknock.api.errors import ApiError
from secondknock.channels import telegram_links as links
from secondknock.channels.twilio import WEBHOOK_PATH, Twilio
from secondknock.channels.whatsapp import Inbox, WhatsAppEvent, first_words
from secondknock.db.models import Conversation

# Far more than one message needs.
LONGEST_BODY = 64 * 1024
_FROM = re.compile(r"whatsapp:\+(\d{8,15})")
_MESSAGE_ID = re.compile(r"[A-Za-z0-9]{8,64}")

_log = logging.getLogger(__name__)

door = APIRouter(
    prefix="/api/chat/{conversation_id}/whatsapp",
    dependencies=[Depends(from_our_page), Depends(json_only), Depends(looks_like_an_id)],
)
webhook = APIRouter()


class WhatsAppDoor(BaseModel):
    """Two messages, in this order, and the conversation goes on in WhatsApp."""

    # For Twilio: the test number answers only those who have joined.
    join: str
    join_url: str
    # For us. It works once.
    url: str


def add_whatsapp(app: FastAPI, twilio: Twilio) -> None:
    app.state.whatsapp_inbox = Inbox(twilio)
    app.include_router(door)
    app.include_router(webhook)


@door.post("")
async def open_whatsapp(
    conversation_id: str, request: Request, engine: Conversations, limits: Limits
) -> WhatsAppDoor:
    take(limits.messages, request, engine)
    twilio: Twilio = request.app.state.twilio
    # Raises if there is no such conversation, or if it is not one of the web chat.
    if (await show(request, conversation_id)).ended:
        raise ApiError(409, "conversation_ended", "This conversation has ended.")
    async with request.app.state.sessions.begin() as session:
        row = await session.get_one(Conversation, conversation_id)
        code = await links.new_code(session, row, engine.couriers.times.clock.now())
    chat = f"https://wa.me/{twilio.number}?text="
    return WhatsAppDoor(
        join=twilio.join, join_url=chat + quote(twilio.join), url=chat + quote(first_words(code))
    )


@webhook.post(WEBHOOK_PATH)
async def message_from_twilio(request: Request, engine: Conversations) -> Response:
    twilio: Twilio = request.app.state.twilio
    inbox: Inbox = request.app.state.whatsapp_inbox
    signature = request.headers.get("X-Twilio-Signature", "")
    # Nothing of it is looked at before the signature is right.
    fields = await _fields(request) if signature else None
    if fields is None or not twilio.has_signed(fields, signature):
        _log.warning(WhatsAppEvent.NOT_SIGNED)
        return Response(status_code=403)
    said = dict(fields)
    sender = _FROM.fullmatch(said.get("From", ""))
    message_id = said.get("MessageSid", "")
    answer = None
    if sender and _MESSAGE_ID.fullmatch(message_id):
        sessions = request.app.state.sessions
        answer = await inbox.take(
            sessions, engine, int(sender[1]), message_id, said.get("Body", "")
        )
    # XML for Twilio, never a page. The one part that is not fixed is our own text, escaped.
    # nosemgrep
    words = f"<Message>{escape(answer, quote=False)}</Message>" if answer else ""
    # nosemgrep
    return Response(f"<Response>{words}</Response>", media_type="text/xml")


async def _fields(request: Request) -> list[tuple[str, str]] | None:
    """None if it is too long, or no form."""
    body = b""
    try:
        async for chunk in request.stream():
            body += chunk
            if len(body) > LONGEST_BODY:
                return None
        return parse_qsl(body.decode(), keep_blank_values=True, errors="strict", max_num_fields=200)
    except (ClientDisconnect, ValueError):
        return None
