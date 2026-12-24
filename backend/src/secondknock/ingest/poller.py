"""Finds new failed deliveries by reading the courier's list. This is the source of truth.

The list is long, slow to read, and moves while we read it. The courier adds new events
somewhere behind the first page and promises nothing about the order. So two readers share the
work:

- `newest` reads the end of the list every 2 minutes. That is one call, as long as no page is
  added.
- `sweep` reads one page of the whole list and says when to come back for the next one, so that
  a full round takes 10 minutes. It finds everything that `newest` did not see. An event that
  moves to a page we have just read is found in the next round.

What a Poller remembers only saves calls. After a restart it begins at the front again.
"""

import logging
import math
import uuid
from enum import StrEnum

from secondknock.conversation.engine import Engine
from secondknock.db.models import NdrSource
from secondknock.ingest.intake import Intake
from secondknock.tms.client import EVENTS_PER_PAGE
from secondknock.tms.models import NdrPage

NEWEST_EVERY_SECONDS = 120.0
SWEEP_SECONDS = 600.0
# With more than 60 pages (3,000 events) a round takes longer than 10 minutes. The calls of
# one minute matter more than the length of a round.
SHORTEST_PAUSE_SECONDS = 10.0
# Less than the pause to the next poll, so that a dead courier does not pile up work.
CALL_SECONDS = 45.0

_log = logging.getLogger(__name__)


class PollEvent(StrEnum):
    NO_KEY = "poll_without_key"
    UNREADABLE = "poll_unreadable_events"


class Poller:
    """For one tenant. A TmsError goes to the caller, and the next call tries the same again."""

    def __init__(self, tenant_id: uuid.UUID, engine: Engine, intake: Intake) -> None:
        self._tenant_id = tenant_id
        self._engine = engine
        self._intake = intake
        self._last_page = 1
        self._sweep_page = 1

    async def newest(self) -> None:
        """Read the page that was the last one before, and the last two if there are new ones."""
        before = self._last_page
        page = await self._read(before)
        if page is None:
            return
        last = pages_in(page.total)
        numbers = range(max(before + 1, last - 1), last + 1) if last > before else ()
        for number in numbers:
            await self._read(number)
        # Only now: if a call failed, the next poll must begin where this one began.
        self._last_page = last

    async def sweep(self) -> float:
        """Read the next page of the round. Return the seconds until it is time for another."""
        page = await self._read(self._sweep_page)
        if page is None:
            return SWEEP_SECONDS
        following = page.next_page or 0
        # A list that shrinks, or an answer that points backwards, only ends the round early.
        self._sweep_page = following if following > self._sweep_page else 1
        return max(SWEEP_SECONDS / pages_in(page.total), SHORTEST_PAUSE_SECONDS)

    async def _read(self, number: int) -> NdrPage | None:
        """Read one page and start what is new on it. None if there is no courier key."""
        client = await self._engine.background_client(self._tenant_id)
        if client is None:
            _log.warning(PollEvent.NO_KEY, extra={"tenant_id": self._tenant_id})
            return None
        deadline = self._engine.couriers.times.timer() + CALL_SECONDS
        page = await client.list_ndrs(number, deadline=deadline)
        if page.unreadable:
            extra = {"tenant_id": self._tenant_id, "page": number, "count": page.unreadable}
            _log.warning(PollEvent.UNREADABLE, extra=extra)
        await self._intake.take(self._tenant_id, page.events, NdrSource.POLL)
        return page


def pages_in(total: int) -> int:
    return max(1, math.ceil(total / EVENTS_PER_PAGE))
