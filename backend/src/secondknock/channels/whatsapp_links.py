"""Which WhatsApp chat belongs to which conversation: the rows of telegram_links, with other keys.

One table for both, so a conversation goes on in one messenger at a time, and a code, a STOP and
the deletion of texts work the same way in both. See telegram_links.py. What is different here is
what may be sent, and when.
"""

import uuid
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import ColumnElement, Text, exists, func, or_, select
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.ext.asyncio import AsyncSession

from secondknock.channels.telegram_links import SENDING_LASTS, ChatKeys, Next
from secondknock.channels.twilio import LONGEST_TEXT
from secondknock.contracts import Lifecycle
from secondknock.conversation import store
from secondknock.conversation.secrets import WHATSAPP_MARK
from secondknock.db.models import Author, Conversation, Message, TelegramLink, TimelineEvent

# In front of Twilio's ID of a message. So we know which messages were written in WhatsApp.
FROM_WHATSAPP = "whatsapp-"
# After 24 hours of silence only a template approved by Meta may be sent. A little less, because
# our clock and theirs differ.
WINDOW = timedelta(hours=23, minutes=55)
_BETWEEN = "\n\n"


async def with_news(session: AsyncSession, now: datetime) -> list[uuid.UUID]:
    """The links with something to send, longest silence first, and those that a STOP has ended."""
    news = exists().where(
        Message.conversation_id == TelegramLink.conversation_id,
        Message.seq > TelegramLink.sent_seq,
        _is_an_answer(),
    )
    query = (
        select(TelegramLink.id)
        .join(Conversation, Conversation.id == TelegramLink.conversation_id)
        .where(
            func.substr(TelegramLink.chat_box, 1, len(WHATSAPP_MARK)) == WHATSAPP_MARK,
            or_(
                news & (_last_sign() > now - WINDOW),
                Conversation.lifecycle == Lifecycle.OPTED_OUT,
            ),
        )
        .order_by(TelegramLink.sent_seq)
    )
    return list(await session.scalars(query))


async def next_to_send(
    session: AsyncSession, link_id: uuid.UUID, keys: ChatKeys, now: datetime
) -> Next | None:
    """Everything that waits, as one message, because the test number may send only one every three
    seconds. Reserved as in telegram_links: `sent` or `not_sent` must follow."""
    query = select(TelegramLink).where(
        TelegramLink.id == link_id,
        or_(TelegramLink.busy_until.is_(None), TelegramLink.busy_until < now),
    )
    link = await session.scalar(query.with_for_update(skip_locked=True))
    number = keys.unlock_chat(link.chat_box) if link and link.chat_box else None
    if link is None or number is None:
        return None
    row = await session.get_one(Conversation, link.conversation_id)
    stopped_at = await store.blocked_since(session, row)
    unsent = (
        select(Message)
        .join(TelegramLink, TelegramLink.conversation_id == Message.conversation_id)
        .where(
            TelegramLink.id == link.id,
            Message.seq > link.sent_seq,
            _is_an_answer(),
            _last_sign() > now - WINDOW,
        )
        .order_by(Message.seq)
    )
    if stopped_at:
        # Only the goodbye.
        unsent = unsent.where(Message.created_at >= stopped_at)
    if messages := list(await session.scalars(unsent)):
        last, text = _joined(messages)
        link.busy_until = now + SENDING_LASTS
        return Next(link.id, number, last, text, link.busy_until)
    if stopped_at and not await store.has_open_decision(session, row.id):
        link.chat_box = None
    return None


def _joined(messages: list[Message]) -> tuple[int, str]:
    """As many as fit, and the number of the last one."""
    last, text = messages[0].seq, messages[0].text
    for message in messages[1:]:
        longer = text + _BETWEEN + message.text
        if len(longer) > LONGEST_TEXT:
            break
        last, text = message.seq, longer
    # Only a person at the desk can write so much. The web page has all of it.
    return last, text if len(text) <= LONGEST_TEXT else text[
        : LONGEST_TEXT - 1
    ] + "\N{HORIZONTAL ELLIPSIS}"


def _is_an_answer() -> ColumnElement[bool]:
    """Not a reminder: that one is ours to begin with, and stays on the web page."""
    # The words of a person have no key.
    key = func.coalesce(Message.template_key, "")
    keys: Any = func.string_to_array(key, "+", type_=ARRAY(Text))
    reminds: ColumnElement[bool] = keys.overlap(["reminder", "reminder_slot"])
    return (
        (Message.author != Author.CUSTOMER)
        # What the voice said was heard in the call.
        & Message.call_id.is_(None)
        & ~reminds
    )


def _last_sign() -> ColumnElement[datetime]:
    """When the customer last wrote to us in WhatsApp. What they write on the website does not
    count for Meta."""
    wrote = (
        select(func.max(Message.created_at))
        .where(
            Message.tenant_id == TelegramLink.tenant_id,
            Message.conversation_id == TelegramLink.conversation_id,
            Message.author == Author.CUSTOMER,
            Message.client_message_id.startswith(FROM_WHATSAPP),
        )
        .correlate(TelegramLink)
        .scalar_subquery()
    )
    came = (
        select(func.max(TimelineEvent.at))
        .where(
            TimelineEvent.tenant_id == TelegramLink.tenant_id,
            TimelineEvent.conversation_id == TelegramLink.conversation_id,
            TimelineEvent.kind == "whatsapp_connected",
        )
        .correlate(TelegramLink)
        .scalar_subquery()
    )
    # Postgres leaves out the one that is missing.
    return func.greatest(wrote, came)
