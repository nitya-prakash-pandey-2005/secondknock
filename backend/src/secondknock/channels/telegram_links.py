"""Which Telegram chat belongs to which conversation, as rows.

    a press of the button    a new code, good for a few minutes and for one use
    "/start <code>"          the chat that sends it is connected
    STOP                     the chat's number is thrown away, and its hash stays
    the texts are deleted    the link goes with them, unless there was a STOP

A link outlives its conversation, because a STOP still counts when the case is over.

The code is not the ID of the conversation: that one opens the web chat, and Telegram and the
history of a browser have no business with it. Every function runs inside a transaction of the
caller. Whoever needs both locks the conversation first and the link after it.
"""

import hashlib
import secrets
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Protocol

from sqlalchemy import Update, delete, exists, func, or_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from secondknock.contracts import Lifecycle
from secondknock.conversation import store
from secondknock.conversation.secrets import WHATSAPP_MARK, Secrets
from secondknock.db.models import Actor, Author, Conversation, Message, TelegramLink

CODE_LIVES = timedelta(minutes=15)
# Longer than Telegram may take for one message. If we die while we send, it goes out after this.
SENDING_LASTS = timedelta(seconds=60)


class ChatKeys(Protocol):
    """How the number of a chat is stored. Each messenger has keys of its own, so the same number
    in two of them is never mistaken for one chat."""

    def lock_chat(self, chat_id: int) -> bytes: ...

    def unlock_chat(self, box: bytes) -> int | None: ...

    def chat_hash(self, chat_id: int) -> str: ...


@dataclass(frozen=True, slots=True)
class Next:
    """A message that only the holder of this may send, until `busy_until`."""

    link_id: uuid.UUID
    chat_id: int
    seq: int
    text: str
    busy_until: datetime


def _hash(code: str) -> str:
    return hashlib.sha256(code.encode()).hexdigest()


async def new_code(session: AsyncSession, row: Conversation, now: datetime) -> str:
    """The code before it stops working. A chat that is connected stays connected."""
    code = secrets.token_urlsafe(24)
    values = {"code_hash": _hash(code), "code_until": now + CODE_LIVES}
    statement = insert(TelegramLink).values(
        id=uuid.uuid4(), tenant_id=row.tenant_id, conversation_id=row.id, **values
    )
    await session.execute(
        statement.on_conflict_do_update(index_elements=["conversation_id"], set_=values)
    )
    return code


async def connect(
    session: AsyncSession, code: str, chat_id: int, keys: ChatKeys, now: datetime
) -> TelegramLink | None:
    """None if the code is wrong or old, or if another chat has used it."""
    has_code = TelegramLink.code_hash == _hash(code)
    conversation_id = await session.scalar(select(TelegramLink.conversation_id).where(has_code))
    if conversation_id is None:
        return None
    row = await store.lock(session, conversation_id)
    link = await session.scalar(select(TelegramLink).where(has_code).with_for_update())
    if link is None or link.code_until is None:
        return None
    chat = keys.chat_hash(chat_id)
    if link.code_until <= now:
        # Telegram sends a message again if it has not heard that we have it.
        return link if link.chat_hash == chat else None
    await session.execute(
        delete(TelegramLink).where(TelegramLink.chat_hash == chat, TelegramLink.id != link.id)
    )
    link.code_until = now
    link.chat_hash, link.busy_until = chat, None
    link.sent_seq = await _last_words(session, conversation_id)
    if await store.is_blocked(session, row):
        # They said STOP before they pressed Start. So we know this chat, and never write to it.
        link.chat_box = None
        return link
    link.chat_box = keys.lock_chat(chat_id)
    if link.chat_box.startswith(WHATSAPP_MARK):
        store.note(session, row, Actor.CUSTOMER, "whatsapp_connected")
    else:
        store.note(session, row, Actor.CUSTOMER, "telegram_connected")
    return link


async def _last_words(session: AsyncSession, conversation_id: str) -> int:
    """The customer's last message. What we have said since is the question that is still open."""
    query = select(func.coalesce(func.max(Message.seq), 0)).where(
        Message.conversation_id == conversation_id, Message.author == Author.CUSTOMER
    )
    return (await session.execute(query)).scalar_one()


async def of_chat(session: AsyncSession, chat_id: int, keys: ChatKeys) -> TelegramLink | None:
    query = select(TelegramLink).where(TelegramLink.chat_hash == keys.chat_hash(chat_id))
    return await session.scalar(query)


async def is_connected(
    session: AsyncSession, conversation_id: str, *, whatsapp: bool = False
) -> bool:
    query = select(TelegramLink.chat_box).where(TelegramLink.conversation_id == conversation_id)
    box = await session.scalar(query)
    return box is not None and box.startswith(WHATSAPP_MARK) == whatsapp


async def with_news(session: AsyncSession) -> list[uuid.UUID]:
    """The links with a message that Telegram has not got, and those that a STOP has ended."""
    news = exists().where(
        Message.conversation_id == TelegramLink.conversation_id,
        Message.seq > TelegramLink.sent_seq,
        Message.author != Author.CUSTOMER,
        Message.call_id.is_(None),
    )
    query = (
        select(TelegramLink.id)
        .join(Conversation, Conversation.id == TelegramLink.conversation_id)
        .where(
            TelegramLink.chat_box.is_not(None),
            or_(news, Conversation.lifecycle == Lifecycle.OPTED_OUT),
        )
    )
    return list(await session.scalars(query))


async def must_be_silent(session: AsyncSession, link: TelegramLink) -> bool:
    row = await session.get_one(Conversation, link.conversation_id)
    return await store.is_blocked(session, row)


async def next_to_send(
    session: AsyncSession, link_id: uuid.UUID, keys: Secrets, now: datetime
) -> Next | None:
    """Reserves the message, so that nobody else sends it meanwhile. `sent` or `not_sent` must
    follow. None if there is nothing to send, or if somebody is sending already."""
    query = select(TelegramLink).where(
        TelegramLink.id == link_id,
        or_(TelegramLink.busy_until.is_(None), TelegramLink.busy_until < now),
    )
    link = await session.scalar(query.with_for_update(skip_locked=True))
    chat_id = keys.unlock_chat(link.chat_box) if link and link.chat_box else None
    if link is None or chat_id is None:
        return None
    row = await session.get_one(Conversation, link.conversation_id)
    unsent = (
        select(Message)
        .where(
            Message.tenant_id == row.tenant_id,
            Message.conversation_id == row.id,
            Message.seq > link.sent_seq,
            Message.author != Author.CUSTOMER,
            # What the voice said was heard in the call.
            Message.call_id.is_(None),
        )
        .order_by(Message.seq)
        .limit(1)
    )
    stopped_at = await store.blocked_since(session, row)
    if stopped_at:
        # A reminder that was waiting here must not go out any more. The goodbye still does.
        unsent = unsent.where(Message.created_at >= stopped_at)
    message = await session.scalar(unsent)
    if message:
        link.busy_until = now + SENDING_LASTS
        return Next(link.id, chat_id, message.seq, message.text, link.busy_until)
    if stopped_at and not await store.has_open_decision(session, row.id):
        link.chat_box = None
    return None


async def sent(session: AsyncSession, step: Next) -> None:
    await session.execute(_reserved(step).values(sent_seq=step.seq, busy_until=None))


async def not_sent(session: AsyncSession, step: Next) -> None:
    await session.execute(_reserved(step).values(busy_until=None))


async def gone(session: AsyncSession, step: Next) -> None:
    """They have blocked the bot, or deleted their account."""
    query = select(TelegramLink).where(TelegramLink.id == step.link_id)
    link = await session.scalar(query.with_for_update())
    if link is None or link.busy_until != step.busy_until:
        return
    if await must_be_silent(session, link):
        link.chat_box = link.busy_until = None
    else:
        await session.delete(link)


def _reserved(step: Next) -> Update:
    """Nothing, if another chat has been connected meanwhile, or if we took too long."""
    return update(TelegramLink).where(
        TelegramLink.id == step.link_id, TelegramLink.busy_until == step.busy_until
    )


async def forget_unused_codes(session: AsyncSession, now: datetime) -> None:
    await session.execute(
        delete(TelegramLink).where(TelegramLink.chat_hash.is_(None), TelegramLink.code_until < now)
    )
