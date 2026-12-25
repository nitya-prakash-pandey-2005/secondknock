"""One courier action by the person who holds the conversation. For the engine only.

`check` looks at everything that can stand against it. The engine calls it twice: once before it
asks the courier about a pincode, and once more with the row locked, where it counts.
"""

import uuid
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import exists, select
from sqlalchemy.ext.asyncio import AsyncSession

from secondknock.contracts import (
    AddressDraft,
    Decision,
    Lifecycle,
    PincodeStatus,
    StaffBasis,
    WriteIntent,
    WriteOp,
)
from secondknock.conversation import store
from secondknock.db.models import ConfirmedDecision, Conversation, Holder, Shipment
from secondknock.decisions.staff import NotPossible, act


@dataclass(frozen=True, slots=True)
class StaffAction:
    """`id` stands for one press of the button."""

    id: uuid.UUID
    user_id: uuid.UUID
    basis: StaffBasis
    write: WriteIntent


class CannotAct(Exception):
    """Nothing was written. `why` says what to tell the person."""

    def __init__(self, why: str) -> None:
        super().__init__(why)
        self.why = why


# What else can stand against it, beside the reasons in decisions/staff.py.
REPLACED = "replaced"
NOT_YOURS = "not_yours"
SOMEBODY_ELSE = "somebody_else"
CHANGED = "changed"
STILL_WRITING = "still_writing"


async def is_known(session: AsyncSession, row: Conversation, action: StaffAction) -> bool:
    """True if this press of the button has already made a decision."""
    known = exists().where(
        ConfirmedDecision.conversation_id == row.id, ConfirmedDecision.action_id == action.id
    )
    return bool(await session.scalar(select(known)))


async def check(
    session: AsyncSession,
    row: Conversation,
    action: StaffAction,
    version: int,
    now: datetime,
    pincode: PincodeStatus = PincodeStatus.UNCHECKED,
) -> Decision:
    """The decision to save. Raises CannotAct."""
    if row.closed_at:
        raise CannotAct(REPLACED)
    state = await store.read_state(session, row)
    if state.lifecycle is Lifecycle.OPTED_OUT:
        raise CannotAct(NotPossible.OPTED_OUT)
    if row.held_by != action.user_id:
        raise CannotAct(SOMEBODY_ELSE if row.holder == Holder.HUMAN else NOT_YOURS)
    if row.version != version:
        raise CannotAct(CHANGED)
    # A STOP never waits for anything. Every other action builds on how things stand now, and
    # while a write has no result we do not know that.
    if action.write.op is not WriteOp.OPT_OUT and await store.has_open_decision(session, row.id):
        raise CannotAct(STILL_WRITING)
    shipment = await session.get_one(Shipment, row.shipment_id)
    context = await store.context_of(session, row, now, pincode)
    courier_has = AddressDraft(shipment.line1, shipment.landmark, shipment.pincode)
    decision = act(state, action.write, context, courier_has)
    if isinstance(decision, NotPossible):
        raise CannotAct(decision)
    return decision
