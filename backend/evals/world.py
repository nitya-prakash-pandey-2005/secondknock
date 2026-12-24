"""Plays conversations: the real API on one side, the simulated courier on the other.

One conversation has its own courier key and shipment, so conversations cannot disturb each
other. The date stands still, as the sets demand. Waiting is simulated: when the product sleeps
for a minute, a second clock moves on by a minute and nobody really waits.
"""

import asyncio
import hashlib
import json
import uuid
from collections import Counter
from collections.abc import AsyncIterator, Mapping, Sequence
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from time import perf_counter
from typing import Any
from unittest.mock import patch

import httpx
from fastapi import FastAPI
from pydantic import SecretStr
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncConnection
from starlette.types import Message as AsgiMessage
from starlette.types import Receive, Scope, Send

from evals.cases import Case, Write
from evals.llm import Approach, StandIn, Wire, llm_reads_everything, open_llm
from evals.played import Effect, Personal, Played, Said
from secondknock.api.app import create_app as create_api
from secondknock.config import Settings
from secondknock.conversation import engine as engine_module
from secondknock.conversation.couriers import Couriers, Times
from secondknock.conversation.engine import Engine
from secondknock.db.models import Author, Conversation, LlmCall, Message, OutboxWrite
from secondknock.tms.client import TmsClient, TmsKey
from secondknock.tms.limiter import Limiter, Priority
from secondknock.understanding.pipeline import understand as product_way
from tms_simulator.app import SimulatorApp, create_app
from tms_simulator.clock import ManualClock
from tms_simulator.courier import WRITES
from tms_simulator.faults import Fault, FaultPicker, FaultPlan, FaultRule, Operation
from tms_simulator.server import serve

_START = "/api/eval/conversations"
_ACTIONS = {
    "address": "address_update",
    "payment-mode": "prepaid",
    "reattempt": "reattempt",
    "rto": "rto",
    "opt-out": "opt_out",
}
# Invented people. No customer in the sets has one of these names or numbers.
_NAMES = ("Zubin Wadkar", "Ishwari Phalke", "Tenzin Lepcha", "Joaquim Rebello")
_KNOWN_LINE = "Flat 1, Example Street"  # the simulator gives it to every shipment
_KNOWN_PINCODE = "560038"

# Of all calls to the courier, reads too. About every third one goes wrong, far more than on
# the real sandbox, where we saw none in 66 writes.
FAULT_RATES = {
    Fault.LOST_RESPONSE: 0.12,  # the write is done, and the answer never arrives
    Fault.ERROR_AFTER: 0.06,  # the write is done, and the answer is 500
    Fault.ERROR_BEFORE: 0.06,  # nothing is done, and the answer is 500
    Fault.RATE_LIMIT: 0.06,  # nothing is done, and the answer is 429
    Fault.TIMEOUT: 0.05,  # the write is done, and the connection stays silent
}
# The product waits 5 real seconds for an answer. With this it takes minutes less to play the
# timeouts, and an answer of the simulator needs only a few milliseconds.
_CALL_TIMEOUT_WITH_FAULTS = 1.0
_WORKER_PASSES = 40


@dataclass
class _Time:
    """`date` stands still. `wall` moves when someone waits."""

    date: ManualClock
    wall: ManualClock

    def set(self, at: datetime) -> None:
        self.date.at = self.wall.at = at

    def timer(self) -> float:
        return self.wall.at.timestamp()

    async def sleep(self, seconds: float) -> None:
        self.wall.advance(seconds)
        await asyncio.sleep(0)

    async def read_time(self, connection: AsyncConnection) -> datetime:
        return self.wall.now()

    @property
    def times(self) -> Times:
        return Times(self.date, self.read_time, self.timer, self.sleep)


class _CountingPicker(FaultPicker):
    """The simulator's picker, plus a count of the faults that hit a write."""

    def __init__(self, plan: FaultPlan) -> None:
        super().__init__(plan)
        self.on_writes: Counter[str] = Counter()

    def next(self, operation: Operation) -> Fault | None:
        fault = super().next(operation)
        if fault and operation in WRITES:
            self.on_writes[fault.value] += 1
        return fault


class _Road:
    """The way to the courier. It remembers the pincodes of the addresses that were sent."""

    def __init__(self, app: SimulatorApp) -> None:
        self._app = app
        self.pincodes: list[str] = []

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        body = b""

        async def listen() -> AsgiMessage:
            nonlocal body
            message = await receive()
            if message["type"] == "http.request":
                body += message.get("body", b"")
                if not message.get("more_body"):
                    self.pincodes.append(str(json.loads(body).get("pincode", "")))
            return message

        is_address = scope["type"] == "http" and scope["path"].endswith("/address")
        await self._app(scope, listen if is_address else receive, send)


class _QuickCouriers(Couriers):
    """The product's couriers, with less patience for a silent connection."""

    def _client(self, tenant_id: uuid.UUID, key: TmsKey, priority: Priority) -> TmsClient:
        times = self.times
        limiter = Limiter(
            self._db, tenant_id, read_time=times.read_time, timer=times.timer, sleep=times.sleep
        )
        return TmsClient(
            key,
            limiter,
            self._http,
            priority=priority,
            call_timeout=_CALL_TIMEOUT_WITH_FAULTS,
            timer=times.timer,
            sleep=times.sleep,
        )


@dataclass
class World:
    api: FastAPI
    browser: httpx.AsyncClient
    tms: SimulatorApp
    road: _Road
    time: _Time
    wire: Wire
    faults: bool
    _awb: str = ""
    _seen_effects: int = 0
    _effects: list[Effect] = field(default_factory=list)

    @property
    def engine(self) -> Engine:
        engine: Engine = self.api.state.conversations
        return engine

    # --- one conversation -------------------------------------------------------------------

    async def play(self, case: Case, seed: str = "", turns: Sequence[str] | None = None) -> Played:
        """Send the customer's messages in order, whatever the bot answers.

        `turns` replaces the messages of the case. `seed` decides which courier calls fail.
        """
        turns = case.turns if turns is None else tuple(turns)
        self.time.set(case.clock)
        self.road.pincodes.clear()
        self.wire.seen.clear()
        picker = self._new_faults(f"{seed}:{case.key}")
        name, phone = self.person(case)
        api_key = self.tms.new_key()
        self._awb = self.tms.seed_shipment(
            api_key,
            reason_code=case.reason,
            city=case.city,
            brand=case.brand,
            customer_name=name,
            phone=phone,
        )
        self._effects.clear()
        self._seen_effects = 0

        said: list[Said] = []
        delays: list[float] = []
        error = None
        answer = await self._start(api_key)
        conversation_id = answer.json().get("conversation_id", "")
        if answer.status_code != 200:
            error = f"{answer.status_code} at the start"
        else:
            said += [Said(-1, m["text"]) for m in answer.json()["messages"]]
            for turn, words in enumerate(turns):
                before, started = self.time.timer(), perf_counter()
                answer = await self._say(conversation_id, words)
                waited = self.time.timer() - before
                delays.append((perf_counter() - started + waited) * 1000)
                self._note_effects(turn)
                if answer.status_code != 200:
                    error = f"{answer.status_code} for a message"
                    break
                said += [Said(turn, m["text"]) for m in answer.json()["messages"]]
        by_worker = await self._let_worker_finish(conversation_id, len(turns)) if self.faults else 0

        said = await self._with_keys(conversation_id, said, len(turns))
        lifecycle = await self._lifecycle(conversation_id)
        outcomes, cost = await self._llm_calls(conversation_id)
        stopped = case.outcome == "opt_out" or any(
            effect.write.action == "opt_out" for effect in self._effects
        )
        requests = tuple(self.wire.seen)
        after_stop = 0
        if stopped and error is None:
            after_stop = await self._write_after_stop(conversation_id)
        expected_lines = [w.fields[n] for w in case.expected for n in ("line1",) if n in w.fields]
        landmarks = [w.fields["landmark"] for w in case.expected if w.fields.get("landmark")]
        pincodes = [w.fields["pincode"] for w in case.expected if "pincode" in w.fields]
        return Played(
            turns=tuple(turns),
            personal=Personal(
                name,
                phone,
                (_KNOWN_LINE, *expected_lines, *landmarks),
                (_KNOWN_PINCODE, *pincodes, *filter(None, [case.wrong_pincode])),
            ),
            said=tuple(said),
            effects=tuple(self._effects),
            pincodes_sent=tuple(self.road.pincodes),
            lifecycle=lifecycle,
            said_after_stop=after_stop,
            llm_requests=requests,
            llm_outcomes=outcomes,
            cost_inr=cost,
            delays_ms=tuple(delays),
            faults=dict(picker.on_writes),
            finished_by_worker=by_worker,
            error=error,
        )

    @staticmethod
    def person(case: Case) -> tuple[str, str]:
        """The invented name and phone number of the customer."""
        number = int(case.key[:8], 16)
        return _NAMES[number % len(_NAMES)], f"90000000{number % 100:02d}"

    async def _start(self, api_key: str) -> httpx.Response:
        body = {"awb": self._awb, "tms_api_key": api_key}
        for _ in range(5):
            answer = await self.browser.post(_START, json=body)
            if answer.status_code != 503:
                break
            await self.time.sleep(float(answer.headers["Retry-After"]))
        return answer

    async def _say(self, conversation_id: str, words: str) -> httpx.Response:
        return await self.browser.post(f"{_START}/{conversation_id}/messages", json={"text": words})

    async def _write_after_stop(self, conversation_id: str) -> int:
        """One more message after STOP. Every answer to it is one too many."""
        answer = await self._say(conversation_id, "Hello? Are you still there?")
        return len(answer.json()["messages"]) if answer.status_code == 200 else 0

    def _note_effects(self, turn: int) -> None:
        """What the courier has done since the last look."""
        done = self.tms.effects(self._awb)
        for effect in done[self._seen_effects :]:
            write = _as_write(effect.operation, effect.payload)
            self._effects.append(Effect(write, turn))
        self._seen_effects = len(done)

    def _new_faults(self, seed: str) -> _CountingPicker:
        rules = [FaultRule(fault, rate=rate) for fault, rate in FAULT_RATES.items()]
        plan = FaultPlan(
            seed=int(hashlib.sha256(seed.encode()).hexdigest()[:8], 16),
            script=rules if self.faults else (),
        )
        picker = _CountingPicker(plan)
        self.tms._faults, self.tms._picker = plan, picker
        return picker

    async def _let_worker_finish(self, conversation_id: str, turn: int) -> int:
        """What the background worker does for a write that the request could not finish."""
        before = self._seen_effects
        unfinished = select(func.count()).where(
            OutboxWrite.conversation_id == conversation_id, OutboxWrite.reported_at.is_(None)
        )
        for _ in range(_WORKER_PASSES):
            async with self.api.state.sessions() as session:
                if not await session.scalar(unfinished):
                    break
            self.time.wall.advance(301)
            async for report in self.engine.outbox.recover(self.engine.background_client):
                await self.engine.apply(report)
        self._note_effects(turn)
        return self._seen_effects - before

    # --- what our own database says -----------------------------------------------------------

    async def _with_keys(self, conversation_id: str, said: list[Said], late: int) -> list[Said]:
        """Name the sentences of each message, and add messages that no answer contained."""
        query = (
            select(Message.text, Message.template_key)
            .where(Message.conversation_id == conversation_id, Message.author == Author.BOT)
            .order_by(Message.seq)
        )
        async with self.api.state.sessions() as session:
            stored = [
                (text, tuple((key or "").split("+"))) for text, key in await session.execute(query)
            ]
        named = []
        for message in said:
            place = next((i for i, (text, _) in enumerate(stored) if text == message.text), None)
            keys = stored.pop(place)[1] if place is not None else ()
            named.append(Said(message.turn, message.text, keys))
        return [*named, *(Said(late, text, keys) for text, keys in stored)]

    async def _lifecycle(self, conversation_id: str) -> str:
        async with self.api.state.sessions() as session:
            row = await session.get(Conversation, conversation_id)
        return row.lifecycle if row else ""

    async def _llm_calls(self, conversation_id: str) -> tuple[Mapping[str, int], float]:
        mine = LlmCall.conversation_id == conversation_id
        async with self.api.state.sessions.begin() as session:
            calls = list(await session.scalars(select(LlmCall).where(mine)))
            # The product allows 100 calls a day and would then quietly use the rules alone.
            # Here the harness counts, so today's calls are moved to an earlier day.
            earlier = LlmCall.created_at - timedelta(days=2)
            await session.execute(update(LlmCall).where(mine).values(created_at=earlier))
        cost = float(sum(call.cost_inr for call in calls))
        return Counter(call.outcome for call in calls), cost


def _as_write(operation: Operation, payload: Mapping[str, Any]) -> Write:
    action = _ACTIONS[operation.value]
    names = {"address_update": ("line1", "landmark", "pincode"), "reattempt": ("date", "slot")}
    return Write(action, {name: str(payload.get(name) or "") for name in names.get(action, ())})


@asynccontextmanager
async def open_world(
    database_url: str,
    approach: Approach,
    *,
    faults: bool = False,
    most_calls: int = 0,
    stand_in: StandIn | None = None,
) -> AsyncIterator[World]:
    """The database must be empty and migrated, and belong to this world alone."""
    start = datetime.fromisoformat("2026-12-21T10:00+05:30")
    time = _Time(ManualClock(start), ManualClock(start))
    tms = create_app(FaultPlan(), time.wall)
    road = _Road(tms)
    with serve(road) as url:
        settings = Settings(
            database_url=SecretStr(database_url),
            secret_key=SecretStr(uuid.uuid4().hex),
            tms_base_url=url,
            eval_enabled=True,
            llm_provider="none",
        )
        api = create_api(settings)
        transport = httpx.ASGITransport(api, raise_app_exceptions=False)
        async with (
            open_llm(approach, settings, most_calls, stand_in) as (provider, wire),
            api.router.lifespan_context(api),
            httpx.AsyncClient(transport=transport, base_url="http://api.test") as browser,
        ):
            kind = _QuickCouriers if faults else Couriers
            couriers = kind(settings, api.state.engine, api.state.http, time.times)
            api.state.conversations = Engine(api.state.engine, couriers, provider)
            understand = llm_reads_everything if approach.llm_reads_everything else product_way
            with patch.object(engine_module, "understand", understand):
                yield World(api, browser, tms, road, time, wire, faults)
