"""Jobs run side by side, survive errors and stop when they are told to."""

import asyncio
import os
import time
from enum import StrEnum
from pathlib import Path

from secondknock.workers.health import TOO_OLD_SECONDS, beat, is_alive
from secondknock.workers.jobs import Job, run_jobs


class Name(StrEnum):
    ONE = "one"
    TWO = "two"


async def test_a_job_that_fails_or_hangs_does_not_stop_the_other_and_runs_again() -> None:
    stop, runs = asyncio.Event(), {Name.ONE: 0, Name.TWO: 0}

    async def broken() -> None:
        runs[Name.ONE] += 1
        if runs[Name.ONE] == 1:
            raise ValueError
        await asyncio.sleep(60)

    async def good() -> float:
        runs[Name.TWO] += 1
        if runs[Name.TWO] == 4:
            stop.set()
        return 0

    jobs = [
        Job(Name.ONE, broken, every=0, longest=0.2),
        Job(Name.TWO, good, every=600, longest=5),
    ]
    async with asyncio.timeout(10):
        await run_jobs(jobs, stop, grace=1)
    assert runs[Name.TWO] == 4
    assert runs[Name.ONE] >= 3


async def test_a_running_job_may_end_and_a_stuck_one_is_cut_off() -> None:
    stop, ended = asyncio.Event(), []

    async def short() -> None:
        stop.set()
        await asyncio.sleep(0.1)
        ended.append("short")

    async def long() -> None:
        try:
            await asyncio.sleep(60)
        finally:
            ended.append("long was cancelled")

    started = time.monotonic()
    jobs = [Job(Name.TWO, long, 60, 60), Job(Name.ONE, short, 60, 60)]
    await run_jobs(jobs, stop, grace=0.5)
    assert ended == ["short", "long was cancelled"]
    assert time.monotonic() - started < 5


async def test_a_sleeping_job_stops_at_once() -> None:
    stop = asyncio.Event()

    async def nothing() -> None:
        stop.set()

    async with asyncio.timeout(2):
        await run_jobs([Job(Name.ONE, nothing, every=3600, longest=1)], stop, grace=1)


def test_the_sign_of_life(tmp_path: Path) -> None:
    file = tmp_path / "alive"
    assert not is_alive(file)
    beat(file)
    assert is_alive(file)
    old = time.time() - TOO_OLD_SECONDS - 1
    os.utime(file, (old, old))
    assert not is_alive(file)
