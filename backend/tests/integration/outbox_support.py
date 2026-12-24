"""Shared by the outbox tests: one shipment with a conversation, and a courier we can watch.

`app.effects` is the judge of truth. JudgedOutbox asks it at the end of every round, so each
test also proves that nothing is called settled or refused wrongly.
"""

import asyncio
import json
import uuid
from collections.abc import AsyncIterator, Callable, Sequence
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncEngine
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from integration.support import MONDAY, PAYLOADS, STAGE, Courier, courier
from secondknock.contracts import WriteIntent, WriteOp
from secondknock.db.engine import session_factory
from secondknock.db.models import Conversation, OutboxWrite, Shipment, Tenant, TimelineEvent
from secondknock.outbox.store import (
    Claim,
    Delay,
    Drop,
    Outcome,
    Refuse,
    Result,
    Settle,
    TakenBack,
)
from secondknock.outbox.writer import Outbox
from secondknock.tms import port
from secondknock.tms.client import TmsClient
from tms_simulator.app import SimulatorApp
from tms_simulator.clock import ManualClock
from tms_simulator.courier import Effect
from tms_simulator.faults import Fault, FaultPlan, FaultRule, Operation

WRITES = {op: WriteIntent(op, payload) for op, payload in PAYLOADS.items()}
ADDRESS = WRITES[WriteOp.ADDRESS]
PREPAID = WRITES[WriteOp.PREPAID]
MORNING = WRITES[WriteOp.REATTEMPT]
EVENING = WriteIntent(WriteOp.REATTEMPT, {"date": "2026-12-22", "slot": "evening"})
RTO = WRITES[WriteOp.RTO]
STOP = WRITES[WriteOp.OPT_OUT]
BAD_ADDRESS = WriteIntent(WriteOp.ADDRESS, {"line1": "Flat 5, Test Street", "pincode": "999999"})
SUNDAY = WriteIntent(WriteOp.REATTEMPT, {"date": "2026-12-27", "slot": "morning"})

# The courier client gives up after five attempts, so this fills one round.
ROUND = range(1, 6)

type Change = Callable[[str, dict[str, Any]], dict[str, Any]]


def failing(fault: Fault, calls: Sequence[int], operation: Operation | None = None) -> FaultPlan:
    rules = [FaultRule(fault, operation, nth=call) for call in calls]
    return FaultPlan(script=rules, slow_seconds=0.02)


def always(fault: Fault, *operations: Operation) -> FaultPlan:
    rules = [FaultRule(fault, operation) for operation in operations]
    return FaultPlan(script=rules or [FaultRule(fault)])


class Killed(BaseException):
    """The process dies here. No `except Exception` in our code may notice it."""


@dataclass(frozen=True)
class Seen:
    method: str
    path: str
    key: str | None
    body: bytes


class Road:
    """The way to the courier. Each request takes 10 ms, as real ones do, and is remembered."""

    def __init__(self, app: ASGIApp, clock: ManualClock | None) -> None:
        self._app = app
        self._clock = clock
        self.seen: list[Seen] = []
        # Changes the JSON of a good answer: a courier whose records are wrong.
        self.change: Change | None = None

    @property
    def writes(self) -> list[Seen]:
        return [seen for seen in self.seen if seen.method == "POST"]

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if self._clock:
            self._clock.advance(0.01)
        body = b""

        async def listen() -> Message:
            nonlocal body
            message = await receive()
            if message["type"] == "http.request":
                body += message.get("body", b"")
                if not message.get("more_body"):
                    headers = dict(scope["headers"])
                    key = headers.get(b"idempotency-key", b"").decode() or None
                    self.seen.append(Seen(scope["method"], scope["path"], key, body))
            return message

        if scope["method"] == "GET":
            self.seen.append(Seen("GET", scope["path"], None, b""))
            listen_or_not = receive
        else:
            listen_or_not = listen
        await self._app(scope, listen_or_not, self._changed(scope, send) if self.change else send)

    def _changed(self, scope: Scope, send: Send) -> Send:
        start: Message = {}

        async def answer(message: Message) -> None:
            nonlocal start
            if message["type"] == "http.response.start":
                start = message
                return
            body = message["body"]
            if start["status"] == 200 and self.change:
                body = json.dumps(self.change(scope["method"], json.loads(body))).encode()
            headers = [pair for pair in start["headers"] if pair[0] != b"content-length"]
            headers.append((b"content-length", str(len(body)).encode()))
            await send({**start, "headers": headers})
            await send({**message, "body": body})

        return answer


@dataclass
class Judge:
    """Compares what a round claims with what the courier did.

    It keeps a list, because `recover` survives any error, also one from here.
    """

    app: SimulatorApp
    wrong: list[str] = field(default_factory=list)
    sending: set[str] = field(default_factory=set)

    def start(self, awb: str) -> None:
        if awb in self.sending:
            self.wrong.append("two processes were sending for one shipment")
        self.sending.add(awb)

    def check(self, awb: str, claim: Claim, outcome: Outcome) -> None:
        try:
            effects = self.app.effects(awb)
        except KeyError:
            effects = []
        same_op = [effect for effect in effects if effect.operation.value == claim.write.op.value]
        mine = [effect for effect in effects if effect.idempotency_key == str(claim.key)]
        if isinstance(outcome, Settle) and claim.may_be_done and not mine:
            # Nothing was sent, because an earlier decision had done the same.
            if not same_op or same_op[-1].payload != claim.write.payload:
                self.wrong.append(f"{claim.write.op} settled, but nobody has done it")
        elif isinstance(outcome, Settle):
            if len(mine) != 1 or mine[0].payload != claim.write.payload:
                self.wrong.append(f"{claim.write.op} settled with {len(mine)} effects")
            elif same_op[-1] != mine[0]:
                self.wrong.append(f"{claim.write.op} settled, but the courier has something newer")
        if isinstance(outcome, Refuse | Delay | Drop) and mine:
            self.wrong.append(f"{claim.write.op} was done, and we say it was not")


class JudgedOutbox(Outbox):
    """The real outbox, plus a judge at the end of each round, and accidents on demand."""

    judge: Judge
    kill_before_send = 0  # counts down: 1 means the next round
    kill_after_send = 0
    # Set `reached` and wait for `go_on` between the courier's answer and saving it.
    pause: tuple[asyncio.Event, asyncio.Event] | None = None
    overrule: Outcome | None = None

    async def _send(
        self, awb: str, claim: Claim, client: port.Courier | None, end: float
    ) -> Outcome:
        self.kill_before_send -= 1
        self.kill_after_send -= 1
        if self.kill_before_send == 0:
            raise Killed
        self.judge.start(awb)
        try:
            outcome = await super()._send(awb, claim, client, end)
        finally:
            self.judge.sending.discard(awb)
        self.judge.check(awb, claim, outcome)
        if self.kill_after_send == 0:
            raise Killed
        if self.pause:
            reached, go_on = self.pause
            reached.set()
            await go_on.wait()
        return self.overrule or outcome


@dataclass
class Desk:
    tms: Courier
    road: Road
    outbox: JudgedOutbox
    engine: AsyncEngine
    tenant_id: uuid.UUID
    shipment_id: uuid.UUID
    conversation_id: str
    told: list[uuid.UUID] = field(default_factory=list)

    async def confirm(self, *writes: WriteIntent, conversation_id: str | None = None) -> uuid.UUID:
        """One decision, saved as the engine would."""
        async with session_factory(self.engine).begin() as session:
            return await self.outbox.enqueue(
                session, conversation_id or self.conversation_id, self.shipment_id, writes
            )

    async def withdraw(self, *ops: WriteOp) -> list[TakenBack]:
        """The customer changes their mind, saved as the engine would."""
        async with session_factory(self.engine).begin() as session:
            return await self.outbox.withdraw(session, self.conversation_id, self.shipment_id, ops)

    async def drain(
        self, seconds: float = 70, outbox: Outbox | None = None, conversation_id: str | None = None
    ) -> tuple[Result, ...]:
        deadline = self.tms.time.timer() + seconds
        outbox = outbox or self.outbox
        return await outbox.drain(
            conversation_id or self.conversation_id, self.tms.client, deadline
        )

    async def client_for(self, tenant_id: uuid.UUID) -> TmsClient | None:
        assert tenant_id == self.tenant_id
        return self.tms.client

    async def recover(self) -> list[Result]:
        return [report.result async for report in self.outbox.recover(self.client_for)]

    async def recover_until_done(self) -> list[Result]:
        """The worker's loop, over a few hours."""
        for _ in range(40):
            self.wait(301)
            if results := await self.recover():
                return results
        raise AssertionError("the worker never finished")

    async def tell(self, decision_id: uuid.UUID) -> bool:
        """What the engine does with a final result, without the message."""
        async with session_factory(self.engine).begin() as session:
            first = await self.outbox.mark_reported(session, self.tenant_id, decision_id)
        if first:
            self.told.append(decision_id)
        return first

    async def add_conversation(self) -> str:
        async with session_factory(self.engine).begin() as session:
            return await _add_conversation(session, self.tenant_id, self.shipment_id)

    def second_outbox(self) -> JudgedOutbox:
        return judged_outbox(self.tms, self.engine, self.outbox.judge)

    def wait(self, seconds: float) -> None:
        self.tms.time.clock.advance(seconds)

    def forget_keys(self) -> None:
        """The courier no longer knows our idempotency keys."""
        for tenant in self.tms.app._tenants.values():
            tenant.responses.clear()

    def stop_elsewhere(self) -> None:
        """They told the courier to stop. Much later: it refuses every write but an opt-out,
        and no longer knows our keys."""
        self.forget_keys()
        for tenant in self.tms.app._tenants.values():
            tenant.shipments[self.tms.awb].opted_out = True

    def close_account(self) -> None:
        """From now on every call gets 401."""
        self.tms.app._tenants.clear()

    @property
    def effects(self) -> list[Effect]:
        return self.tms.app.effects(self.tms.awb)

    @property
    def done(self) -> list[tuple[str, Any]]:
        return [(effect.operation.value, effect.payload) for effect in self.effects]

    async def rows(self) -> list[OutboxWrite]:
        query = (
            select(OutboxWrite)
            .where(OutboxWrite.tenant_id == self.tenant_id)
            .order_by(OutboxWrite.seq)
        )
        async with session_factory(self.engine)() as session:
            return list(await session.scalars(query))

    async def states(self) -> list[str]:
        return [row.state for row in await self.rows()]

    async def events(self) -> list[TimelineEvent]:
        query = (
            select(TimelineEvent)
            .where(TimelineEvent.tenant_id == self.tenant_id)
            .order_by(TimelineEvent.seq)
        )
        async with session_factory(self.engine)() as session:
            return list(await session.scalars(query))

    async def story(self) -> list[tuple[str, str]]:
        return [(event.data["op"], event.kind) for event in await self.events()]


def wanted(*writes: WriteIntent) -> list[tuple[str, Any]]:
    return [(write.op.value, write.payload) for write in writes]


def judged_outbox(tms: Courier, engine: AsyncEngine, judge: Judge) -> JudgedOutbox:
    time = tms.time
    outbox = JudgedOutbox(engine, read_time=time.read_time, timer=time.timer, sleep=time.sleep)
    outbox.judge = judge
    return outbox


async def _add_conversation(session: Any, tenant_id: uuid.UUID, shipment_id: uuid.UUID) -> str:
    conversation = Conversation(
        tenant_id=tenant_id,
        shipment_id=shipment_id,
        channel="web_chat",
        lifecycle="writing",
        reason="OTHER",
        language="en",
        facts={},
    )
    session.add(conversation)
    await session.flush()
    return conversation.id


async def add_shipment(engine: AsyncEngine, awb: str) -> tuple[uuid.UUID, uuid.UUID, str]:
    """A tenant with one shipment and one conversation."""
    async with session_factory(engine).begin() as session:
        tenant = Tenant(id=uuid.uuid4(), kind="demo", opt_out_scope="shipment")
        session.add(tenant)
        await session.flush()
        shipment = Shipment(
            id=uuid.uuid4(), tenant_id=tenant.id, awb=awb, status="NDR", read_at=MONDAY
        )
        session.add(shipment)
        await session.flush()
        conversation_id = await _add_conversation(session, tenant.id, shipment.id)
        return tenant.id, shipment.id, conversation_id


async def forget_other_tests(engine: AsyncEngine) -> None:
    """`recover` serves every tenant, so rows that another test left behind must not count."""
    async with engine.begin() as connection:
        await connection.execute(
            text(
                "UPDATE outbox SET state = 'dropped', finished_at = now(), reported_at = now()"
                " WHERE reported_at IS NULL"
            )
        )


@asynccontextmanager
async def desk(
    engine: AsyncEngine, plan: FaultPlan | None = None, **options: Any
) -> AsyncIterator[Desk]:
    await forget_other_tests(engine)
    # Without chance in the pauses, a test knows which round a deadline cuts off.
    options = {"jitter": lambda: 1.0} | options
    async with courier(engine, plan, **options) as tms:
        road = Road(tms.app, tms.time.clock)
        STAGE.app = road
        ids = await add_shipment(engine, tms.awb)
        judge = Judge(tms.app)
        yield Desk(tms, road, judged_outbox(tms, engine, judge), engine, *ids)
        assert judge.wrong == []
