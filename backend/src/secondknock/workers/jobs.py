"""Runs a few jobs side by side, each again and again, until it is told to stop."""

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable, Sequence
from contextlib import suppress
from dataclasses import dataclass
from enum import StrEnum

_log = logging.getLogger(__name__)


class JobEvent(StrEnum):
    FAILED = "job_failed"
    CUT_OFF = "job_cut_off"


@dataclass(frozen=True, slots=True)
class Job:
    # An enum member, because the log drops every other text.
    name: StrEnum
    # The job may return its own pause, in seconds from one start to the next.
    run: Callable[[], Awaitable[float | None]]
    every: float
    # A run that takes longer than this is stuck. Everything here can be cancelled anywhere.
    longest: float


async def run_jobs(jobs: Sequence[Job], stop: asyncio.Event, *, grace: float) -> None:
    """Return after `stop` is set. A run that is going on gets `grace` seconds to end."""
    tasks = [asyncio.create_task(_repeat(job, stop)) for job in jobs]
    try:
        await stop.wait()
        _, late = await asyncio.wait(tasks, timeout=grace)
        if late:
            _log.warning(JobEvent.CUT_OFF, extra={"count": len(late)})
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)


async def _repeat(job: Job, stop: asyncio.Event) -> None:
    while not stop.is_set():
        started = time.monotonic()
        pause = None
        try:
            async with asyncio.timeout(job.longest):
                pause = await job.run()
        except Exception:
            # The next run tries again, and the other jobs never notice.
            _log.exception(JobEvent.FAILED, extra={"op": job.name})
        left = started + (job.every if pause is None else pause) - time.monotonic()
        # At least a moment, so that a job that takes long does not run without a break.
        with suppress(TimeoutError):
            async with asyncio.timeout(max(left, 1.0)):
                await stop.wait()
