"""Decides which failed deliveries start a conversation.

Polling, webhooks and CSV files all end here, so one rule holds for all of them: one
conversation for each failed attempt, however often and from wherever we hear about it. The
engine makes sure of that even when two of them come at the same moment. What is here saves
the courier call that a needless start would cost.
"""

import hashlib
import logging
import random
import uuid
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import datetime, time, timedelta
from enum import StrEnum

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from secondknock.conversation.engine import Engine
from secondknock.db.engine import session_factory
from secondknock.db.models import Brand, Channel, NdrSource, Shipment, Tenant
from secondknock.db.models import NdrEvent as NdrEventRow
from secondknock.ingest.hours import may_write_first
from secondknock.tms.errors import TmsUnauthorized, TmsUnavailable
from secondknock.tms.models import NdrEvent

type Hours = tuple[time | None, time | None]

# The demo makes failed deliveries on the sandbox for its visitors and its scripted customers.
# Whoever made one starts it. If the answer of the courier got lost, nobody knows about it, and
# a message about it would only wait for a customer who does not exist. The name travels with
# the shipment, so every process can tell. No name here is also a common landmark or
# a time of day, because the name of the customer is hidden wherever it stands in a message.
VISITOR_NAMES = tuple(
    f"{name} (demo)"
    for name in (
        *("Asha", "Kabir", "Tanvi", "Farhan", "Meenakshi", "Joseph"),
        *("Gurpreet", "Ayesha", "Vikram", "Karthika", "Harleen", "Devika"),
    )
)
SIMULATED_NAMES = tuple(
    f"{name} (demo)"
    for name in (
        *("Imran", "Divya", "Suresh", "Zainab", "Revathi", "Deepak"),
        *("Anjali", "Rohit", "Kavitha", "Nikhil", "Shabana", "Thomas"),
    )
)
# What all of them were called before. The courier still has shipments with these two names.
OLD_VISITOR_NAME = "Demo Customer"
OLD_SIMULATED_NAME = "Simulated Customer"
# `deploy/live-check.py` plays its own customers after a release.
LIVE_CHECK_NAME = "Live Check"
# Nobody has one of these names, so there is nothing to hide in them.
MADE_UP_NAMES = frozenset(
    {*VISITOR_NAMES, *SIMULATED_NAMES, OLD_VISITOR_NAME, OLD_SIMULATED_NAME, LIVE_CHECK_NAME}
)
# A start costs one courier call. The rest of a long list waits for the next pass.
MOST_STARTS = 10
START_SECONDS = 20.0

_shuffle = random.SystemRandom().shuffle
_log = logging.getLogger(__name__)


class IntakeEvent(StrEnum):
    STARTED = "intake_started"
    START_FAILED = "intake_start_failed"


@dataclass(frozen=True, slots=True)
class Taken:
    started: int = 0
    # New, but not started now: it is night for the brand, there were too many, or it failed.
    waiting: int = 0


class Intake:
    """`engine` should be a background engine: nobody is waiting for these messages yet."""

    def __init__(self, db: AsyncEngine, engine: Engine, max_age: timedelta) -> None:
        self._sessions = session_factory(db)
        self._engine = engine
        self._clock = engine.couriers.times.clock
        self._max_age = max_age

    async def take(
        self,
        tenant_id: uuid.UUID,
        events: Iterable[NdrEvent],
        source: NdrSource,
        *,
        any_age: bool = False,
    ) -> Taken:
        """Start what is new. Whatever is left out comes again with the next pass."""
        now = self._clock.now()
        async with self._sessions() as session:
            since = None if any_age else await self._new_since(session, tenant_id, now)
            new = await unknown(session, tenant_id, _open_since(events, since))
            hours = await _contact_hours(session, tenant_id) if new else {}
        # A shop with one brand means that one, whatever the courier calls it.
        other = next(iter(hours.values())) if len(hours) == 1 else (None, None)
        ready = [e for e in new if may_write_first(*hours.get(e.brand, other), now)]
        # In a new order each time. Else ten that always fail could block all the others.
        _shuffle(ready)
        started = 0
        for event in ready[:MOST_STARTS]:
            try:
                await self._start(tenant_id, event, source)
            except (TmsUnavailable, TmsUnauthorized):
                # The next one would only wait for the same answer.
                _log.warning(IntakeEvent.START_FAILED, extra={"tenant_id": tenant_id})
                break
            except Exception:
                extra = {"tenant_id": tenant_id, "awb": event.awb}
                _log.exception(IntakeEvent.START_FAILED, extra=extra)
            else:
                started += 1
        if started:
            extra = {"tenant_id": tenant_id, "source": source, "count": started}
            _log.info(IntakeEvent.STARTED, extra=extra)
        return Taken(started, waiting=len(new) - started)

    async def _start(self, tenant_id: uuid.UUID, event: NdrEvent, source: NdrSource) -> None:
        await self._engine.start(
            tenant_id,
            event,
            channel=Channel.WEB_CHAT,
            source=source,
            seconds=START_SECONDS,
        )

    async def _new_since(
        self, session: AsyncSession, tenant_id: uuid.UUID, now: datetime
    ) -> datetime:
        """Older failures are left alone. A new courier key comes with a history of thousands,
        and those people were called long ago."""
        tenant = await session.get_one(Tenant, tenant_id)
        return max(now - self._max_age, tenant.created_at)


def made_by_us(event: NdrEvent) -> bool:
    return event.customer.name in MADE_UP_NAMES


def pick(seed: str, count: int) -> int:
    """A number below `count` that depends only on the seed, in every process."""
    return int.from_bytes(hashlib.sha256(seed.encode()).digest()[:8]) % count


def one_of(names: Sequence[str], seed: str) -> str:
    return names[pick(seed, len(names))]


def shown_name(name: str | None, awb: str) -> str | None:
    """A list full of "Demo Customer" helps nobody, so the desk gives each of those old cases one
    of the new names."""
    if name == OLD_VISITOR_NAME:
        return one_of(VISITOR_NAMES, awb)
    if name == OLD_SIMULATED_NAME:
        return one_of(SIMULATED_NAMES, awb)
    return name


def _open_since(events: Iterable[NdrEvent], since: datetime | None) -> list[NdrEvent]:
    """The open events that are new enough and somebody else's, and only the latest attempt of
    each shipment."""
    latest: dict[str, NdrEvent] = {}
    for event in events:
        at = event.attempted_at
        if event.status != "open" or made_by_us(event):
            continue
        if since and (at is None or at < since):
            continue
        known = latest.get(event.awb)
        if known is None or _is_before(known.attempted_at, at):
            latest[event.awb] = event
    return list(latest.values())


async def unknown(
    session: AsyncSession, tenant_id: uuid.UUID, events: Sequence[NdrEvent]
) -> list[NdrEvent]:
    """Leave out every event that has a conversation, or whose shipment has a later one.

    An event is saved together with its conversation, so a saved event always has one.
    """
    if not events:
        return []
    query = (
        select(Shipment.awb, NdrEventRow.ndr_id, NdrEventRow.attempted_at)
        .join(NdrEventRow, NdrEventRow.shipment_id == Shipment.id)
        .where(
            NdrEventRow.tenant_id == tenant_id,
            Shipment.tenant_id == tenant_id,
            Shipment.awb.in_([event.awb for event in events]),
        )
    )
    saved = (await session.execute(query)).all()
    ids = {row.ndr_id for row in saved}
    newest: dict[str, datetime] = {}
    for row in saved:
        if row.attempted_at:
            newest[row.awb] = max(row.attempted_at, newest.get(row.awb, row.attempted_at))
    return [
        event
        for event in events
        if event.ndr_id not in ids and not _is_before(event.attempted_at, newest.get(event.awb))
    ]


def _is_before(first: datetime | None, second: datetime | None) -> bool:
    """False if we do not know."""
    return first is not None and second is not None and first < second


async def _contact_hours(session: AsyncSession, tenant_id: uuid.UUID) -> dict[str | None, Hours]:
    query = select(Brand.name, Brand.contact_from, Brand.contact_until)
    rows = await session.execute(query.where(Brand.tenant_id == tenant_id))
    return {name: (start, end) for name, start, end in rows}
