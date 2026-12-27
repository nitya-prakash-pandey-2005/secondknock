"""What a customer sees of a conversation in the web chat.

Everything comes from our own database. The page asks every 4 seconds, and a courier call each
time would use up the 30 calls a minute that everybody shares. Our copy of the shipment is
brought up to date in the same transaction that tells the customer what the courier confirmed.
"""

from datetime import date, datetime
from enum import StrEnum

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from secondknock.channels import telegram_links
from secondknock.clock import IST
from secondknock.contracts import Lifecycle
from secondknock.conversation import calls
from secondknock.conversation.store import UnknownConversation
from secondknock.db.models import (
    Author,
    Call,
    CallOutcome,
    CallState,
    Channel,
    Conversation,
    Holder,
    Message,
    Shipment,
)


class ChatMessage(BaseModel):
    seq: int
    author: Author
    text: str
    at: datetime
    client_message_id: str | None
    # In a call, by the customer or by our voice.
    spoken: bool


class CallView(BaseModel):
    state: CallState
    outcome: CallOutcome | None


class CourierView(BaseModel):
    status: str
    next_attempt_date: date | None
    next_attempt_slot: str | None
    opted_out: bool


class TelegramState(StrEnum):
    OFF = "off"
    OFFERED = "offered"
    # Our messages go there too. This page still shows all of them.
    CONNECTED = "connected"


class WhatsAppState(StrEnum):
    """As in Telegram."""

    OFF = "off"
    OFFERED = "offered"
    CONNECTED = "connected"


class Chat(BaseModel):
    id: str
    awb: str
    ended: bool
    messages: list[ChatMessage]
    courier: CourierView
    call: CallView | None
    # The customer owes us an answer and has not been called yet.
    can_call: bool
    telegram: TelegramState
    whatsapp: WhatsAppState


async def read_chat(session: AsyncSession, conversation_id: str) -> Chat:
    """Raises UnknownConversation, also for a conversation on another channel."""
    query = (
        select(Conversation, Shipment)
        .join(Shipment, Shipment.id == Conversation.shipment_id)
        .where(Conversation.id == conversation_id, Conversation.channel == Channel.WEB_CHAT)
    )
    found = (await session.execute(query)).one_or_none()
    if found is None:
        raise UnknownConversation
    conversation, shipment = found
    messages = await session.scalars(
        select(Message)
        .where(
            Message.tenant_id == conversation.tenant_id,
            Message.conversation_id == conversation_id,
        )
        .order_by(Message.seq)
    )
    call = await calls.call_of(session, conversation_id)
    return Chat(
        id=conversation.id,
        awb=shipment.awb,
        # After STOP nobody may write to them again. After a booking, a goodbye or a handover
        # they can still write and get an answer, so none of those is the end.
        ended=conversation.closed_at is not None or conversation.lifecycle == Lifecycle.OPTED_OUT,
        messages=[
            ChatMessage(
                seq=message.seq,
                author=Author(message.author),
                text=message.text,
                at=message.created_at.astimezone(IST),
                client_message_id=message.client_message_id,
                spoken=message.call_id is not None,
            )
            for message in messages
        ],
        courier=CourierView(
            status=shipment.status,
            next_attempt_date=shipment.next_attempt_date,
            next_attempt_slot=shipment.next_attempt_slot,
            opted_out=shipment.opted_out,
        ),
        call=_view(call) if call else None,
        can_call=call is None
        and conversation.closed_at is None
        and conversation.holder == Holder.BOT
        and conversation.lifecycle in calls.WAITING,
        telegram=TelegramState.CONNECTED
        if await telegram_links.is_connected(session, conversation_id)
        else TelegramState.OFF,
        whatsapp=WhatsAppState.CONNECTED
        if await telegram_links.is_connected(session, conversation_id, whatsapp=True)
        else WhatsAppState.OFF,
    )


def _view(call: Call) -> CallView:
    return CallView(
        state=CallState(call.state),
        outcome=CallOutcome(call.outcome) if call.outcome else None,
    )
