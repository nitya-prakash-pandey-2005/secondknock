"""An engine for work that no customer is waiting for.

The courier allows 30 calls a minute. The engine asks for most of its calls as "customer",
because usually one is waiting. Here nobody is, so every call goes to the back of the line and
the last 10 of each minute stay free for real customers.
"""

import uuid

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine

from secondknock.config import Settings
from secondknock.conversation.couriers import Couriers, Times
from secondknock.conversation.engine import Engine
from secondknock.db.engine import session_factory
from secondknock.db.models import Tenant, TenantKind
from secondknock.tms.client import TmsClient
from secondknock.tms.limiter import Priority
from secondknock.understanding.llm import LlmProvider


class BackgroundCouriers(Couriers):
    async def client_for(
        self, tenant_id: uuid.UUID, priority: Priority = "background"
    ) -> TmsClient | None:
        """Whatever priority the caller asks for."""
        return await super().client_for(tenant_id, "background")


def background_engine(
    settings: Settings,
    db: AsyncEngine,
    http: httpx.AsyncClient,
    provider: LlmProvider,
    times: Times | None = None,
) -> Engine:
    return Engine(db, BackgroundCouriers(settings, db, http, times), provider)


async def own_tenants(db: AsyncEngine, kind: TenantKind | None = None) -> list[uuid.UUID]:
    """Our tenants, oldest first. An evaluator's shipments are none of our business until the
    evaluator starts a conversation."""
    query = select(Tenant.id).where(Tenant.kind != TenantKind.EVALUATION)
    if kind:
        query = query.where(Tenant.kind == kind)
    async with session_factory(db)() as session:
        return list(await session.scalars(query.order_by(Tenant.created_at, Tenant.id)))
