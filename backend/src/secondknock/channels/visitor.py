""" "Try as customer": a new shipment on the courier's sandbox, and the conversation about it.

The browser may ask twice: a double tap, a reload, an answer that got lost. So it sends an ID
with its request. The shipment that was made for an ID is saved before anything else happens,
and the same ID finds it again.
"""

import asyncio
import uuid
from datetime import datetime
from weakref import WeakValueDictionary

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncEngine

from secondknock.contracts import Language, Reason
from secondknock.conversation.engine import Engine
from secondknock.db.engine import session_factory
from secondknock.db.models import Channel, Conversation, NdrSource, Shipment, TenantKind
from secondknock.ingest.background import own_tenants
from secondknock.ingest.intake import VISITOR_NAMES, one_of
from secondknock.tms.port import PracticeCourier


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
        end = times.timer() + seconds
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
            event = await client.create_ndr(reason, language, name, deadline=end)
            await self._save(tenant_id, event.awb, request_id, times.clock.now())
        started = await engine.start(
            tenant_id,
            event,
            channel=Channel.WEB_CHAT,
            source=NdrSource.SANDBOX,
            seconds=end - times.timer(),
        )
        return started.conversation_id

    async def _save(
        self, tenant_id: uuid.UUID, awb: str, request_id: uuid.UUID, now: datetime
    ) -> None:
        """Remember what was made, before the conversation exists. The engine fills in the rest."""
        statement = (
            insert(Shipment)
            .values(
                id=uuid.uuid4(),
                tenant_id=tenant_id,
                awb=awb,
                status="NDR",
                read_at=now,
                client_request_id=request_id,
            )
            .on_conflict_do_update(
                index_elements=["tenant_id", "awb"], set_={"client_request_id": request_id}
            )
        )
        async with self._sessions.begin() as session:
            await session.execute(statement)
