"""What the desk reads. Every query has the tenant of the session, and nothing is changed here."""

import base64
import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from itertools import accumulate
from typing import Any

from sqlalchemy import (
    ColumnElement,
    DateTime,
    Uuid,
    and_,
    func,
    literal,
    literal_column,
    not_,
    or_,
    select,
    tuple_,
)
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.ext.asyncio import AsyncSession

from secondknock.contracts import Language, Lifecycle, Reason
from secondknock.db.models import (
    Brand,
    ConfirmedDecision,
    Conversation,
    Message,
    OutboxWrite,
    Shipment,
    TimelineEvent,
    User,
)

# Far more than a real conversation has. It keeps one hostile chat from slowing the desk down.
MOST_MESSAGES = 500
# Hiding private words takes the more time the longer the text is, and nobody else gets an
# answer meanwhile. A normal conversation has about a tenth of this.
MOST_CHARACTERS = 12_000
MOST_EVENTS = 1_000

# The reason stays while the bot talks again, until somebody or a booking has settled the case.
# The values are part of the SQL text. Only then can Postgres see that its partial index fits.
_NEEDS_HUMAN = or_(
    Conversation.lifecycle == literal_column("'handed_over'"),
    Conversation.holder == literal_column("'human'"),
    Conversation.handover_reason.is_not(None),
)
_DONE = Conversation.lifecycle.in_([Lifecycle.DONE, Lifecycle.CLOSED, Lifecycle.OPTED_OUT])


@dataclass(frozen=True, slots=True)
class Filters:
    status: Lifecycle | None = None
    needs_human: bool | None = None
    # The counts follow these four and not the two above.
    reason: Reason | None = None
    language: Language | None = None
    brand_id: uuid.UUID | None = None
    awb: str | None = None


@dataclass(frozen=True, slots=True)
class Cursor:
    """The last row of a page. The next page starts after it."""

    updated_at: datetime
    ref: uuid.UUID

    def encode(self) -> str:
        text = f"{self.updated_at.isoformat()} {self.ref}"
        return base64.urlsafe_b64encode(text.encode()).decode()

    @classmethod
    def decode(cls, text: str) -> "Cursor":
        """Raises ValueError if we did not make this one."""
        time, _, ref = base64.urlsafe_b64decode(text.encode()).decode().partition(" ")
        updated_at = datetime.fromisoformat(time)
        if updated_at.tzinfo is None:
            raise ValueError("a time without an offset")
        try:
            return cls(updated_at.astimezone(UTC), uuid.UUID(ref))
        except OverflowError:
            raise ValueError("a time out of range") from None


@dataclass(frozen=True, slots=True)
class Case:
    """A conversation with what the desk shows beside it."""

    row: Conversation
    shipment: Shipment
    brand: str | None
    holder_login: str | None


@dataclass(frozen=True, slots=True)
class Counted:
    needs_human: int
    active: int
    done: int


async def find_page(
    db: AsyncSession, tenant_id: uuid.UUID, filters: Filters, after: Cursor | None, size: int
) -> list[Case]:
    """Newest first. Asks for one more than `size`, so the caller knows if there is a next page."""
    query = _cases(tenant_id).where(*_conditions(tenant_id, filters))
    if filters.status:
        query = query.where(Conversation.lifecycle == filters.status)
    if filters.needs_human is not None:
        query = query.where(_NEEDS_HUMAN if filters.needs_human else not_(_NEEDS_HUMAN))
    if after:
        place = tuple_(
            literal(after.updated_at, DateTime(timezone=True)), literal(after.ref, Uuid())
        )
        query = query.where(tuple_(Conversation.updated_at, Conversation.ref) < place)
    query = query.order_by(Conversation.updated_at.desc(), Conversation.ref.desc())
    return [Case(*row) for row in await db.execute(query.limit(size + 1))]


async def count(db: AsyncSession, tenant_id: uuid.UUID, filters: Filters) -> Counted:
    query = select(
        func.count().filter(_NEEDS_HUMAN),
        func.count().filter(not_(_NEEDS_HUMAN), not_(_DONE)),
        func.count().filter(not_(_NEEDS_HUMAN), _DONE),
    ).where(Conversation.tenant_id == tenant_id, *_conditions(tenant_id, filters))
    return Counted(*(await db.execute(query)).one())


async def find_case(db: AsyncSession, tenant_id: uuid.UUID, ref: uuid.UUID) -> Case | None:
    row = (await db.execute(_cases(tenant_id).where(Conversation.ref == ref))).one_or_none()
    return Case(*row) if row else None


async def find_id(db: AsyncSession, tenant_id: uuid.UUID, ref: uuid.UUID) -> str | None:
    """The secret ID, only to pass it to the engine."""
    query = select(Conversation.id).where(
        Conversation.tenant_id == tenant_id, Conversation.ref == ref
    )
    return await db.scalar(query)


async def last_messages(
    db: AsyncSession, tenant_id: uuid.UUID, conversation_ids: Sequence[str]
) -> dict[str, Message]:
    query = (
        select(Message)
        .where(Message.tenant_id == tenant_id, Message.conversation_id.in_(conversation_ids))
        .ext(distinct_on(Message.conversation_id))
        .order_by(Message.conversation_id, Message.seq.desc())
    )
    return {message.conversation_id: message for message in await db.scalars(query)}


async def messages_of(db: AsyncSession, row: Conversation) -> tuple[list[Message], bool]:
    """The newest messages, oldest first, and whether older ones are left out."""
    query = (
        select(Message)
        .where(Message.tenant_id == row.tenant_id, Message.conversation_id == row.id)
        .order_by(Message.seq.desc())
        .limit(MOST_MESSAGES + 1)
    )
    newest = list(await db.scalars(query))
    lengths = accumulate(len(message.text) for message in newest[:MOST_MESSAGES])
    # The last message always comes along, however long it is.
    fitting = max(1, sum(length <= MOST_CHARACTERS for length in lengths))
    return newest[:fitting][::-1], len(newest) > fitting


async def timeline_of(db: AsyncSession, row: Conversation) -> list[TimelineEvent]:
    query = (
        select(TimelineEvent)
        .where(TimelineEvent.tenant_id == row.tenant_id, TimelineEvent.conversation_id == row.id)
        .order_by(TimelineEvent.seq.desc())
        .limit(MOST_EVENTS)
    )
    return list(await db.scalars(query))[::-1]


async def writes_of(
    db: AsyncSession, row: Conversation
) -> list[tuple[OutboxWrite, ConfirmedDecision, Message | None, str | None]]:
    """Each courier action with the decision it belongs to, and the message that confirmed it or
    the login of the person who decided it."""
    query = (
        select(OutboxWrite, ConfirmedDecision, Message, User.login)
        .join(
            ConfirmedDecision,
            and_(
                ConfirmedDecision.tenant_id == OutboxWrite.tenant_id,
                ConfirmedDecision.id == OutboxWrite.decision_id,
            ),
        )
        .outerjoin(
            Message,
            and_(
                Message.tenant_id == ConfirmedDecision.tenant_id,
                Message.id == ConfirmedDecision.message_id,
            ),
        )
        .outerjoin(
            User,
            and_(
                User.tenant_id == ConfirmedDecision.tenant_id,
                User.id == ConfirmedDecision.user_id,
            ),
        )
        # The index of this table starts with the shipment.
        .where(
            OutboxWrite.tenant_id == row.tenant_id,
            OutboxWrite.shipment_id == row.shipment_id,
            OutboxWrite.conversation_id == row.id,
        )
        .order_by(OutboxWrite.seq)
    )
    return [
        (write, decision, message, login)
        for write, decision, message, login in await db.execute(query)
    ]


def _cases(tenant_id: uuid.UUID) -> Any:
    return (
        select(Conversation, Shipment, Brand.name, User.login)
        .join(
            Shipment,
            and_(
                Shipment.tenant_id == Conversation.tenant_id,
                Shipment.id == Conversation.shipment_id,
            ),
        )
        .outerjoin(
            Brand, and_(Brand.tenant_id == Shipment.tenant_id, Brand.id == Shipment.brand_id)
        )
        .outerjoin(
            User, and_(User.tenant_id == Conversation.tenant_id, User.id == Conversation.held_by)
        )
        .where(Conversation.tenant_id == tenant_id)
    )


def _conditions(tenant_id: uuid.UUID, filters: Filters) -> list[ColumnElement[bool]]:
    found: list[ColumnElement[bool]] = []
    if filters.reason:
        found.append(Conversation.reason == filters.reason)
    if filters.language:
        found.append(Conversation.language == filters.language)
    if filters.brand_id or filters.awb:
        shipments = select(Shipment.id).where(Shipment.tenant_id == tenant_id)
        if filters.brand_id:
            shipments = shipments.where(Shipment.brand_id == filters.brand_id)
        if filters.awb:
            # Any part of it: people often know only the last digits.
            shipments = shipments.where(Shipment.awb.icontains(filters.awb, autoescape=True))
        found.append(Conversation.shipment_id.in_(shipments))
    return found
