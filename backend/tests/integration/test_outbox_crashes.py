"""Processes that die, are too slow, or work on the same decision at the same time."""

import asyncio
import os
import sys
import uuid
from asyncio.subprocess import PIPE, Process
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

from integration.outbox_support import (
    ADDRESS,
    BAD_ADDRESS,
    MORNING,
    PREPAID,
    ROUND,
    RTO,
    STOP,
    WRITES,
    Desk,
    Killed,
    Road,
    add_shipment,
    always,
    desk,
    failing,
    forget_other_tests,
    wanted,
)
from integration.support import STAGE, FakeTime, calling
from secondknock.clock import SystemClock
from secondknock.contracts import WriteOp
from secondknock.db.engine import create_engine, session_factory
from secondknock.outbox.store import (
    GRACE,
    MAX_ROUNDS,
    Delay,
    Doubt,
    Refuse,
    Refused,
    Settled,
    Store,
    Unresolved,
)
from secondknock.outbox.writer import CLAIM_MARGIN_SECONDS, ROUND_SECONDS, Outbox
from secondknock.tms.client import TmsClient
from secondknock.tms.errors import RejectCode
from secondknock.tms.limiter import Limiter, database_time
from tms_simulator.app import SimulatorApp, create_app
from tms_simulator.faults import Fault, FaultPlan, FaultRule

LONGEST_CLAIM = ROUND_SECONDS + CLAIM_MARGIN_SECONDS


# --- the process dies -------------------------------------------------------------------


@pytest.mark.parametrize("op", WriteOp)
async def test_killed_between_the_commit_and_the_call(engine: AsyncEngine, op: WriteOp) -> None:
    async with desk(engine) as shop:
        decision = await shop.confirm(WRITES[op])
        # The API gets a moment to do it itself.
        shop.wait(GRACE.total_seconds() - 1)
        assert await shop.recover() == []
        assert shop.road.seen == []
        shop.wait(2)
        assert await shop.recover() == [Settled(decision)]
        assert shop.done == wanted(WRITES[op])


@pytest.mark.parametrize("op", WriteOp)
@pytest.mark.parametrize("wrote", [False, True])
async def test_killed_during_the_call(engine: AsyncEngine, op: WriteOp, wrote: bool) -> None:
    async with desk(engine) as shop:
        shop.outbox.kill_after_send = int(wrote)
        shop.outbox.kill_before_send = int(not wrote)
        decision = await shop.confirm(WRITES[op])
        with pytest.raises(Killed):
            await shop.drain()
        assert len(shop.effects) == wrote
        [row] = await shop.rows()
        assert row.state == "in_flight"
        assert row.in_doubt_since

        # The claim still holds: for all we know, the process is alive.
        shop.wait(ROUND_SECONDS)
        assert await shop.recover() == []
        assert len(shop.road.seen) == wrote
        shop.wait(CLAIM_MARGIN_SECONDS)
        assert await shop.recover() == [Settled(decision)]
        assert shop.done == wanted(WRITES[op])
        assert len({(seen.key, seen.body) for seen in shop.road.writes}) == 1


async def test_a_refusal_after_a_crash_is_checked_with_a_read(engine: AsyncEngine) -> None:
    """The dead process may have written, so a refusal alone proves nothing."""
    async with desk(engine) as shop:
        shop.outbox.kill_after_send = 1
        decision = await shop.confirm(MORNING)
        with pytest.raises(Killed):
            await shop.drain()
        shop.forget_keys()
        shop.wait(2 * 86_400)
        assert await shop.recover() == [Settled(decision)]
        assert [seen.method for seen in shop.road.seen] == ["POST", "POST", "GET"]
        assert len(shop.effects) == 1


async def test_killed_in_every_round(engine: AsyncEngine) -> None:
    """A write that kills its process each time must still end with a person."""
    async with desk(engine) as shop:
        decision = await shop.confirm(MORNING, STOP)
        for _ in range(MAX_ROUNDS):
            shop.wait(LONGEST_CLAIM)
            shop.outbox.kill_after_send = 1
            with pytest.raises(Killed):
                await shop.recover()
        shop.wait(LONGEST_CLAIM)
        assert await shop.recover() == [Unresolved(decision, handed_over=True)]
        assert await shop.states() == ["handed_over", "settled"]
        assert shop.done == wanted(MORNING, STOP)


async def test_killed_between_saving_and_telling_the_customer(engine: AsyncEngine) -> None:
    async with desk(engine) as shop:
        good = await shop.confirm(MORNING)
        bad = await shop.confirm(BAD_ADDRESS)
        refused = Refused(bad, WriteOp.ADDRESS, RejectCode.NOT_SERVICEABLE)
        assert await shop.drain() == (Settled(good), refused)
        # The API is probably telling the customer right now.
        assert await shop.recover() == []
        shop.wait(GRACE.total_seconds())
        for _ in range(2):  # until somebody marks it
            assert await shop.recover() == [Settled(good), refused]
        assert await shop.tell(good)
        assert await shop.recover() == [refused]
        assert await shop.tell(bad)
        assert await shop.recover() == []
        assert await shop.drain() == ()
        assert len(shop.effects) == 1


async def test_an_outcome_is_applied_once(engine: AsyncEngine) -> None:
    async with desk(engine) as shop:
        decision = await shop.confirm(ADDRESS, MORNING)
        with pytest.raises(ValueError, match="finished"):
            await shop.tell(decision)
        await shop.drain()
        assert sorted(await asyncio.gather(*(shop.tell(decision) for _ in range(4)))) == [
            False,
            False,
            False,
            True,
        ]
        with pytest.raises(ValueError, match="finished"):
            await shop.tell(uuid.uuid4())


async def test_a_second_teller_waits_for_the_first(engine: AsyncEngine) -> None:
    """Both look before either has saved. Only one may write the message."""
    async with desk(engine) as shop, session_factory(engine)() as first:
        decision = await shop.confirm(MORNING)
        await shop.drain()
        assert await shop.outbox.mark_reported(first, shop.tenant_id, decision)
        second = asyncio.create_task(shop.tell(decision))
        await asyncio.sleep(0.3)  # long enough for its first query
        assert not second.done()
        await first.commit()
        assert await second is False


async def test_telling_that_fails_is_told_again(engine: AsyncEngine) -> None:
    async with desk(engine) as shop:
        decision = await shop.confirm(MORNING)
        await shop.drain()
        async with session_factory(engine)() as session:
            assert await shop.outbox.mark_reported(session, shop.tenant_id, decision)
            await session.rollback()
        assert await shop.drain() == (Settled(decision),)
        assert await shop.tell(decision)


async def test_another_tenant_cannot_mark_a_decision(engine: AsyncEngine) -> None:
    async with desk(engine) as shop, session_factory(engine)() as session:
        decision = await shop.confirm(MORNING)
        await shop.drain()
        with pytest.raises(ValueError, match="finished"):
            await shop.outbox.mark_reported(session, uuid.uuid4(), decision)


async def test_the_customer_goes_away(engine: AsyncEngine) -> None:
    """A closed browser cancels the request in the middle of the courier call."""
    plan = FaultPlan(script=[FaultRule(Fault.TIMEOUT, nth=1)])
    async with desk(engine, plan, call_timeout=5) as shop:
        decision = await shop.confirm(MORNING)
        drain = asyncio.create_task(shop.drain())
        await until(lambda: bool(shop.effects))
        drain.cancel()
        with pytest.raises(asyncio.CancelledError):
            await drain
        assert await shop.drain(seconds=9) == (Unresolved(decision, handed_over=False),)
        assert len(shop.road.writes) == 1
        shop.wait(LONGEST_CLAIM)
        assert await shop.recover() == [Settled(decision)]
        assert len(shop.effects) == 1


# --- two at the same time ---------------------------------------------------------------


@pytest.mark.parametrize("late", [Refuse("SUNDAY"), Delay(), Doubt("NO_ANSWER")])
async def test_a_slow_owner_does_not_overwrite_the_next_one(
    engine: AsyncEngine, late: Refuse | Delay | Doubt
) -> None:
    async with desk(engine) as shop:
        decision = await shop.confirm(MORNING, STOP)
        slow = shop.second_outbox()
        slow.pause = reached, go_on = asyncio.Event(), asyncio.Event()
        slow.overrule = late
        drain = asyncio.create_task(shop.drain(outbox=slow))
        await reached.wait()
        shop.wait(LONGEST_CLAIM)
        assert await shop.recover() == [Settled(decision)]
        before = await shop.events()
        go_on.set()
        assert await drain == (Settled(decision),)
        assert await shop.states() == ["settled", "settled"]
        assert len(await shop.events()) == len(before)
        assert shop.done == wanted(MORNING, STOP)


async def test_a_slow_owner_does_not_disturb_a_running_one(engine: AsyncEngine) -> None:
    """Both know the row, and it is in flight for both. Only the token tells them apart."""
    async with desk(engine) as shop:
        decision = await shop.confirm(MORNING)
        first, second = shop.outbox, shop.second_outbox()
        first.pause = first_reached, first_goes_on = asyncio.Event(), asyncio.Event()
        second.pause = second_reached, second_goes_on = asyncio.Event(), asyncio.Event()
        first.overrule = Refuse("SUNDAY")
        one = asyncio.create_task(shop.drain(outbox=first))
        await first_reached.wait()
        shop.wait(LONGEST_CLAIM)
        two = asyncio.create_task(shop.drain(outbox=second))
        await second_reached.wait()
        first_goes_on.set()
        # Its deadline has passed, so it stops here. The other one is still busy.
        assert await one == (Unresolved(decision, handed_over=False),)
        assert await shop.states() == ["in_flight"]
        second_goes_on.set()
        assert await two == (Settled(decision),)


async def test_the_worker_waits_for_the_api(engine: AsyncEngine) -> None:
    async with desk(engine) as shop:
        decision = await shop.confirm(MORNING)
        api = shop.second_outbox()
        api.pause = reached, go_on = asyncio.Event(), asyncio.Event()
        drain = asyncio.create_task(shop.drain(outbox=api))
        await reached.wait()
        shop.wait(GRACE.total_seconds() + 1)
        assert await shop.recover() == []
        go_on.set()
        assert await drain == (Settled(decision),)
        assert len(shop.road.writes) == 1


async def test_a_shipment_that_must_wait_is_not_due(engine: AsyncEngine) -> None:
    """Else shipments that cannot move would fill the worker's list."""
    async with desk(engine, always(Fault.ERROR_BEFORE)) as shop:
        store = Store(engine, shop.tms.time.read_time)
        await shop.confirm(PREPAID)
        assert await store.due(10) == []
        shop.wait(20)
        assert [queue.awb for queue in await store.due(10)] == [shop.tms.awb]
        for _ in range(4):
            await shop.recover()
            shop.wait(30)
        await shop.confirm(MORNING)
        shop.wait(GRACE.total_seconds() + 1)
        await shop.recover()
        # The second write is old enough by now, but the first one waits for its next try.
        shop.wait(20)
        assert await store.due(10) == []


async def test_one_broken_shipment_does_not_stop_the_worker(engine: AsyncEngine) -> None:
    async with desk(engine) as shop:
        tenant_id, shipment_id, conversation_id = await add_shipment(engine, "DLVTEST100009")
        async with session_factory(engine).begin() as session:
            await shop.outbox.enqueue(session, conversation_id, shipment_id, [RTO])
        shop.wait(1)
        decision = await shop.confirm(MORNING)
        shop.wait(20)
        asked = []

        async def client_for(tenant: uuid.UUID) -> TmsClient:
            asked.append(tenant)
            if tenant == tenant_id:
                raise RuntimeError("cannot open the key now")
            return shop.tms.client

        found = [report async for report in shop.outbox.recover(client_for)]
        assert asked == [tenant_id, shop.tenant_id]
        [report] = found
        assert report.result == Settled(decision)
        assert (report.tenant_id, report.conversation_id) == (
            shop.tenant_id,
            shop.conversation_id,
        )


async def test_two_engines_drain_the_same_conversation(
    engine: AsyncEngine, database_url: str
) -> None:
    other = create_engine(database_url)
    async with desk(engine, failing(Fault.LOST_RESPONSE, ROUND)) as shop:
        decision = await shop.confirm(ADDRESS, PREPAID, MORNING)
        time = shop.tms.time
        second = Outbox(other, read_time=time.read_time, timer=time.timer, sleep=time.sleep)
        await asyncio.gather(shop.drain(), shop.drain(outbox=second))
        assert await shop.drain() == (Settled(decision),)
        assert shop.done == wanted(ADDRESS, PREPAID, MORNING)
        kinds = [event.kind for event in await shop.events()]
        assert kinds.count("write_settled") == 3
    await other.dispose()


# --- real processes and real time -------------------------------------------------------


@asynccontextmanager
async def drainers(count: int, *arguments: str) -> AsyncIterator[list[Process]]:
    """Other processes that have connected and wait for a line on stdin."""
    script = Path(__file__).with_name("outbox_process.py")
    path = os.pathsep.join(entry for entry in sys.path if entry)
    processes = [
        await asyncio.create_subprocess_exec(
            sys.executable,
            str(script),
            *arguments,
            stdin=PIPE,
            stdout=PIPE,
            env=os.environ | {"PYTHONPATH": path},
        )
        for _ in range(count)
    ]
    try:
        for process in processes:
            assert process.stdout
            assert await process.stdout.readline() == b"ready\n"
        yield processes
    finally:
        for process in processes:
            if process.returncode is None:
                process.kill()
                await process.wait()


@asynccontextmanager
async def real_world(
    engine: AsyncEngine, plan: FaultPlan
) -> AsyncIterator[tuple[SimulatorApp, Road, str, str, Desk]]:
    """The simulator on the real clock, for processes that cannot share a fake one."""
    async with desk(engine) as shop:
        app = create_app(plan, SystemClock())
        api_key = app.new_key()
        awb = app.seed_shipment(api_key)
        STAGE.app = road = Road(app, None)
        shop.outbox.judge.app = app
        shop.tenant_id, shop.shipment_id, shop.conversation_id = await add_shipment(engine, awb)
        yield app, road, api_key, awb, shop


async def confirm_now(engine: AsyncEngine, shop: Desk, *ops: WriteOp) -> uuid.UUID:
    async with session_factory(engine).begin() as session:
        return await Outbox(engine).enqueue(
            session, shop.conversation_id, shop.shipment_id, [WRITES[op] for op in ops]
        )


async def test_two_processes_drain_the_same_conversation(
    engine: AsyncEngine, database_url: str
) -> None:
    ops = (WriteOp.ADDRESS, WriteOp.PREPAID, WriteOp.RTO, WriteOp.OPT_OUT)
    slow = FaultPlan(script=[FaultRule(Fault.SLOW)], slow_seconds=0.2)
    async with real_world(engine, slow) as (app, road, api_key, awb, shop):
        await confirm_now(engine, shop, *ops)
        arguments = (database_url, STAGE.url, api_key, shop.conversation_id)
        async with drainers(2, *arguments) as processes:
            answers = await asyncio.gather(*(p.communicate(b"go\n") for p in processes))
        assert [out for out, _ in answers] == [b"Settled\n", b"Settled\n"]
        assert [effect.operation.value for effect in app.effects(awb)] == [op.value for op in ops]
        # Not only one effect: while one process sends, the other does not send at all.
        assert len(road.writes) == len(ops)


async def test_a_process_killed_during_the_call(engine: AsyncEngine, database_url: str) -> None:
    """The courier has written, and the answer never comes. Then the process dies."""
    plan = FaultPlan(script=[FaultRule(Fault.TIMEOUT, nth=1)])
    async with real_world(engine, plan) as (app, road, api_key, awb, shop):
        decision = await confirm_now(engine, shop, WriteOp.RTO)
        arguments = (database_url, STAGE.url, api_key, shop.conversation_id)
        async with drainers(1, *arguments) as [process]:
            assert process.stdin
            process.stdin.write(b"go\n")
            await until(lambda: bool(app.effects(awb)))
            process.kill()
            await process.wait()
        assert await shop.states() == ["in_flight"]

        async def later(connection: AsyncConnection) -> datetime:
            return await database_time(connection) + timedelta(seconds=LONGEST_CLAIM + 1)

        time = FakeTime()
        async with calling(engine, road, api_key=api_key, time=time) as worker:

            async def client_for(tenant_id: uuid.UUID) -> TmsClient:
                return worker.client

            outbox = Outbox(engine, read_time=later, timer=time.timer, sleep=time.sleep)
            reports = [report async for report in outbox.recover(client_for)]
        assert [report.result for report in reports] == [Settled(decision)]
        assert len(app.effects(awb)) == 1
        assert len({(seen.key, seen.body) for seen in road.writes}) == 1
        assert len(road.writes) == 2


async def test_the_real_clocks_work_together(engine: AsyncEngine) -> None:
    """Every other test moves the time by hand. This one uses the defaults of the product."""
    await forget_other_tests(engine)
    async with real_world(engine, failing(Fault.ERROR_AFTER, [1])) as (app, _, api_key, awb, shop):
        decision = await confirm_now(engine, shop, WriteOp.RTO, WriteOp.OPT_OUT)
        loop = asyncio.get_running_loop()
        async with calling(engine, STAGE.app, api_key=api_key) as caller:
            limiter = Limiter(engine, shop.tenant_id)
            client = TmsClient(caller.key, limiter, caller.client._http)
            results = await Outbox(engine).drain(shop.conversation_id, client, loop.time() + 20)
        assert results == (Settled(decision),)
        assert len(app.effects(awb)) == 2


async def until(done: Callable[[], bool]) -> None:
    async with asyncio.timeout(10):
        while not done():
            await asyncio.sleep(0.005)
