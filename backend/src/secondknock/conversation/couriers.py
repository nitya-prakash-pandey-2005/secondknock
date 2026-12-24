"""Which courier key belongs to which tenant.

Our own tenants use TMS_API_KEY. An evaluator sends a key with the request. We keep it for a
day, encrypted, because the worker may have to finish a write after the request is over.
"""

import asyncio
import time
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import timedelta

import httpx
from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncEngine

from secondknock.clock import Clock, SystemClock
from secondknock.config import Settings
from secondknock.conversation.secrets import Secrets
from secondknock.db.engine import session_factory
from secondknock.db.models import OptOutScope, Tenant, TenantKind
from secondknock.outbox.wanted import WantedLimiter
from secondknock.tms.client import TmsClient, TmsKey
from secondknock.tms.errors import TmsUnauthorized
from secondknock.tms.limiter import Limiter, Priority, ReadTime, database_time
from secondknock.tms.port import Courier

SUBMITTED_KEY_LIFETIME = timedelta(hours=24)


@dataclass(frozen=True, slots=True)
class Times:
    """Every clock we use, together, so that a test can move them together."""

    clock: Clock = field(default_factory=SystemClock)
    read_time: ReadTime = database_time
    timer: Callable[[], float] = time.monotonic
    sleep: Callable[[float], Awaitable[None]] = asyncio.sleep


@dataclass(frozen=True, slots=True)
class Visitor:
    """Someone who sent us a courier key. Nothing about them is stored yet."""

    tenant_id: uuid.UUID
    key: TmsKey
    client: Courier


@dataclass(frozen=True, slots=True)
class Connection:
    """What a courier client gets from us."""

    key: TmsKey
    limiter: Limiter
    http: httpx.AsyncClient
    priority: Priority
    times: Times


type Connect = Callable[[Connection], Courier]


def connect_tms(connection: Connection) -> Courier:
    times = connection.times
    return TmsClient(
        connection.key,
        connection.limiter,
        connection.http,
        priority=connection.priority,
        timer=times.timer,
        sleep=times.sleep,
    )


class Couriers:
    """The only place that knows which courier we work with. See `tms/port.py` for another."""

    def __init__(
        self,
        settings: Settings,
        db: AsyncEngine,
        http: httpx.AsyncClient,
        times: Times | None = None,
        connect: Connect = connect_tms,
    ) -> None:
        self.times = times or Times()
        self.secrets = Secrets(settings.secret_key)
        self._settings = settings
        self._db = db
        self._http = http
        self._connect = connect
        self._sessions = session_factory(db)

    async def client_for(
        self, tenant_id: uuid.UUID, priority: Priority = "customer"
    ) -> Courier | None:
        """The courier client of a tenant. None if there is no key for it any more."""
        async with self._sessions() as session:
            tenant = await session.get_one(Tenant, tenant_id)
        if tenant.kind != TenantKind.EVALUATION:
            api_key = self._settings.tms_api_key
        else:
            box, delete_after = tenant.tms_key_encrypted, tenant.tms_key_delete_after
            if box is None or delete_after is None or delete_after <= self.times.clock.now():
                return None
            unlocked = self.secrets.unlock(box)
            if unlocked is None:
                return None
            api_key = unlocked
        try:
            key = TmsKey.create(api_key.get_secret_value(), self._settings.secret_key)
        except TmsUnauthorized:
            return None
        return self._client(tenant_id, key, priority)

    async def visitor(self, api_key: str) -> Visitor:
        """Raises TmsUnauthorized for text that cannot be a key."""
        key = TmsKey.create(api_key, self._settings.secret_key)
        query = select(Tenant.id).where(
            Tenant.kind == TenantKind.EVALUATION, Tenant.key_fingerprint == key.fingerprint
        )
        async with self._sessions() as session:
            tenant_id = await session.scalar(query) or uuid.uuid4()
        return Visitor(tenant_id, key, self._client(tenant_id, key, "customer"))

    async def admit(self, visitor: Visitor) -> uuid.UUID:
        """Store the key and return the tenant. Call it after the courier accepted the key, so
        that nobody can fill the database with invented ones."""
        values = {
            "tms_key_encrypted": self.secrets.lock(visitor.key.secret),
            "tms_key_delete_after": self.times.clock.now() + SUBMITTED_KEY_LIFETIME,
        }
        statement = (
            insert(Tenant)
            .values(
                id=visitor.tenant_id,
                kind=TenantKind.EVALUATION.value,
                # Every sandbox shipment has the same phone number. Blocking the person would
                # silence all other test customers.
                opt_out_scope=OptOutScope.SHIPMENT.value,
                key_fingerprint=visitor.key.fingerprint,
                **values,
            )
            .on_conflict_do_update(index_elements=["kind", "key_fingerprint"], set_=values)
            .returning(Tenant.id)
        )
        await self.delete_old_keys()
        async with self._sessions.begin() as session:
            return (await session.execute(statement)).scalar_one()

    async def delete_old_keys(self) -> int:
        """Forget submitted keys after a day. The worker must call this too, now and then."""
        statement = (
            update(Tenant)
            .where(Tenant.tms_key_delete_after <= self.times.clock.now())
            .values(tms_key_encrypted=None, tms_key_delete_after=None)
            .returning(Tenant.id)
        )
        async with self._sessions.begin() as session:
            deleted = select(func.count()).select_from(statement.cte("deleted"))
            return await session.scalar(deleted) or 0

    def _client(self, tenant_id: uuid.UUID, key: TmsKey, priority: Priority) -> Courier:
        times = self.times
        limiter = WantedLimiter(
            self._db, tenant_id, read_time=times.read_time, timer=times.timer, sleep=times.sleep
        )
        return self._connect(Connection(key, limiter, self._http, priority, times))
