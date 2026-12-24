"""What happens when a customer stays silent: one reminder, then one call, then a person.

The call only exists where the speech service has a key. Without it, or when today's money for it
is spent, a person comes right after the reminder.

There is no list of timers to keep in step with the conversations. Each pass asks the database
who is silent now, so a restart, a second worker or an hour without a worker changes nothing.
A question about a day is not repeated once that day has begun without an answer: a person
finds a new one with the customer.
The engine has the last word: it does nothing if the conversation has changed since we looked.

A message that was stored but never acted on is not silence. The API may have died at that
moment, and then the customer waits for us. Such a message is handed to the engine again.
"""

import logging
from collections.abc import Awaitable, Sequence
from datetime import date, datetime, timedelta
from enum import StrEnum
from typing import Any

from sqlalchemy import Text, and_, exists, func, or_, select
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.ext.asyncio import AsyncEngine

from secondknock.clock import IST
from secondknock.contracts import Lifecycle, Slot, WriteOp
from secondknock.conversation.engine import Engine
from secondknock.db.engine import session_factory
from secondknock.db.models import (
    Author,
    Brand,
    Call,
    CallState,
    Channel,
    Conversation,
    Holder,
    Message,
    OptOut,
    Shipment,
    TimelineEvent,
)
from secondknock.ingest.hours import may_write_first
from secondknock.understanding.dates import SLOT_STARTS
from secondknock.voice.calls import Caller

WAITING_FOR_THE_CUSTOMER = (Lifecycle.AWAITING_CUSTOMER, Lifecycle.AWAITING_CONFIRMATION)
# Longer than any request of ours may take, so nobody is working on the message any more.
FORGOTTEN_AFTER = timedelta(minutes=3)
# After a day of trying, this message is not going to work.
GIVE_UP_AFTER = timedelta(days=1)
ANSWER_SECONDS = 60.0
_MOST_FORGOTTEN = 20

_log = logging.getLogger(__name__)


class TimerEvent(StrEnum):
    REMINDED = "timer_reminded"
    CALLED = "timer_called"
    CALL_ENDED = "timer_call_ended"
    HANDED_OVER = "timer_handed_over"
    ANSWERED_LATE = "timer_answered_late"
    FAILED = "timer_failed"


class Timers:
    def __init__(
        self,
        db: AsyncEngine,
        engine: Engine,
        reminder_after: timedelta,
        handover_after: timedelta,
        *,
        calls_on: bool = False,
    ) -> None:
        self._sessions = session_factory(db)
        self._engine = engine
        self._clock = engine.couriers.times.clock
        self._reminder_after = reminder_after
        self._handover_after = handover_after
        self._caller = Caller(db, engine)
        self._calls_on = calls_on

    async def run(self) -> None:
        # Also without a key: it may have been taken away while a telephone was ringing.
        await self._end_calls()
        for conversation_id, version, action in await self.due():
            if action is TimerEvent.REMINDED:
                step = self._engine.remind(conversation_id, version)
            elif action is TimerEvent.CALLED:
                step = self._caller.ring(conversation_id, version)
            else:
                step = self._engine.hand_over(conversation_id, version)
            await self._try(conversation_id, step, action)
        for message in await self._forgotten():
            step = self._answer(message)
            await self._try(message.conversation_id, step, TimerEvent.ANSWERED_LATE)

    async def _try(self, conversation_id: str, step: Awaitable[bool], done: TimerEvent) -> None:
        """One broken conversation must not stop the others."""
        extra = {"conversation_id": conversation_id}
        try:
            if await step:
                _log.info(done, extra=extra)
        except Exception:
            _log.exception(TimerEvent.FAILED, extra=extra)

    async def _end_calls(self) -> None:
        for conversation_id in await self._caller.abandoned():
            step = self._caller.end_abandoned(conversation_id)
            await self._try(conversation_id, step, TimerEvent.CALL_ENDED)

    async def due(self) -> list[tuple[str, int, TimerEvent]]:
        """Which conversation, in which version, and what is to be done."""
        now = self._clock.now()
        may_call = self._calls_on and await self._caller.may_ring()
        found = []
        for row in await self._silent(now - min(self._reminder_after, self._handover_after)):
            silence = now - row.since
            if row.reminded:
                if silence < self._handover_after:
                    continue
                if not may_call or row.called or row.simulated or _is_too_late(row, now):
                    found.append((row.id, row.version, TimerEvent.HANDED_OVER))
                elif may_write_first(row.contact_from, row.contact_until, now):
                    found.append((row.id, row.version, TimerEvent.CALLED))
            elif silence >= self._reminder_after:
                # A hand-over tells the customer nothing, so it does not have to wait for the day.
                if _is_too_late(row, now):
                    found.append((row.id, row.version, TimerEvent.HANDED_OVER))
                elif may_write_first(row.contact_from, row.contact_until, now):
                    found.append((row.id, row.version, TimerEvent.REMINDED))
        return found

    async def _silent(self, before: datetime) -> Sequence[Any]:
        """Conversations where the customer has the word and has not used it.

        Everything the engine would refuse anyway is left out here, or it would come again in
        every pass.
        """
        last = (
            select(Message.author, Message.created_at)
            .where(
                Message.tenant_id == Conversation.tenant_id,
                Message.conversation_id == Conversation.id,
            )
            .order_by(Message.seq.desc())
            .limit(1)
            .lateral("last")
        )
        keys = func.string_to_array(Message.template_key, "+", type_=ARRAY(Text))
        reminded = exists().where(
            Message.tenant_id == Conversation.tenant_id,
            Message.conversation_id == Conversation.id,
            Message.author == Author.BOT,
            keys.overlap(["reminder", "reminder_slot"]),
        )
        stopped = exists().where(
            OptOut.tenant_id == Conversation.tenant_id,
            or_(OptOut.shipment_id == Shipment.id, OptOut.phone_hash == Shipment.phone_hash),
        )
        call = exists().where(
            Call.tenant_id == Conversation.tenant_id, Call.conversation_id == Conversation.id
        )
        # A person who gives the conversation back to the bot starts the silence anew.
        since = func.greatest(last.c.created_at, Conversation.updated_at).label("since")
        query = (
            select(
                Conversation.id,
                Conversation.version,
                Conversation.lifecycle,
                Conversation.pending,
                since,
                Conversation.simulated,
                reminded.label("reminded"),
                call.label("called"),
                Brand.contact_from,
                Brand.contact_until,
            )
            .join(Shipment, Shipment.id == Conversation.shipment_id)
            .join(last, last.c.author != Author.CUSTOMER.value)
            .outerjoin(Brand, Brand.id == Shipment.brand_id)
            .where(
                Conversation.lifecycle.in_(WAITING_FOR_THE_CUSTOMER),
                Conversation.holder == Holder.BOT,
                Conversation.closed_at.is_(None),
                Conversation.channel != Channel.EVALUATION,
                since <= before,
                ~stopped,
                ~call.where(Call.state != CallState.ENDED),
            )
            .order_by(since)
        )
        async with self._sessions() as session:
            return (await session.execute(query)).all()

    async def _forgotten(self) -> list[Message]:
        now = self._clock.now()
        read = exists().where(
            TimelineEvent.tenant_id == Message.tenant_id,
            TimelineEvent.conversation_id == Message.conversation_id,
            TimelineEvent.message_id == Message.id,
            TimelineEvent.kind == "message_read",
        )
        query = (
            select(Message)
            .join(
                Conversation,
                and_(
                    Conversation.id == Message.conversation_id,
                    Conversation.closed_at.is_(None),
                    Conversation.channel != Channel.EVALUATION,
                ),
            )
            .where(
                Message.author == Author.CUSTOMER,
                # The engine recognises the message by this ID and does not store it again.
                Message.client_message_id.is_not(None),
                Message.created_at.between(now - GIVE_UP_AFTER, now - FORGOTTEN_AFTER),
                ~read,
            )
            .order_by(Message.seq)
            .limit(_MOST_FORGOTTEN)
        )
        async with self._sessions() as session:
            return list(await session.scalars(query))

    async def _answer(self, message: Message) -> bool:
        async with self._sessions() as session:
            row = await session.get_one(Conversation, message.conversation_id)
        await self._engine.receive(
            message.conversation_id,
            message.text,
            channel=Channel(row.channel),
            client_message_id=message.client_message_id,
            seconds=ANSWER_SECONDS,
        )
        return True


def _is_too_late(row: Any, now: datetime) -> bool:
    """True if we have asked about a delivery whose time of the day has already begun."""
    if row.lifecycle != Lifecycle.AWAITING_CONFIRMATION or not row.pending:
        return False
    for write in row.pending["writes"]:
        if write["op"] == WriteOp.REATTEMPT:
            day, slot = date.fromisoformat(write["payload"]["date"]), Slot(write["payload"]["slot"])
            return datetime.combine(day, SLOT_STARTS[slot], IST) <= now
    return False
