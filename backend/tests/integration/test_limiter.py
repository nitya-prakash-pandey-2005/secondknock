"""30 calls a minute for each key, shared by all processes, the last 10 for customers."""

import asyncio
import sys
import uuid
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine
from sqlalchemy.pool import QueuePool

from integration.support import FakeTime, new_fingerprint
from secondknock.db.models import RateLimit
from secondknock.tms.limiter import Limiter, LimiterTimeout, Priority, database_time

LIMIT = 30
FOR_BACKGROUND = 20


async def take(limiter: Limiter, key: str, priority: Priority, most: int = 40) -> int:
    """Take calls without waiting. Return how many were free."""
    for taken in range(most):
        try:
            await limiter.acquire(key, priority, deadline=0)
        except LimiterTimeout:
            return taken
    return most


async def stored(engine: AsyncEngine, key: str) -> int:
    query = select(func.count()).where(RateLimit.key_fingerprint == key)
    async with engine.connect() as connection:
        return (await connection.execute(query)).scalar_one()


async def test_thirty_calls_and_no_more(engine: AsyncEngine) -> None:
    assert await take(FakeTime().limiter(engine), new_fingerprint(), "customer") == LIMIT


async def test_background_work_never_uses_the_last_ten(engine: AsyncEngine) -> None:
    limiter, key = FakeTime().limiter(engine), new_fingerprint()
    assert await take(limiter, key, "background") == FOR_BACKGROUND
    assert await take(limiter, key, "customer") == LIMIT - FOR_BACKGROUND


async def test_background_work_waits_while_customers_are_busy(engine: AsyncEngine) -> None:
    limiter, key = FakeTime().limiter(engine), new_fingerprint()
    assert await take(limiter, key, "customer", most=FOR_BACKGROUND) == FOR_BACKGROUND
    assert await take(limiter, key, "background") == 0
    assert await take(limiter, key, "customer") == LIMIT - FOR_BACKGROUND


async def test_two_keys_do_not_share(engine: AsyncEngine) -> None:
    limiter = FakeTime().limiter(engine)
    for _ in range(2):
        assert await take(limiter, new_fingerprint(), "customer") == LIMIT


async def test_two_tenants_with_one_key_do_share(engine: AsyncEngine) -> None:
    time, key = FakeTime(), new_fingerprint()
    assert await take(time.limiter(engine), key, "customer", most=25) == 25
    assert await take(time.limiter(engine), key, "customer") == 5


async def test_any_sixty_seconds_hold_at_most_thirty_calls(engine: AsyncEngine) -> None:
    """Two limiters, a mix of priorities, calls in bursts and one by one."""
    time, key = FakeTime(), new_fingerprint()
    limiters = [time.limiter(engine), time.limiter(engine)]
    made = []
    for number in range(110):
        priority: Priority = "background" if number % 40 == 0 else "customer"
        await limiters[number % 2].acquire(key, priority)
        made.append(time.clock.now())
        time.clock.advance(number % 2)
    for start in made:
        inside = [at for at in made if start <= at < start + timedelta(seconds=60)]
        assert len(inside) <= LIMIT


async def test_two_processes_share_one_minute(database_url: str) -> None:
    key = new_fingerprint()
    script = Path(__file__).with_name("limiter_process.py")
    pipe = asyncio.subprocess.PIPE
    processes = [
        await asyncio.create_subprocess_exec(
            sys.executable, str(script), database_url, key, stdin=pipe, stdout=pipe
        )
        for _ in range(2)
    ]
    for process in processes:
        assert process.stdout is not None
        assert await process.stdout.readline() == b"ready\n"
    outputs = await asyncio.gather(*(process.communicate(b"go\n") for process in processes))
    assert sum(int(output) for output, _ in outputs) == LIMIT


async def test_concurrent_calls_do_not_slip_through(engine: AsyncEngine) -> None:
    time, key = FakeTime(), new_fingerprint()

    async def slow_clock(connection: AsyncConnection) -> datetime:
        """Leaves room between looking and counting, so a missing lock always shows."""
        await asyncio.sleep(0.01)
        return time.clock.now()

    limiter = Limiter(engine, uuid.uuid4(), read_time=slow_clock, timer=time.timer)
    results = await asyncio.gather(
        *(limiter.acquire(key, "customer", deadline=0) for _ in range(45)), return_exceptions=True
    )
    assert results.count(None) == LIMIT
    assert sum(isinstance(result, LimiterTimeout) for result in results) == 15


async def test_a_pause_stops_every_process(engine: AsyncEngine) -> None:
    time, key = FakeTime(), new_fingerprint()
    here, elsewhere = time.limiter(engine), time.limiter(engine)
    await here.pause(key, 53)
    for limiter in (here, elsewhere):
        assert await take(limiter, key, "customer") == 0
    await elsewhere.acquire(key, "customer")
    assert sum(time.slept) == 53


async def test_a_shorter_pause_does_not_end_a_longer_one(engine: AsyncEngine) -> None:
    time, key = FakeTime(), new_fingerprint()
    limiter = time.limiter(engine)
    await limiter.pause(key, 50)
    await limiter.pause(key, 1)
    await limiter.acquire(key, "customer")
    assert sum(time.slept) == 50


async def test_the_default_clock_is_the_databases(engine: AsyncEngine) -> None:
    key = new_fingerprint()
    await Limiter(engine, uuid.uuid4()).acquire(key, "customer")
    async with engine.connect() as connection:
        now = await database_time(connection)
        query = select(RateLimit.expires_at).where(RateLimit.key_fingerprint == key)
        expires_at = (await connection.execute(query)).scalar_one()
        assert timedelta(seconds=50) < expires_at - now <= timedelta(seconds=62)


async def test_a_cancelled_wait_leaves_nothing_behind(engine: AsyncEngine) -> None:
    key = new_fingerprint()
    waiting = asyncio.Event()

    async def wait_for_ever(seconds: float) -> None:
        waiting.set()
        await asyncio.Event().wait()

    time = FakeTime()
    limiter = Limiter(engine, uuid.uuid4(), read_time=time.read_time, sleep=wait_for_ever)
    assert await take(limiter, key, "customer") == LIMIT

    task = asyncio.create_task(limiter.acquire(key, "customer"))
    await waiting.wait()
    pool = engine.pool
    assert isinstance(pool, QueuePool)
    assert pool.checkedout() == 0, "a waiter must not keep a connection"
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task

    assert await stored(engine, key) == LIMIT
    time.clock.advance(62)
    assert await take(limiter, key, "customer") == LIMIT


async def test_cancelling_during_the_query_frees_the_lock(engine: AsyncEngine) -> None:
    key = new_fingerprint()
    limiter = FakeTime().limiter(engine)
    async with engine.begin() as blocker:
        await limiter._lock(blocker, key)
        task = asyncio.create_task(limiter.acquire(key, "customer"))
        await asyncio.sleep(0.1)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
    assert await stored(engine, key) == 0
    async with asyncio.timeout(2):
        assert await take(limiter, key, "customer") == LIMIT


async def test_only_a_hash_can_be_stored_as_the_key(engine: AsyncEngine) -> None:
    with pytest.raises(Exception, match="ck_rate_limits_key_fingerprint"):
        await FakeTime().limiter(engine).acquire("the-real-api-key", "customer")
