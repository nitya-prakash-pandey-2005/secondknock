"""Ready means: the database answers and its tables are new enough for this code."""

import asyncio
from collections.abc import Callable
from contextlib import AbstractContextManager

import httpx
import pytest
from pydantic import SecretStr
from sqlalchemy import text

from secondknock.api.app import create_app
from secondknock.config import Settings
from secondknock.db.engine import create_engine

type NewDatabase = Callable[[], AbstractContextManager[str]]


async def readiness(database_url: str) -> int:
    app = create_app(
        Settings(
            database_url=SecretStr(database_url),
            secret_key=SecretStr("k" * 32),
            tms_base_url="http://tms.test",
        )
    )
    transport = httpx.ASGITransport(app)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=transport, base_url="http://api.test") as browser,
    ):
        return (await browser.get("/readyz")).status_code


async def set_revision(database_url: str, revision: str | None) -> None:
    engine = create_engine(database_url)
    async with engine.begin() as connection:
        await connection.execute(text("DELETE FROM alembic_version"))
        if revision:
            insert = text("INSERT INTO alembic_version VALUES (:revision)")
            await connection.execute(insert, {"revision": revision})
    await engine.dispose()


def test_ready_only_when_migrated(
    empty_database: NewDatabase, migrate: Callable[[str, str], None]
) -> None:
    with empty_database() as url:
        assert asyncio.run(readiness(url)) == 503
        migrate(url, "head")
        assert asyncio.run(readiness(url)) == 200
        asyncio.run(set_revision(url, None))
        assert asyncio.run(readiness(url)) == 503


def test_an_older_release_stays_ready_after_a_rollback(
    empty_database: NewDatabase, migrate: Callable[[str, str], None]
) -> None:
    """Going back starts the old code on the tables the new release already changed."""
    with empty_database() as url:
        migrate(url, "head")
        asyncio.run(set_revision(url, "from_a_newer_release"))
        assert asyncio.run(readiness(url)) == 200


def test_behind_the_code_is_not_ready(database_url: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """There is one migration today, so the newer one this code expects is made up."""
    monkeypatch.setattr("secondknock.api.app._newest_revision", lambda scripts: "9999")
    assert asyncio.run(readiness(database_url)) == 503
