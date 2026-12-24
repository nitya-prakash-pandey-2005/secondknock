"""Does the customer still want this write? Asked right before each request leaves.

The courier client can wait a whole minute for the courier's limit before it sends anything. In
that time the customer may write "don't book it". The write has a claim by then, so nobody can
drop it from outside, but the claim holder itself still can.

The limiter is the last thing the client waits for, so the question is asked there, through a
context variable: the client and the limiter know nothing about the outbox.
"""

from collections.abc import Awaitable, Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar

from secondknock.tms.limiter import Limiter, LimiterTimeout, Priority

type StillWanted = Callable[[], Awaitable[bool]]

_still_wanted: ContextVar[StillWanted | None] = ContextVar("still_wanted", default=None)


@contextmanager
def asking(still_wanted: StillWanted) -> Iterator[None]:
    """Ask before each call to the courier inside this block. Use it for writes only."""
    token = _still_wanted.set(still_wanted)
    try:
        yield
    finally:
        _still_wanted.reset(token)


class WantedLimiter(Limiter):
    """Holds a call back if nobody wants it any more.

    The client then says "unavailable" if nothing was sent before, and "unknown result" if an
    earlier attempt may have written. Both are true.
    """

    async def acquire(
        self, key_fingerprint: str, priority: Priority, *, deadline: float | None = None
    ) -> None:
        await super().acquire(key_fingerprint, priority, deadline=deadline)
        still_wanted = _still_wanted.get()
        if still_wanted and not await still_wanted():
            raise LimiterTimeout
