"""Shared by the integration tests: one clock for everyone, and a courier on a real port."""

import asyncio
import uuid
from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

import httpx
from pydantic import SecretStr
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine
from starlette.types import ASGIApp, Receive, Scope, Send

from secondknock.clock import IST
from secondknock.config import Settings
from secondknock.contracts import WriteOp
from secondknock.tms.client import TmsClient, TmsKey, open_http
from secondknock.tms.limiter import Limiter
from tms_simulator.app import SimulatorApp, create_app
from tms_simulator.clock import ManualClock
from tms_simulator.faults import FaultPlan

MONDAY = datetime(2026, 12, 21, 10, 0, tzinfo=IST)
PAYLOADS: Mapping[WriteOp, Mapping[str, str]] = {
    WriteOp.ADDRESS: {"line1": "Flat 5, Test Street", "landmark": "", "pincode": "400021"},
    WriteOp.PREPAID: {"mode": "prepaid"},
    WriteOp.REATTEMPT: {"date": "2026-12-22", "slot": "morning"},
    WriteOp.RTO: {"reason": "refused"},
    WriteOp.OPT_OUT: {},
}


def settings(base_url: str) -> Settings:
    return Settings(
        database_url=SecretStr("postgresql+asyncpg://unused"),
        secret_key=SecretStr("k" * 32),
        tms_base_url=base_url,
    )


class Stage:
    """One real port for the whole run, showing the app of the current test.

    Starting and stopping a server for each test would take most of the time.
    """

    app: ASGIApp
    url: str

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        await self.app(scope, receive, send)


STAGE = Stage()


def new_fingerprint() -> str:
    return uuid.uuid4().hex * 2


def new_login(role: str = "user") -> str:
    """Letters only: ten digits in a row are a phone number for the desk, and it hides them."""
    letters = str.maketrans("0123456789", "ghijklmnop")
    return f"{role}-{uuid.uuid4().hex.translate(letters)}"


@dataclass
class FakeTime:
    """Moves only when someone sleeps, so a minute of waiting takes no time."""

    clock: ManualClock = field(default_factory=lambda: ManualClock(MONDAY))
    slept: list[float] = field(default_factory=list)

    def timer(self) -> float:
        return self.clock.at.timestamp()

    async def sleep(self, seconds: float) -> None:
        self.slept.append(seconds)
        self.clock.advance(seconds)
        await asyncio.sleep(0)

    async def read_time(self, connection: AsyncConnection) -> datetime:
        return self.clock.now()

    def limiter(self, engine: AsyncEngine, tenant_id: uuid.UUID | None = None) -> Limiter:
        return Limiter(
            engine,
            tenant_id or uuid.uuid4(),
            read_time=self.read_time,
            timer=self.timer,
            sleep=self.sleep,
        )


@dataclass
class Caller:
    """A client, the clock it lives on, and every request it sent."""

    client: TmsClient
    time: FakeTime
    limiter: Limiter
    key: TmsKey
    sent: list[httpx.Request]


@dataclass
class Courier(Caller):
    app: SimulatorApp
    awb: str


@asynccontextmanager
async def calling(
    engine: AsyncEngine,
    app: ASGIApp | httpx.AsyncBaseTransport | str,
    *,
    api_key: str = "test-key",
    time: FakeTime | None = None,
    **options: Any,
) -> AsyncIterator[Caller]:
    """A client for an app on a real port, for a URL, or for a transport with scripted answers."""
    time = time or FakeTime()
    # A new secret for each test gives each test its own window in the limiter.
    key = TmsKey.create(api_key, SecretStr(uuid.uuid4().hex))
    limiter = time.limiter(engine)
    sent: list[httpx.Request] = []

    async def record(request: httpx.Request) -> None:
        sent.append(request)

    def build(http: httpx.AsyncClient) -> Caller:
        http.event_hooks = {"request": [record], "response": []}
        client = TmsClient(key, limiter, http, timer=time.timer, sleep=time.sleep, **options)
        return Caller(client, time, limiter, key, sent)

    if isinstance(app, httpx.AsyncBaseTransport):
        async with httpx.AsyncClient(base_url="http://tms.test", transport=app) as http:
            yield build(http)
    else:
        if not isinstance(app, str):
            STAGE.app = app
        url = app if isinstance(app, str) else STAGE.url
        async with open_http(settings(url)) as http:
            yield build(http)


@asynccontextmanager
async def courier(
    engine: AsyncEngine, plan: FaultPlan | None = None, **options: Any
) -> AsyncIterator[Courier]:
    """The simulator on a real port, sharing one clock with the client and the limiter."""
    time = FakeTime()
    app = create_app(plan or FaultPlan(), time.clock)
    api_key = app.new_key()
    awb = app.seed_shipment(api_key)
    options = {"call_timeout": 0.5} | options
    async with calling(engine, app, api_key=api_key, time=time, **options) as caller:
        yield Courier(**vars(caller), app=app, awb=awb)


type Step = Exception | httpx.Response


class Script(httpx.AsyncBaseTransport):
    """Answers with each step in turn, then repeats the last one."""

    def __init__(self, *steps: Step) -> None:
        self._steps = steps
        self.calls = 0

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        step = self._steps[min(self.calls, len(self._steps) - 1)]
        self.calls += 1
        if isinstance(step, Exception):
            raise step
        # A response can be read once, so each call gets a new, unread one.
        stream = httpx.ByteStream(step.content)
        return httpx.Response(step.status_code, headers=step.headers, stream=stream)
