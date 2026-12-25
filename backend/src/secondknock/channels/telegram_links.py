"""Which Telegram chat belongs to which conversation, as rows.

    a press of the button    a new code, good for a few minutes and for one use
    "/start <code>"          the chat that sends it is connected
    STOP                     the chat's number is thrown away, and its hash stays

The code is not the ID of the conversation: that one opens the web chat, and Telegram and the
history of a browser have no business with it. Every function runs inside a transaction of the
caller.
"""

import hashlib
import secrets
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import delete, exists, func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from secondknock.contracts import Lifecycle
from secondknock.conversation import store
from secondknock.conversation.secrets import Secrets
from secondknock.db.models import Actor, Author, Conversation, Message, TelegramLink

CODE_LIVES = timedelta(minutes=15)
# A quiet chat is forgotten after this. A STOP is not: we must stay silent there.
CHAT_KEPT = timedelta(days=30)


@dataclass(frozen=True, slots=True)
class Next:
    link: TelegramLink
    chat_id: int
    message: Message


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
    session: AsyncSession, code: str, chat_id: int, keys: Secrets, now: datetime
) -> TelegramLink | None:
    """None if the code is wrong, old or used."""
    query = select(TelegramLink).where(
        TelegramLink.code_hash == _hash(code), TelegramLink.code_until > now
    )
    link = await session.scalar(query.with_for_update())
    if link is None:
        return None
    chat = keys.chat_hash(chat_id)
    await session.execute(
        delete(TelegramLink).where(TelegramLink.chat_hash == chat, TelegramLink.id != link.id)
    )
    link.code_hash = link.code_until = None
    link.chat_hash, link.chat_box = chat, keys.lock_chat(chat_id)
    link.sent_seq = await _last_words(session, link.conversation_id)
    row = await session.get_one(Conversation, link.conversation_id)
    store.note(session, row, Actor.CUSTOMER, "telegram_connected")
    return link


async def _last_words(session: AsyncSession, conversation_id: str) -> int:
    """The customer's last message. What we have said since is the question that is still open."""
    query = select(func.coalesce(func.max(Message.seq), 0)).where(
        Message.conversation_id == conversation_id, Message.author == Author.CUSTOMER
    )
    return (await session.execute(query)).scalar_one()


async def of_chat(session: AsyncSession, chat_id: int, keys: Secrets) -> TelegramLink | None:
    query = select(TelegramLink).where(TelegramLink.chat_hash == keys.chat_hash(chat_id))
    return await session.scalar(query)


async def is_connected(session: AsyncSession, conversation_id: str) -> bool:
    found = exists().where(
        TelegramLink.conversation_id == conversation_id, TelegramLink.chat_box.is_not(None)
    )
    return bool(await session.scalar(select(found)))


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


async def next_to_send(session: AsyncSession, link_id: uuid.UUID, keys: Secrets) -> Next | None:
    """Locks the link, so that no other task sends the same message. None if there is nothing to
    send, or if another task is at it."""
    query = select(TelegramLink).where(TelegramLink.id == link_id)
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
        return Next(link, chat_id, message)
    if stopped_at and not await store.has_open_decision(session, row.id):
        link.chat_box = None
    return None


async def forget_old(session: AsyncSession, now: datetime) -> None:
    """Codes that nobody used, and chats that have been quiet for long."""
    quiet = select(Conversation.id).where(
        Conversation.updated_at < now - CHAT_KEPT, Conversation.lifecycle != Lifecycle.OPTED_OUT
    )
    await session.execute(
        delete(TelegramLink).where(
            or_(
                TelegramLink.conversation_id.in_(quiet),
                TelegramLink.chat_hash.is_(None) & (TelegramLink.code_until < now),
            )
        )
    )
