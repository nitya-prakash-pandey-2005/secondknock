"""Delete what customers told us, once nobody needs it any more, or as soon as one of them asks.

What goes: every text of a conversation, the name, the address, the answers of a language model,
and the link to a Telegram chat. It is overwritten in place, so nothing can bring it back except
a backup, and those live for a week. (After a restore, also the database that was replaced.)

What stays, on purpose:
- What was agreed and what the courier confirmed, without the address. So an old booking still
  counts on the desk, and its receipt can still be shown.
- The keyed hash of the phone number, and of a Telegram chat in which somebody said STOP. It has
  to hold for the next parcel too.
- The timeline. It can never be changed, and so no personal text is ever written to it.

A case with a courier write that is not finished is left alone: the worker still needs its address.
"""

import uuid
from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import (
    ColumnElement,
    Text,
    and_,
    case,
    delete,
    exists,
    func,
    literal,
    or_,
    select,
    update,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from secondknock.contracts import Lifecycle
from secondknock.db.models import (
    DELETED_TEXT,
    Actor,
    ConfirmedDecision,
    Conversation,
    Holder,
    LlmCall,
    Message,
    OutboxWrite,
    Shipment,
    TelegramLink,
    TimelineEvent,
)

# So many conversations in one transaction. Nobody has to wait long for one of them.
BATCH = 200

_ADDRESS = literal(["line1", "landmark", "city", "pincode"], ARRAY(Text))
_NO_REPLIES = literal({"on_settled": [], "on_unresolved": []}, JSONB)

type Sessions = async_sessionmaker[AsyncSession]


class NotFinished(Exception):
    """A courier write of this parcel is still on its way."""


async def forget_old(sessions: Sessions, before: datetime, now: datetime) -> int:
    """Everything that nobody has touched since `before`. Returns the number of conversations."""
    total = 0
    while True:
        async with sessions.begin() as session:
            found = await _delete_texts(session, now, Conversation.updated_at < before)
        total += found
        if found < BATCH:
            break
    async with sessions.begin() as session:
        await _delete_addresses(session, Shipment.read_at < before)
    return total


async def forget_parcel(
    sessions: Sessions, tenant_id: uuid.UUID, awb: str, now: datetime
) -> int | None:
    """Everything about one parcel, now. None if we do not know it. Raises NotFinished."""
    async with sessions.begin() as session:
        parcel = await session.scalar(
            select(Shipment.id).where(Shipment.tenant_id == tenant_id, Shipment.awb == awb)
        )
        if parcel is None:
            return None
        await session.execute(
            select(Conversation.id)
            .where(Conversation.shipment_id == parcel)
            .order_by(Conversation.id)
            .with_for_update(key_share=True)
        )
        unfinished = exists().where(
            OutboxWrite.shipment_id == parcel, OutboxWrite.reported_at.is_(None)
        )
        if await session.scalar(select(unfinished)):
            raise NotFinished
        total = 0
        while found := await _delete_texts(session, now, Conversation.shipment_id == parcel):
            total += found
        await _delete_addresses(session, Shipment.id == parcel)
        return total


def _has_texts() -> ColumnElement[bool]:
    """True again after a late STOP: that message is stored even in a case that is over."""
    return or_(
        Conversation.forgotten_at.is_(None), Conversation.forgotten_at < Conversation.updated_at
    )


async def _delete_texts(session: AsyncSession, now: datetime, which: ColumnElement[bool]) -> int:
    is_writing = exists().where(
        OutboxWrite.conversation_id == Conversation.id, OutboxWrite.reported_at.is_(None)
    )
    query = (
        select(Conversation.id, Conversation.tenant_id, Conversation.shipment_id)
        .where(which, _has_texts(), ~is_writing)
        .order_by(Conversation.updated_at)
        .limit(BATCH)
        # Whoever works on one of them has just touched it, so it is not old.
        .with_for_update(key_share=True, skip_locked=True)
    )
    rows = (await session.execute(query)).all()
    if rows:
        await _overwrite(session, [row.id for row in rows], now)
        # Not with `store.note`: that would put an old case at the top of the desk's list.
        session.add_all(
            TimelineEvent(
                tenant_id=row.tenant_id,
                shipment_id=row.shipment_id,
                conversation_id=row.id,
                actor=Actor.SYSTEM.value,
                kind="texts_deleted",
                data={},
            )
            for row in rows
        )
    return len(rows)


async def _overwrite(session: AsyncSession, ids: Sequence[str], now: datetime) -> None:
    # The customer's browser chooses its own message ID, so that one could hold anything.
    await session.execute(
        update(Message)
        .where(Message.conversation_id.in_(ids))
        .values(text=DELETED_TEXT, client_message_id=None)
    )
    await session.execute(
        update(OutboxWrite)
        .where(OutboxWrite.conversation_id.in_(ids))
        .values(payload=OutboxWrite.payload.op("-")(_ADDRESS))
    )
    # The replies are in the words of the customer's address too. They have all been sent.
    await session.execute(
        update(ConfirmedDecision)
        .where(ConfirmedDecision.conversation_id.in_(ids))
        .values(replies=ConfirmedDecision.replies.op("||")(_NO_REPLIES))
    )
    await session.execute(
        update(LlmCall)
        .where(LlmCall.conversation_id.in_(ids))
        .values(masked_text=DELETED_TEXT, answer=None)
    )
    stopped = select(Conversation.id).where(Conversation.lifecycle == Lifecycle.OPTED_OUT)
    must_be_silent = and_(
        TelegramLink.chat_hash.is_not(None),
        or_(TelegramLink.chat_box.is_(None), TelegramLink.conversation_id.in_(stopped)),
    )
    links = TelegramLink.conversation_id.in_(ids)
    await session.execute(delete(TelegramLink).where(links, ~must_be_silent))
    await session.execute(
        update(TelegramLink).where(links).values(chat_box=None, code_hash=None, code_until=None)
    )
    is_over = Conversation.lifecycle.in_((Lifecycle.DONE, Lifecycle.OPTED_OUT))
    await session.execute(
        update(Conversation)
        .where(Conversation.id.in_(ids))
        .values(
            facts=Conversation.facts.op("-")(_ADDRESS),
            pending=None,
            # Nobody can work on it without the texts, so it leaves the list of open cases.
            lifecycle=case((is_over, Conversation.lifecycle), else_=Lifecycle.CLOSED.value),
            holder=Holder.BOT.value,
            held_by=None,
            handover_reason=None,
            closed_at=func.coalesce(Conversation.closed_at, now),
            # Our clock and the one of the database differ a little. Never before the last change:
            # then the case would count as not deleted yet, again and again.
            forgotten_at=func.greatest(now, Conversation.updated_at),
            version=Conversation.version + 1,
            updated_at=Conversation.updated_at,
        )
    )


async def _delete_addresses(session: AsyncSession, which: ColumnElement[bool]) -> None:
    """The courier may report the same parcel again, and then `read_at` is new."""
    needed = exists().where(Conversation.shipment_id == Shipment.id, _has_texts())
    parts = (
        Shipment.customer_name,
        Shipment.line1,
        Shipment.landmark,
        Shipment.city,
        Shipment.pincode,
    )
    await session.execute(
        update(Shipment)
        .where(which, func.num_nonnulls(*parts) > 0, ~needed)
        .values({part: None for part in parts})
    )
