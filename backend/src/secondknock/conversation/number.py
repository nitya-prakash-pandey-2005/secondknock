"""The customer's phone number, for the person who has taken over and has to call them.

We never store it. So it is read from the courier each time, goes to that one person, and is kept
nowhere: not in the database, not in a log and not in the timeline. The timeline says who looked.
"""

import uuid

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from secondknock.contracts import Lifecycle
from secondknock.conversation import store
from secondknock.conversation.couriers import Couriers
from secondknock.conversation.staff import NOT_YOURS, REPLACED, SOMEBODY_ELSE, CannotAct
from secondknock.db.models import Actor, Conversation, Holder, Shipment
from secondknock.decisions.staff import NotPossible
from secondknock.tms.errors import TmsNotFound, TmsUnauthorized

# A person is looking at the button, so they would rather hear "busy" than wait a minute.
_SECONDS = 15.0


async def read_number(
    sessions: async_sessionmaker[AsyncSession],
    couriers: Couriers,
    conversation_id: str,
    user_id: uuid.UUID,
) -> str | None:
    """None if the courier has none. Raises CannotAct or TmsError."""
    async with sessions() as session:
        row = await session.get_one(Conversation, conversation_id)
        await _check(session, row, user_id)
        awb = (await session.get_one(Shipment, row.shipment_id)).awb
    client = await couriers.client_for(row.tenant_id)
    if client is None:
        raise TmsUnauthorized
    try:
        event = await client.get_ndr(awb, deadline=couriers.times.timer() + _SECONDS)
        number = (event.customer.phone or "").strip() or None
    except TmsNotFound:
        number = None
    async with sessions.begin() as session:
        row = await store.lock(session, conversation_id)
        # Once more: they may have given it back while the courier was answering.
        await _check(session, row, user_id)
        data = {"outcome": "shown" if number else "none"}
        store.note(session, row, Actor.HUMAN, "number_viewed", data, user_id=user_id)
    return number


async def _check(session: AsyncSession, row: Conversation, user_id: uuid.UUID) -> None:
    if row.closed_at:
        raise CannotAct(REPLACED)
    if row.held_by != user_id:
        raise CannotAct(SOMEBODY_ELSE if row.holder == Holder.HUMAN else NOT_YOURS)
    if (await store.read_state(session, row)).lifecycle is Lifecycle.OPTED_OUT:
        raise CannotAct(NotPossible.OPTED_OUT)
