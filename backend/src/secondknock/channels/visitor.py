""" "Try as customer": a new shipment on the courier's sandbox, and the conversation about it.

The browser may ask twice: a double tap, a reload, an answer that got lost. So it sends an ID
with its request. The shipment that was made for an ID is saved before anything else happens,
and the same ID finds it again.

If the sandbox takes nothing new but can be read, as for hours on 26 December 2026, the visitor
gets a failed delivery that already waits there. The chat works, and what they agree to is written
when the courier takes it again.
"""

import asyncio
import uuid
from datetime import datetime
from weakref import WeakValueDictionary

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import Insert, insert
from sqlalchemy.ext.asyncio import AsyncEngine

from secondknock.contracts import Language, Reason
from secondknock.conversation.engine import Engine
from secondknock.db.engine import session_factory
from secondknock.db.models import Channel, Conversation, NdrSource, Shipment, TenantKind
from secondknock.ingest.background import own_tenants
from secondknock.ingest.intake import VISITOR_NAMES, one_of
from secondknock.ingest.waiting import is_seeded, waiting
from secondknock.tms.errors import TmsUnavailable
from secondknock.tms.models import Customer, NdrEvent
from secondknock.tms.port import PracticeCourier

# For a new shipment. The rest of the time is for finding one that waits.
MAKING_SECONDS = 12.0


class NoDemo(Exception):
    """There is no demo tenant, or no courier key for it."""


class Visitors:
    """One API process serves every visitor, so its own locks are enough to put two requests
    with the same ID in line. After a restart the database still knows the ID."""

    def __init__(self, db: AsyncEngine) -> None:
        self._db = db
        self._sessions = session_factory(db)
        self._locks: WeakValueDictionary[uuid.UUID, asyncio.Lock] = WeakValueDictionary()

    def lock(self, request_id: uuid.UUID) -> asyncio.Lock:
        return self._locks.setdefault(request_id, asyncio.Lock())

    async def tenant(self) -> uuid.UUID:
        tenants = await own_tenants(self._db, TenantKind.DEMO)
        if not tenants:
            raise NoDemo
        return tenants[0]

    async def find(self, tenant_id: uuid.UUID, request_id: uuid.UUID) -> str | None:
        """The conversation that this request has already opened."""
        query = (
            select(Conversation.id)
            .join(Shipment, Shipment.id == Conversation.shipment_id)
            .where(Shipment.tenant_id == tenant_id, Shipment.client_request_id == request_id)
            .order_by(Conversation.created_at.desc())
            .limit(1)
        )
        async with self._sessions() as session:
            return await session.scalar(query)

    async def open(
        self,
        engine: Engine,
        tenant_id: uuid.UUID,
        request_id: uuid.UUID,
        reason: Reason,
        language: Language,
        seconds: float,
    ) -> str:
        """Call it with the lock, after `find`. Raises NoDemo or TmsError."""
        times = engine.couriers.times
        now, end = times.clock.now(), times.timer() + seconds
        client = await engine.couriers.client_for(tenant_id)
        if not isinstance(client, PracticeCourier):
            raise NoDemo
        made = select(Shipment.awb).where(
            Shipment.tenant_id == tenant_id, Shipment.client_request_id == request_id
        )
        async with self._sessions() as session:
            awb = await session.scalar(made)
        if awb:
            # The last try made the shipment and then failed.
            event = await client.get_ndr(awb, deadline=end)
        else:
            name = one_of(VISITOR_NAMES, str(request_id))
            soon = min(end, times.timer() + MAKING_SECONDS)
            try:
                event = await client.create_ndr(reason, language, name, deadline=soon)
            except TmsUnavailable:
                found = await self._one_that_waits(client, tenant_id, request_id, reason, now, end)
                if found is None:
                    raise
                event = found
            else:
                await self._save(tenant_id, event.awb, request_id, now)
        started = await engine.start(
            tenant_id,
            _as_visitor(event, request_id, language) if is_seeded(event, now) else event,
            channel=Channel.WEB_CHAT,
            source=NdrSource.SANDBOX,
            seconds=end - times.timer(),
        )
        return started.conversation_id

    async def _one_that_waits(
        self,
        client: PracticeCourier,
        tenant_id: uuid.UUID,
        request_id: uuid.UUID,
        reason: Reason,
        now: datetime,
        end: float,
    ) -> NdrEvent | None:
        found = await waiting(self._sessions, client, tenant_id, str(request_id), now, end)
        for event in found:
            if event.reason_code == reason and await self._take(
                tenant_id, event.awb, request_id, now
            ):
                return event
        return None

    async def _take(
        self, tenant_id: uuid.UUID, awb: str, request_id: uuid.UUID, now: datetime
    ) -> bool:
        """False if somebody else has it: two visitors must never share a conversation."""
        statement = (
            _shipment(tenant_id, awb, request_id, now)
            .on_conflict_do_nothing(index_elements=["tenant_id", "awb"])
            .returning(Shipment.id)
        )
        async with self._sessions.begin() as session:
            return await session.scalar(statement) is not None

    async def _save(
        self, tenant_id: uuid.UUID, awb: str, request_id: uuid.UUID, now: datetime
    ) -> None:
        """Remember what was made, before the conversation exists. The engine fills in the rest."""
        statement = _shipment(tenant_id, awb, request_id, now).on_conflict_do_update(
            index_elements=["tenant_id", "awb"], set_={"client_request_id": request_id}
        )
        async with self._sessions.begin() as session:
            await session.execute(statement)


def _shipment(tenant_id: uuid.UUID, awb: str, request_id: uuid.UUID, now: datetime) -> Insert:
    return insert(Shipment).values(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        awb=awb,
        status="NDR",
        read_at=now,
        client_request_id=request_id,
    )


def _as_visitor(event: NdrEvent, request_id: uuid.UUID, language: Language) -> NdrEvent:
    """A seeded failure, in the visitor's language and without the made-up person in it. Its date
    is made up too, and would spoil the times on the Metrics page."""
    name = one_of(VISITOR_NAMES, str(request_id))
    customer = Customer(name=name, preferred_language=language.value)
    return event.model_copy(update={"customer": customer, "attempted_at": None})
