"""Shared by the engine tests: the real API on one side, the simulated courier on the other.

`shop.done` is the courier's own record, so it says what really happened, whatever we claim.
"""

import uuid
from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from typing import Any

import httpx
from fastapi import FastAPI
from pydantic import SecretStr
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncEngine

from integration.outbox_support import Road, forget_other_tests
from integration.support import STAGE, FakeTime, new_login
from secondknock.api.app import create_app as create_api
from secondknock.clock import SystemClock
from secondknock.config import Settings
from secondknock.contracts import Language, TemplateRef, Tone
from secondknock.conversation.couriers import Couriers, Times
from secondknock.conversation.engine import Engine
from secondknock.db.engine import session_factory
from secondknock.db.models import (
    Channel,
    Conversation,
    Message,
    NdrSource,
    OutboxWrite,
    Shipment,
    Tenant,
    TimelineEvent,
    User,
)
from secondknock.replies.render import render_message
from secondknock.understanding.llm import LlmProvider, NoProvider
from secondknock.voice.calls import Voice
from secondknock.voice.recogniser import Recogniser
from tms_simulator.app import SimulatorApp, create_app
from tms_simulator.faults import FaultPicker, FaultPlan

START = "/api/eval/conversations"
TOMORROW = {"date": "2026-12-22", "slot": "evening"}
BOOK_TOMORROW = ("reattempt", TOMORROW)
ADDRESS_TEXT = "Flat 12, Example Heights, MG Road, near City Mall, pincode 400021"
NEW_ADDRESS = {
    "line1": "Flat 12, Example Heights, MG Road",
    "landmark": "City Mall",
    "pincode": "400021",
}


def said(
    *refs: str | tuple[str, dict[str, str]],
    language: Language = Language.EN,
    tone: Tone = "neutral",
) -> str:
    """The approved text for these replies, sent as one message."""
    found = [TemplateRef(ref) if isinstance(ref, str) else TemplateRef(*ref) for ref in refs]
    return render_message(found, language, tone)


# The line above our first message, and the one when there is nothing left to pay or to ask.
ABOUT = ("title_brand_cash", {"brand": "Test Brand", "amount": "499"})
ABOUT_SETTLED = ("title_brand", {"brand": "Test Brand"})
BOOKED = said(("done_reattempt", TOMORROW))
RECEIVED = said("received")
STOPPED = said("opted_out")


@dataclass
class Shop:
    api: FastAPI
    browser: httpx.AsyncClient
    tms: SimulatorApp
    road: Road
    time: FakeTime | None
    db: AsyncEngine
    settings: Settings
    api_key: str
    awb: str
    provider: LlmProvider = field(default_factory=NoProvider)
    # Without one, there are no voice calls.
    recogniser: Recogniser | None = None

    @property
    def engine(self) -> Engine:
        engine: Engine = self.api.state.conversations
        return engine

    def restart(self) -> None:
        """A new process: nothing that was only in memory is left."""
        times = Times()
        if self.time:
            time = self.time
            times = Times(time.clock, time.read_time, time.timer, time.sleep)
        couriers = Couriers(self.settings, self.api.state.engine, self.api.state.http, times)
        self.api.state.conversations = Engine(self.api.state.engine, couriers, self.provider)
        self.api.state.voice = Voice(self.api.state.engine, self.engine, self.recogniser)

    def faults(self, plan: FaultPlan | None = None) -> None:
        self.tms._faults = plan or FaultPlan()
        self.tms._picker = FaultPicker(self.tms._faults)

    def new_shipment(self, **options: Any) -> str:
        return self.tms.seed_shipment(self.api_key, **options)

    # --- what a grader does ---------------------------------------------------------------

    async def post_start(self, awb: str | None = None) -> httpx.Response:
        body = {"awb": awb or self.awb, "tms_api_key": self.api_key}
        return await self.browser.post(START, json=body)

    async def start(self, awb: str | None = None) -> str:
        answer = await self.post_start(awb)
        assert answer.status_code == 200, answer.text
        conversation_id: str = answer.json()["conversation_id"]
        return conversation_id

    async def say(self, conversation_id: str, words: str) -> list[str]:
        answer = await self.browser.post(
            f"{START}/{conversation_id}/messages", json={"text": words}
        )
        assert answer.status_code == 200, answer.text
        assert set(answer.json()) == {"messages"}
        return [message["text"] for message in answer.json()["messages"]]

    # --- what really happened ---------------------------------------------------------------

    @property
    def done(self) -> list[tuple[str, Any]]:
        return self.done_for(self.awb)

    def done_for(self, awb: str) -> list[tuple[str, Any]]:
        return [(e.operation.value, e.payload) for e in self.tms.effects(awb)]

    async def bot_texts(self, conversation_id: str) -> list[str]:
        """Everything we ever said, without the opening."""
        query = (
            select(Message.text)
            .where(Message.conversation_id == conversation_id, Message.author == "bot")
            .order_by(Message.seq)
        )
        async with session_factory(self.db)() as session:
            return list(await session.scalars(query))[1:]

    async def row(self, conversation_id: str) -> Conversation:
        async with session_factory(self.db)() as session:
            return await session.get_one(Conversation, conversation_id)

    async def shipment(self, conversation_id: str) -> Shipment:
        row = await self.row(conversation_id)
        async with session_factory(self.db)() as session:
            return await session.get_one(Shipment, row.shipment_id)

    async def events(self, conversation_id: str) -> list[TimelineEvent]:
        query = (
            select(TimelineEvent)
            .where(TimelineEvent.conversation_id == conversation_id)
            .order_by(TimelineEvent.seq)
        )
        async with session_factory(self.db)() as session:
            return list(await session.scalars(query))

    async def count(self, model: type[Any], *where: Any) -> int:
        async with session_factory(self.db)() as session:
            query = select(func.count()).select_from(model).where(*where)
            return await session.scalar(query) or 0

    async def count_open(self, conversation_id: str) -> int:
        """Writes that can still reach the courier."""
        mine = OutboxWrite.conversation_id == conversation_id
        return await self.count(OutboxWrite, mine, OutboxWrite.finished_at.is_(None))

    # --- time, the worker and people --------------------------------------------------------

    async def worker(self, passes: int = 1) -> None:
        """What part C will do, some minutes later each time."""
        assert self.time
        for _ in range(passes):
            self.time.clock.advance(301)
            async for report in self.engine.outbox.recover(self.engine.background_client):
                await self.engine.apply(report)

    async def our_tenant(self, scope: str = "person") -> uuid.UUID:
        """A pilot tenant that uses our own courier key."""
        async with session_factory(self.db).begin() as session:
            tenant = Tenant(id=uuid.uuid4(), kind="pilot", opt_out_scope=scope)
            session.add(tenant)
            return tenant.id

    async def open_chat(self, tenant_id: uuid.UUID, awb: str | None = None) -> str:
        client = await self.engine.couriers.client_for(tenant_id)
        assert client
        event = await client.get_ndr(awb or self.awb)
        started = await self.engine.start(
            tenant_id, event, channel=Channel.WEB_CHAT, source=NdrSource.POLL
        )
        return started.conversation_id

    async def chat(self, conversation_id: str, words: str, key: str | None = None) -> list[str]:
        key = key or uuid.uuid4().hex
        return list(
            await self.engine.receive(
                conversation_id, words, channel=Channel.WEB_CHAT, client_message_id=key
            )
        )

    async def add_user(self, tenant_id: uuid.UUID) -> uuid.UUID:
        async with session_factory(self.db).begin() as session:
            user = User(
                id=uuid.uuid4(),
                tenant_id=tenant_id,
                login=new_login(),
                password_hash="-",
                role="agent",
            )
            session.add(user)
            return user.id


@asynccontextmanager
async def open_shop(
    db: AsyncEngine,
    url: str,
    plan: FaultPlan | None = None,
    *,
    provider: LlmProvider | None = None,
    real_time: bool = False,
    **shipment: Any,
) -> AsyncIterator[Shop]:
    await forget_other_tests(db)
    time = None if real_time else FakeTime()
    tms = create_app(plan or FaultPlan(), time.clock if time else SystemClock())
    api_key = tms.new_key()
    awb = tms.seed_shipment(api_key, **shipment)
    road = Road(tms, time.clock if time else None)
    STAGE.app = road
    settings = Settings(
        database_url=SecretStr(url),
        # A new secret for each test gives each test its own tenant and its own rate limit.
        secret_key=SecretStr(uuid.uuid4().hex),
        tms_base_url=STAGE.url,
        tms_api_key=SecretStr(api_key),
        eval_enabled=True,
    )
    api = create_api(settings)
    transport = httpx.ASGITransport(api, raise_app_exceptions=False)
    async with (
        api.router.lifespan_context(api),
        httpx.AsyncClient(transport=transport, base_url="http://api.test") as browser,
    ):
        shop = Shop(api, browser, tms, road, time, db, settings, api_key, awb)
        shop.provider = provider or NoProvider()
        shop.restart()
        yield shop


async def dump(db: AsyncEngine) -> str:
    """Every row of every table as text."""
    async with db.connect() as connection:
        tables = await connection.scalars(
            text("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")
        )
        rows: Sequence[Any] = []
        for table in tables.all():
            found = await connection.scalars(text(f"SELECT t::text FROM {table} t"))  # noqa: S608
            rows = [*rows, *found.all()]
    return "\n".join(rows)
