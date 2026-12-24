"""What the worker deletes, and that a failure there stays alone."""

import asyncio
import secrets
from datetime import timedelta
from uuid import UUID

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine

from integration.worker_support import Office, open_office
from secondknock.db.engine import session_factory
from secondknock.db.models import Session
from secondknock.workers.jobs import run_jobs
from secondknock.workers.main import Worker


async def add_login(office: Office, user_id: UUID, hours_ago: float) -> UUID:
    at = office.now - timedelta(hours=hours_ago)
    async with session_factory(office.db).begin() as session:
        login = Session(
            tenant_id=office.tenant_id,
            user_id=user_id,
            token_hash=secrets.token_hex(32),
            created_at=at,
            last_seen_at=at,
            expires_at=at + timedelta(hours=12),
        )
        session.add(login)
        await session.flush()
        return login.id


async def logins(office: Office) -> set[UUID]:
    async with session_factory(office.db)() as session:
        query = select(Session.id).where(Session.tenant_id == office.tenant_id)
        return set(await session.scalars(query))


async def test_a_login_is_deleted_after_a_day(engine: AsyncEngine, database_url: str) -> None:
    async with open_office(engine, database_url) as office:
        user = await office.shop.add_user(office.tenant_id)
        for hours in (24.1, 24 * 30):
            await add_login(office, user, hours)
        kept = {await add_login(office, user, hours) for hours in (0, 11, 23)}
        await office.worker.delete_old_sessions()
        assert await logins(office) == kept


async def test_a_failing_cleanup_does_not_stop_the_other_jobs(
    engine: AsyncEngine, database_url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    failed = asyncio.Event()

    async def broken(worker: Worker) -> None:
        failed.set()
        raise ValueError

    monkeypatch.setattr(Worker, "delete_old_sessions", broken)
    async with open_office(engine, database_url, real_time=True) as office:
        stop = asyncio.Event()
        running = asyncio.create_task(run_jobs(office.worker.jobs(), stop, grace=5))
        try:
            async with asyncio.timeout(20):
                await failed.wait()
                while not await office.conversations(office.shop.awb):
                    await asyncio.sleep(0.05)
        finally:
            stop.set()
            await running
