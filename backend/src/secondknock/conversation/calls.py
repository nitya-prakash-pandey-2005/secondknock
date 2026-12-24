"""The one voice call of a conversation, as rows. Every function runs inside a transaction of the
caller, who has locked the conversation first.

    ringing  ->  active  ->  ended
       |                       ^
       +---- not answered -----+

A call is another way to talk in the same conversation. It decides nothing: what the customer
says goes through `Engine.hear`, and the engine treats it like a written message. This file only
knows that a call exists, who is in it, and why it ended.
"""

import uuid
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from secondknock.contracts import Lifecycle
from secondknock.conversation import store
from secondknock.db.models import (
    Actor,
    Call,
    CallAsker,
    CallOutcome,
    CallState,
    Channel,
    Conversation,
    Holder,
)

RING_FOR = timedelta(seconds=45)
# Longer than the slowest turn, and than two questions without an answer.
LOST_AFTER = timedelta(seconds=150)
LONGEST_CALL = timedelta(minutes=5)
MOST_TURNS = 15
# Turns in a row without any words.
MOST_MISSES = 3

# Nobody has got an answer, so the case goes to a person, just as it does without a call.
NEEDS_A_PERSON = frozenset(
    {CallOutcome.DECLINED, CallOutcome.MISSED, CallOutcome.HUNG_UP, CallOutcome.NO_MICROPHONE}
    | {CallOutcome.SILENT, CallOutcome.NOT_HEARD, CallOutcome.LOST, CallOutcome.SPEECH_FAILED}
    | {CallOutcome.TOO_LONG, CallOutcome.NO_BUDGET}
)
WAITING = (Lifecycle.AWAITING_CUSTOMER, Lifecycle.AWAITING_CONFIRMATION)


async def call_of(session: AsyncSession, conversation_id: str) -> Call | None:
    query = select(Call).where(Call.conversation_id == conversation_id)
    return await session.scalar(query.execution_options(populate_existing=True))


async def open_call(session: AsyncSession, conversation_id: str) -> Call | None:
    call = await call_of(session, conversation_id)
    return call if call and call.state != CallState.ENDED else None


async def may_ring(session: AsyncSession, row: Conversation) -> bool:
    """Only a customer who owes us an answer, only once, and never after STOP."""
    return (
        row.channel == Channel.WEB_CHAT
        # A scripted customer has no page where it could ring.
        and not row.simulated
        and row.closed_at is None
        and row.holder == Holder.BOT
        # This also knows a STOP from another conversation.
        and (await store.read_state(session, row)).lifecycle in WAITING
        and await store.next_unread(session, row.id) is None
        and await call_of(session, row.id) is None
    )


def ring(session: AsyncSession, row: Conversation, asked_by: CallAsker, now: datetime) -> None:
    session.add(
        Call(
            tenant_id=row.tenant_id,
            conversation_id=row.id,
            asked_by=asked_by.value,
            created_at=now,
        )
    )
    row.version += 1
    store.note(session, row, Actor.BOT, "call_ringing", {"asked_by": asked_by.value})


def answer(
    session: AsyncSession, row: Conversation, call: Call, device: uuid.UUID, now: datetime
) -> None:
    call.state, call.device = CallState.ACTIVE.value, device
    call.answered_at = call.heard_at = now
    row.version += 1
    store.note(session, row, Actor.CUSTOMER, "call_answered")


def end(
    session: AsyncSession, row: Conversation, call: Call, outcome: CallOutcome, now: datetime
) -> None:
    call.state, call.outcome, call.ended_at = CallState.ENDED.value, outcome.value, now
    row.version += 1
    seconds = round((now - call.answered_at).total_seconds()) if call.answered_at else None
    data = {"outcome": outcome.value, "seconds": seconds, "turns": call.turns}
    store.note(session, row, Actor.SYSTEM, "call_ended", data)


async def end_open(
    session: AsyncSession, row: Conversation, outcome: CallOutcome, now: datetime
) -> None:
    """Something else has happened in the conversation, and the call makes no sense any more."""
    if call := await open_call(session, row.id):
        end(session, row, call, outcome, now)
