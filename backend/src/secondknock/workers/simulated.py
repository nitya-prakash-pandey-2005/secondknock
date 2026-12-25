"""Simulated customers, so that the demo is never empty.

They answer every failed delivery that polling finds in the demo, a slow drip of the sandbox's
older ones, and a few fresh ones each day. Everything goes through the real engine and the real
sandbox. Each conversation is marked as simulated, and only those are ever answered here.

Cost, when nothing fails: starting one takes up to 3 courier calls, and what it asks for up to 3
more. With 40 a day that is one call in 6 minutes, always at background priority. What polling
finds counts towards the 40, but is never turned away.
"""

import logging
import uuid
from datetime import datetime, timedelta
from enum import StrEnum

from sqlalchemy import exists, func, select, update
from sqlalchemy.ext.asyncio import AsyncEngine

from secondknock.clock import IST
from secondknock.contracts import Language, Reason
from secondknock.conversation.engine import Engine
from secondknock.db.engine import session_factory
from secondknock.db.models import (
    Author,
    Channel,
    Conversation,
    Holder,
    Message,
    NdrSource,
    TenantKind,
)
from secondknock.db.models import NdrEvent as NdrEventRow
from secondknock.ingest.background import own_tenants
from secondknock.ingest.intake import SIMULATED_NAMES, made_by_us, one_of, unknown
from secondknock.ingest.poller import pages_in
from secondknock.tms.models import NdrEvent
from secondknock.tms.port import Courier, PracticeCourier
from secondknock.workers.scripts import next_line, pick
from secondknock.workers.timers import WAITING_FOR_THE_CUSTOMER

# They need a minute to type.
THINKING = timedelta(minutes=1)
# After a try to start one, whether it worked or not. A courier in trouble gets few tries.
SHORTEST_GAP = timedelta(minutes=10)
START_SECONDS = 40.0
ANSWER_SECONDS = 60.0
# Seeded failures are old. A younger one may belong to a visitor who is just opening it.
SEEDED_AFTER = timedelta(days=1)

_REASONS = tuple(Reason)
_LANGUAGES = tuple(Language)

_log = logging.getLogger(__name__)


class SimulatedEvent(StrEnum):
    STARTED = "simulated_started"
    FAILED = "simulated_failed"


class SimulatedCustomers:
    """Give it an engine without a language model."""

    def __init__(self, db: AsyncEngine, engine: Engine, per_day: int, fresh_per_day: int) -> None:
        self._db = db
        self._sessions = session_factory(db)
        self._engine = engine
        self._clock = engine.couriers.times.clock
        self._per_day = per_day
        self._fresh_per_day = min(fresh_per_day, per_day)
        self._not_before: datetime | None = None

    async def run(self) -> None:
        for tenant_id in await own_tenants(self._db, TenantKind.DEMO):
            await self.adopt(tenant_id)
            await self.answer(tenant_id)
            await self.start_one(tenant_id)

    # --- taking over what polling found ----------------------------------------------------

    async def adopt(self, tenant_id: uuid.UUID) -> None:
        """Play the customers of the failures that polling found. The sandbox made those up, so
        nobody would ever answer, and each one would end on the desk of a person.

        A conversation in which somebody has written, or that a person holds, stays theirs. So
        does one from a webhook or a CSV file: whoever sent it wants to play the customer.
        """
        found = (
            select(Conversation.id)
            .join(NdrEventRow, NdrEventRow.id == Conversation.ndr_event_id)
            .where(
                Conversation.tenant_id == tenant_id,
                NdrEventRow.tenant_id == tenant_id,
                NdrEventRow.source == NdrSource.POLL,
                Conversation.simulated.is_(False),
                Conversation.channel == Channel.WEB_CHAT,
                Conversation.holder == Holder.BOT,
                Conversation.closed_at.is_(None),
                Conversation.lifecycle.in_(WAITING_FOR_THE_CUSTOMER),
            )
            # The engine locks a conversation before it saves a message in it.
            .with_for_update(of=Conversation, key_share=True, skip_locked=True)
        )
        somebody_wrote = exists().where(
            Message.tenant_id == Conversation.tenant_id,
            Message.conversation_id == Conversation.id,
            Message.author == Author.CUSTOMER,
        )
        async with self._sessions.begin() as session:
            ids = list(await session.scalars(found))
            if ids:
                # Asked now, with the lock in hand: the search above may have seen an older state.
                await session.execute(
                    update(Conversation)
                    .where(Conversation.id.in_(ids), ~somebody_wrote)
                    .values(simulated=True)
                    .execution_options(synchronize_session=False)
                )

    # --- answering -----------------------------------------------------------------------

    async def answer(self, tenant_id: uuid.UUID) -> None:
        """Everyone whose turn it is writes one message."""
        for row, said in await self._waiting(tenant_id):
            text = next_line(Reason(row.reason), Language(row.language), row.id, said)
            if text is None:
                continue
            try:
                await self._engine.receive(
                    row.id,
                    text,
                    channel=Channel.WEB_CHAT,
                    # Two workers write the same message with the same ID, so it counts once.
                    client_message_id=f"simulated-{said + 1}",
                    seconds=ANSWER_SECONDS,
                )
            except Exception:
                _log.exception(SimulatedEvent.FAILED, extra={"conversation_id": row.id})

    async def _waiting(self, tenant_id: uuid.UUID) -> list[tuple[Conversation, int]]:
        """Simulated customers who have been asked something, and how often they have written."""
        messages = (
            select(
                func.max(Message.created_at).label("latest"),
                func.count().filter(Message.author == Author.CUSTOMER).label("said"),
            )
            .where(
                Message.tenant_id == Conversation.tenant_id,
                Message.conversation_id == Conversation.id,
            )
            .lateral("messages")
        )
        query = (
            select(Conversation, messages.c.said)
            .join(messages, messages.c.latest <= self._clock.now() - THINKING)
            .where(
                Conversation.tenant_id == tenant_id,
                Conversation.simulated,
                Conversation.channel == Channel.WEB_CHAT,
                Conversation.holder == Holder.BOT,
                Conversation.closed_at.is_(None),
                Conversation.lifecycle.in_(WAITING_FOR_THE_CUSTOMER),
            )
            .order_by(Conversation.created_at)
        )
        async with self._sessions() as session:
            return [(row, said) for row, said in await session.execute(query)]

    # --- starting ------------------------------------------------------------------------

    async def start_one(self, tenant_id: uuid.UUID) -> None:
        """Start the next one if it is time. They are spread evenly over the day, and what was
        missed is not made up for."""
        now = self._clock.now()
        if self._per_day == 0 or (self._not_before and now < self._not_before):
            return
        today, latest = await self._started(tenant_id, now)
        if today >= self._per_day:
            return
        if latest and now - latest < timedelta(days=1) / self._per_day:
            return
        self._not_before = now + SHORTEST_GAP
        client = await self._engine.background_client(tenant_id)
        if client is None:
            return
        # The same for two workers that get here together, so that they pick the same event.
        seed = f"{now:%Y-%m-%d %H}:{now.minute // 10}"
        # True for exactly `fresh_per_day` of the day, evenly spread.
        fresh = today * self._fresh_per_day % self._per_day < self._fresh_per_day
        event: NdrEvent | None
        if fresh and isinstance(client, PracticeCourier):
            event = await self._make(client, seed)
        else:
            fresh, event = False, await self._find(tenant_id, client, seed)
        if event is None:
            return
        await self._engine.start(
            tenant_id,
            event,
            channel=Channel.WEB_CHAT,
            source=NdrSource.SANDBOX if fresh else NdrSource.POLL,
            simulated=True,
            seconds=START_SECONDS,
        )
        _log.info(SimulatedEvent.STARTED, extra={"tenant_id": tenant_id, "count": today + 1})

    async def _started(self, tenant_id: uuid.UUID, now: datetime) -> tuple[int, datetime | None]:
        """How many started today in India, and when the last one started."""
        midnight = now.astimezone(IST).replace(hour=0, minute=0, second=0, microsecond=0)
        query = select(
            func.count().filter(Conversation.created_at >= midnight),
            func.max(Conversation.created_at),
        ).where(Conversation.tenant_id == tenant_id, Conversation.simulated)
        async with self._sessions() as session:
            today, latest = (await session.execute(query)).one()
            return today, latest

    async def _make(self, client: PracticeCourier, seed: str) -> NdrEvent:
        """A fresh failure. Polling leaves it alone because of the name."""
        reason = _REASONS[pick(f"reason {seed}", len(_REASONS))]
        language = _LANGUAGES[pick(f"language {seed}", len(_LANGUAGES))]
        name = one_of(SIMULATED_NAMES, f"name {seed}")
        return await client.create_ndr(reason, language, name, deadline=self._deadline())

    async def _find(self, tenant_id: uuid.UUID, client: Courier, seed: str) -> NdrEvent | None:
        """One of the seeded failures that nobody has talked about yet."""
        first = await client.list_ndrs(1, deadline=self._deadline())
        number = 1 + pick(f"page {seed}", pages_in(first.total))
        page = first if number == 1 else await client.list_ndrs(number, deadline=self._deadline())
        before = self._clock.now() - SEEDED_AFTER
        old = [
            event
            for event in page.events
            if event.status == "open"
            and not made_by_us(event)
            and event.attempted_at
            and event.attempted_at < before
        ]
        async with self._sessions() as session:
            free = await unknown(session, tenant_id, old)
        return free[pick(f"event {seed}", len(free))] if free else None

    def _deadline(self) -> float:
        return self._engine.couriers.times.timer() + START_SECONDS
