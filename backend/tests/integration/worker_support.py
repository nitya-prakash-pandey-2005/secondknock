"""Shared by the tests of polling, timers, the chat and the simulated customers.

The simulated courier and our code live on a clock that the test moves. Postgres stamps new
rows with its own real clock. So `Office.wait` first puts every fresh row at the test's present,
and only then lets time pass.
"""

from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, time, timedelta
from typing import Any
from uuid import UUID

import httpx
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncEngine

from integration.engine_support import Shop, open_shop
from secondknock.config import Settings
from secondknock.db.engine import session_factory
from secondknock.db.models import Brand, Conversation, Message, Shipment, Tenant
from secondknock.tms.models import NdrEvent
from secondknock.understanding.llm import NoProvider
from secondknock.workers.main import Worker
from tms_simulator.courier import Shipment as CourierShipment

WINDOW_SECONDS = 62


@dataclass
class Office:
    """The shop with a demo tenant of ours, and a worker for it."""

    shop: Shop
    db: AsyncEngine
    tenant_id: UUID
    worker: Worker
    opened_at: datetime
    # When each courier call was sent.
    calls: list[datetime] = field(default_factory=list)

    @property
    def now(self) -> datetime:
        return self.shop.engine.couriers.times.clock.now()

    def new_worker(self, **changes: Any) -> Worker:
        """A new process. The old one's memory is gone."""
        settings: Settings = self.shop.settings.model_copy(update=changes)
        http: httpx.AsyncClient = self.shop.api.state.http
        times = self.shop.engine.couriers.times
        self.worker = Worker(settings, self.db, http, NoProvider(), times)
        return self.worker

    # --- time ----------------------------------------------------------------------------

    async def wait(self, minutes: float) -> None:
        assert self.shop.time
        values = {"now": self.now, "opened": self.opened_at}
        async with self.db.begin() as connection:
            for table in ("messages", "conversations"):
                where = "SET created_at = :now WHERE created_at >= :opened"
                await connection.execute(text(f"UPDATE {table} {where}"), values)
            await connection.execute(
                text("UPDATE conversations SET updated_at = :now WHERE updated_at >= :opened"),
                values,
            )
        self.shop.time.clock.advance(minutes * 60)

    def set_clock(self, at: datetime) -> None:
        assert self.shop.time
        self.shop.time.clock.at = at

    def most_calls_in_a_window(self) -> int:
        """The most courier calls in any 62 seconds."""
        window = timedelta(seconds=WINDOW_SECONDS)
        return max((sum(at <= c < at + window for c in self.calls) for at in self.calls), default=0)

    # --- the courier -----------------------------------------------------------------------

    @property
    def courier_shipments(self) -> dict[str, CourierShipment]:
        return self.shop.tms._tenants[self.shop.api_key].shipments

    def add_old(self, count: int, days: float = 3) -> list[str]:
        """Failed deliveries from before we had anything to do with this courier."""
        awbs = [self.shop.new_shipment() for _ in range(count)]
        failed_at = self.now - timedelta(days=days)
        for awb in awbs:
            shipment = self.courier_shipments[awb]
            shipment.ndr = replace(shipment.ndr, attempted_at=failed_at)
            shipment.timeline = [replace(shipment.timeline[0], at=failed_at)]
        return awbs

    def move_to_front(self, awb: str) -> None:
        """The courier sorts its list again."""
        shipments = self.courier_shipments
        first = shipments.pop(awb)
        others = dict(shipments)
        shipments.clear()
        shipments.update({awb: first, **others})

    async def event(self, awb: str) -> NdrEvent:
        client = await self.worker.engine.background_client(self.tenant_id)
        assert client
        return await client.get_ndr(awb)

    # --- what we have ----------------------------------------------------------------------

    async def add_brand(
        self, name: str, hours: tuple[time, time] | None = None, tone: str = "neutral"
    ) -> None:
        start, end = hours or (None, None)
        async with session_factory(self.db).begin() as session:
            session.add(
                Brand(
                    tenant_id=self.tenant_id,
                    name=name,
                    tone=tone,
                    allowed_ops=["address", "payment-mode", "reattempt", "rto", "opt-out"],
                    languages=["en", "hi", "hinglish", "ta"],
                    max_reschedules=2,
                    max_pincode_failures=3,
                    contact_from=start,
                    contact_until=end,
                )
            )

    async def conversations(self, awb: str | None = None) -> list[Conversation]:
        query = (
            select(Conversation)
            .join(Shipment, Shipment.id == Conversation.shipment_id)
            .where(Conversation.tenant_id == self.tenant_id)
            .order_by(Conversation.created_at)
        )
        if awb:
            query = query.where(Shipment.awb == awb)
        async with session_factory(self.db)() as session:
            return list(await session.scalars(query))

    async def started_awbs(self) -> set[str]:
        query = (
            select(Shipment.awb)
            .join(Conversation, Conversation.shipment_id == Shipment.id)
            .where(Conversation.tenant_id == self.tenant_id)
        )
        async with session_factory(self.db)() as session:
            return set(await session.scalars(query))

    async def messages(self, conversation_id: str) -> list[Message]:
        query = (
            select(Message).where(Message.conversation_id == conversation_id).order_by(Message.seq)
        )
        async with session_factory(self.db)() as session:
            return list(await session.scalars(query))

    async def said_by_bot(self, conversation_id: str) -> Sequence[str]:
        found = await self.messages(conversation_id)
        return [message.template_key or "" for message in found if message.author == "bot"]


@asynccontextmanager
async def open_office(
    db: AsyncEngine, url: str, *, real_time: bool = False, **options: Any
) -> AsyncIterator[Office]:
    """`options` go to the shop's one shipment, which has just failed."""
    opened_at = datetime.now(UTC) - timedelta(seconds=1)
    async with db.begin() as connection:
        # The worker serves every tenant, so what other tests left behind must not count.
        await connection.execute(text("UPDATE tenants SET kind = 'evaluation'"))
        await connection.execute(
            text("UPDATE conversations SET closed_at = now() WHERE closed_at IS NULL")
        )
    async with open_shop(db, url, real_time=real_time, **options) as shop:
        now = shop.engine.couriers.times.clock.now()
        async with session_factory(db).begin() as session:
            tenant = Tenant(
                kind="demo",
                name="demo",
                opt_out_scope="shipment",
                created_at=now - timedelta(days=2),
            )
            session.add(tenant)
            await session.flush()
            tenant_id = tenant.id
        office = Office(shop, db, tenant_id, None, opened_at)  # type: ignore[arg-type]
        office.new_worker()

        async def count(request: httpx.Request) -> None:
            office.calls.append(office.now)

        shop.api.state.http.event_hooks = {"request": [count], "response": []}
        yield office
