"""Shares the courier's limit of 30 calls a minute between all processes using a key."""

import asyncio
import time
import uuid
from collections.abc import Awaitable, Callable, Sequence
from datetime import datetime, timedelta
from typing import Literal

from sqlalchemy import DateTime, delete, func, insert, select
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

from secondknock.db.models import RateLimit, RateLimitKind

CALLS_PER_WINDOW = 30
RESERVED_FOR_CUSTOMERS = 10
# The courier counts a call when it arrives, we count it when we let it go. Two extra seconds
# cover a call that was slow on its way.
WINDOW = timedelta(seconds=62)
# A mistaken "come back in a week" must not stop every process for a week.
LONGEST_PAUSE_SECONDS = 300

_CLOCK = func.clock_timestamp(type_=DateTime(timezone=True))

type Priority = Literal["customer", "background"]
type ReadTime = Callable[[AsyncConnection], Awaitable[datetime]]


class LimiterTimeout(Exception):
    """The next free call comes after the caller's deadline. No call was used up."""


async def database_time(connection: AsyncConnection) -> datetime:
    """The database's own clock, not the time its transaction began."""
    return (await connection.execute(select(_CLOCK))).scalar_one()


class Limiter:
    """Every time comparison uses one clock: `read_time`, by default the database's.

    The API and the worker may run on machines whose clocks differ. If each used its own, one
    would drop calls from the window that the other still counts. Tests replace `read_time`,
    so a minute passes without waiting. `timer` only measures the caller's deadline, inside
    this process, and must be the same timer that made the deadline.
    """

    def __init__(
        self,
        engine: AsyncEngine,
        tenant_id: uuid.UUID,
        *,
        read_time: ReadTime = database_time,
        timer: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        self._engine = engine
        self._tenant_id = tenant_id
        self._read_time = read_time
        self._timer = timer
        self._sleep = sleep

    async def acquire(
        self, key_fingerprint: str, priority: Priority, *, deadline: float | None = None
    ) -> None:
        """Wait until one call may be made, and count it.

        Raises LimiterTimeout at once if the wait would pass the deadline. Nothing is held
        while waiting: no connection, no lock and no place in the window. So a cancelled wait
        leaves nothing behind.
        """
        while True:
            wait = await self._take(key_fingerprint, priority)
            if wait is None:
                return
            if deadline is not None and self._timer() + wait > deadline:
                raise LimiterTimeout
            await self._sleep(wait)

    async def pause(self, key_fingerprint: str, seconds: float) -> None:
        """Stop every process that uses this key, because the courier said 429."""
        length = timedelta(seconds=min(max(seconds, 1), LONGEST_PAUSE_SECONDS))
        async with self._engine.begin() as connection:
            await self._lock(connection, key_fingerprint)
            until = await self._read_time(connection) + length
            await self._add(connection, key_fingerprint, RateLimitKind.PAUSE, until)

    async def _take(self, key_fingerprint: str, priority: Priority) -> float | None:
        """Count a call and return None, or return the seconds until it is worth asking again."""
        async with self._engine.begin() as connection:
            await self._lock(connection, key_fingerprint)
            # Read the time after getting the lock. Before it, the time could be old.
            now = await self._read_time(connection)
            mine = RateLimit.key_fingerprint == key_fingerprint
            await connection.execute(delete(RateLimit).where(mine, RateLimit.expires_at <= now))
            rows = await connection.execute(
                select(RateLimit.kind, RateLimit.expires_at)
                .where(mine)
                .order_by(RateLimit.expires_at)
            )
            free_at = _free_at([(row.kind, row.expires_at) for row in rows], priority)
            if free_at is not None:
                return (free_at - now).total_seconds()
            await self._add(connection, key_fingerprint, RateLimitKind(priority), now + WINDOW)
            return None

    async def _lock(self, connection: AsyncConnection, key_fingerprint: str) -> None:
        """One process at a time per key, until this transaction ends."""
        key = func.hashtextextended(key_fingerprint, 0)
        await connection.execute(select(func.pg_advisory_xact_lock(key)))

    async def _add(
        self,
        connection: AsyncConnection,
        key_fingerprint: str,
        kind: RateLimitKind,
        expires_at: datetime,
    ) -> None:
        await connection.execute(
            insert(RateLimit).values(
                id=uuid.uuid4(),
                tenant_id=self._tenant_id,
                key_fingerprint=key_fingerprint,
                kind=kind,
                expires_at=expires_at,
            )
        )


def _free_at(rows: Sequence[tuple[str, datetime]], priority: Priority) -> datetime | None:
    """Return when a call will be possible, or None if it is possible now.

    Rows are sorted by expiry. Background work sees a limit of 20, so it can never use the
    last 10 calls of a minute.
    """
    pauses = [expires_at for kind, expires_at in rows if kind == RateLimitKind.PAUSE]
    calls = [expires_at for kind, expires_at in rows if kind != RateLimitKind.PAUSE]
    limit = CALLS_PER_WINDOW - (RESERVED_FOR_CUSTOMERS if priority == "background" else 0)
    waits = pauses[-1:]
    if len(calls) >= limit:
        # When this call leaves the window, limit - 1 are left.
        waits.append(calls[len(calls) - limit])
    return max(waits, default=None)
