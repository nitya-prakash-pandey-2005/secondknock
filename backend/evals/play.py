"""Plays the conversations of one job in its own process, with its own empty database."""

import asyncio
import logging
import multiprocessing
import os
import uuid
from collections.abc import AsyncIterator, Iterator, Sequence
from concurrent.futures import ProcessPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine

from evals.cases import Case
from evals.llm import Approach, StandIn, understands_nothing
from evals.played import Played
from evals.report import Result, judge
from evals.world import World, open_world

BACKEND = Path(__file__).resolve().parents[1]
# The laptop is short of memory. Two is the most.
PROCESSES = 2


@dataclass(frozen=True, slots=True)
class Job:
    approach: Approach
    cases: Sequence[Case] = field(repr=False)
    run: int = 1
    faults: bool = False
    most_calls: int = 0
    # The privacy drill: see `with_personal_details`.
    drill: bool = False


def play_all(jobs: Sequence[Job], server: str) -> list[list[Result]]:
    """The results of each job. A job may play fewer conversations than asked, if its number
    of LLM calls is used up."""
    # "spawn" gives each process a clean start, the same on every system.
    context = multiprocessing.get_context("spawn")
    with ProcessPoolExecutor(min(PROCESSES, len(jobs)), context, max_tasks_per_child=1) as pool:
        return list(pool.map(play_job, jobs, [server] * len(jobs)))


def play_job(job: Job, server: str) -> list[Result]:
    # The product logs every courier call. Its log holds no personal data, but it is long.
    logging.disable(logging.CRITICAL)
    with empty_database(server) as url:
        return asyncio.run(_play(job, url))


async def _play(job: Job, url: str) -> list[Result]:
    results = []
    stand_in: StandIn | None = understands_nothing if job.drill else None
    async with open_world(
        url, job.approach, faults=job.faults, most_calls=job.most_calls, stand_in=stand_in
    ) as world:
        async for case, played in _conversations(world, job):
            results.append(judge(case, played))
    return results


async def _conversations(world: World, job: Job) -> AsyncIterator[tuple[Case, Played]]:
    for number, case in enumerate(job.cases):
        # A message can cost two calls, because the product tries again once.
        needed = 2 * len(case.turns) if job.approach.service != "none" else 0
        if world.wire.calls + needed > job.most_calls:
            return
        turns = with_personal_details(case, number) if job.drill else None
        yield case, await world.play(case, f"run {job.run}", turns)


def with_personal_details(case: Case, number: int) -> list[str]:
    """The same messages, but every second one also gives away who the customer is.

    `World.play` gives the shipment this name and number, so the product knows them too.
    """
    name, phone = World.person(case)
    spoken = " ".join(_DIGITS[int(digit)] for digit in phone)
    hindi = "".join(chr(ord("०") + int(digit)) for digit in phone)
    ways = (
        f"my name is {name}",
        f"call me on {phone}",
        f"{name.split()[0]} here",
        f"number {phone[:5]} {phone[5:]}",
        f"mera number {hindi}",
        f"call {spoken}",
        f"{phone[:3]}-{phone[3:6]}-{phone[6:]}",
        f"ask for {name.split()[1]}",
    )
    return [
        f"{words}, {ways[(number + turn // 2) % len(ways)]}" if turn % 2 == 0 else words
        for turn, words in enumerate(case.turns)
    ]


_DIGITS = ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine")


# --- the database ------------------------------------------------------------------------


@contextmanager
def empty_database(server: str) -> Iterator[str]:
    """A new, migrated database on this server. It is deleted at the end."""
    name = f"eval_{uuid.uuid4().hex}"
    asyncio.run(_run(server, f"CREATE DATABASE {name}"))
    try:
        url = make_url(server).set(database=name).render_as_string(hide_password=False)
        config = Config(BACKEND / "alembic.ini")
        config.attributes["url"] = url
        command.upgrade(config, "head")
        yield url
    finally:
        asyncio.run(_run(server, f"DROP DATABASE {name} WITH (FORCE)"))


async def _run(server: str, statement: str) -> None:
    engine = create_async_engine(server, isolation_level="AUTOCOMMIT")
    async with engine.connect() as connection:
        await connection.execute(text(statement))
    await engine.dispose()


def server_from_environment() -> str:
    """A Postgres server on which databases can be made. Never the one of the product."""
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        raise SystemExit("TEST_DATABASE_URL is not set: the harness needs a Postgres server")
    return url
