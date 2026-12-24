"""Shared by every test that needs a signed-in browser."""

import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

import httpx
from fastapi import FastAPI
from pydantic import SecretStr
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from integration.support import MONDAY
from secondknock.api.access import CSRF_HEADER, system_clock
from secondknock.api.app import create_app
from secondknock.api.auth import hash_password
from secondknock.config import Settings
from secondknock.db.models import OptOutScope, Role, Tenant, TenantKind, User
from tms_simulator.clock import ManualClock

PASSWORD = "a long test password"
_PASSWORD_HASH = hash_password(PASSWORD)


@dataclass
class Site:
    """The real app on a migrated database, with a clock that the test moves."""

    app: FastAPI
    clock: ManualClock
    _browsers: list[httpx.AsyncClient] = field(default_factory=list)

    @property
    def sessions(self) -> async_sessionmaker[AsyncSession]:
        sessions: async_sessionmaker[AsyncSession] = self.app.state.sessions
        return sessions

    def browser(self, address: str = "203.0.113.1") -> httpx.AsyncClient:
        """A new visitor. HTTPS, because our cookie is never sent without it."""
        transport = httpx.ASGITransport(self.app, client=(address, 50000))
        browser = httpx.AsyncClient(transport=transport, base_url="https://api.test")
        self._browsers.append(browser)
        return browser

    async def add_user(
        self,
        role: Role = Role.AGENT,
        *,
        tenant_id: uuid.UUID | None = None,
        disabled_at: datetime | None = None,
    ) -> User:
        """A user with PASSWORD, in a tenant of its own unless you name one."""
        async with self.sessions.begin() as db:
            if tenant_id is None:
                tenant = Tenant(kind=TenantKind.PILOT, opt_out_scope=OptOutScope.PERSON)
                db.add(tenant)
                await db.flush()
                tenant_id = tenant.id
            user = User(
                tenant_id=tenant_id,
                login=f"user-{uuid.uuid4().hex}",
                password_hash=_PASSWORD_HASH,
                role=role,
                disabled_at=disabled_at,
            )
            db.add(user)
        return user

    async def signed_in(self, user: User, address: str = "203.0.113.1") -> httpx.AsyncClient:
        """A browser that has the cookie and sends the CSRF token with every request."""
        browser = self.browser(address)
        await sign_in(browser, user.login)
        return browser


async def sign_in(
    browser: httpx.AsyncClient, login: str, password: str = PASSWORD
) -> dict[str, Any]:
    answer = await browser.post("/api/auth/login", json={"login": login, "password": password})
    assert answer.status_code == 200, answer.text
    me: dict[str, Any] = answer.json()
    browser.headers[CSRF_HEADER] = me["csrf_token"]
    return me


@asynccontextmanager
async def open_site(database_url: str) -> AsyncIterator[Site]:
    app = create_app(
        Settings(
            database_url=SecretStr(database_url),
            secret_key=SecretStr("k" * 32),
            tms_base_url="http://tms.test",
        )
    )
    site = Site(app, ManualClock(MONDAY))
    app.dependency_overrides[system_clock] = lambda: site.clock
    async with app.router.lifespan_context(app):
        yield site
        for browser in site._browsers:
            await browser.aclose()
