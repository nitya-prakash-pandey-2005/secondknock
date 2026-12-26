"""Failed deliveries that wait at the courier and that nobody has talked about yet.

The sandbox comes with thousands of them. The simulated customers play some. A visitor gets one
when the courier can still be read but takes nothing new.
"""

import uuid
from datetime import datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from secondknock.ingest.intake import made_by_us, pick, unknown
from secondknock.ingest.poller import pages_in
from secondknock.tms.models import NdrEvent
from secondknock.tms.port import Courier

# Seeded failures are old. A younger one may belong to a visitor who is just opening it.
SEEDED_AFTER = timedelta(days=1)


def is_seeded(event: NdrEvent, now: datetime) -> bool:
    return event.attempted_at is not None and event.attempted_at < now - SEEDED_AFTER


async def waiting(
    sessions: async_sessionmaker[AsyncSession],
    client: Courier,
    tenant_id: uuid.UUID,
    seed: str,
    now: datetime,
    deadline: float,
) -> list[NdrEvent]:
    """Those on one page of the courier's list. The seed alone decides which page, and which one
    comes first."""
    first = await client.list_ndrs(1, deadline=deadline)
    number = 1 + pick(f"page {seed}", pages_in(first.total))
    page = first if number == 1 else await client.list_ndrs(number, deadline=deadline)
    old = [
        event
        for event in page.events
        if event.status == "open" and not made_by_us(event) and is_seeded(event, now)
    ]
    async with sessions() as session:
        free = await unknown(session, tenant_id, old)
    start = pick(f"event {seed}", len(free)) if free else 0
    return free[start:] + free[:start]
