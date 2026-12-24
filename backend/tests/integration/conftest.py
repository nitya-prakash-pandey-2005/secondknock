"""A migrated database for each test file. Without Postgres these tests fail, never skip."""

import asyncio
import os
import uuid
from collections.abc import AsyncIterator, Callable, Iterator
from contextlib import AbstractContextManager, contextmanager
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from integration.support import STAGE
from secondknock.db.engine import create_engine
from tms_simulator.server import serve

BACKEND = Path(__file__).resolve().parents[2]


def _admin(statement: str) -> None:
    async def run() -> None:
        url = os.environ.get("TEST_DATABASE_URL")
        if not url:
            pytest.fail("TEST_DATABASE_URL is not set: these tests need a Postgres server")
        engine = create_async_engine(url, isolation_level="AUTOCOMMIT")
        async with engine.connect() as connection:
            await connection.execute(text(statement))
        await engine.dispose()

    asyncio.run(run())


@contextmanager
def _empty_database() -> Iterator[str]:
    name = f"test_{uuid.uuid4().hex}"
    _admin(f"CREATE DATABASE {name}")
    try:
        url = make_url(os.environ["TEST_DATABASE_URL"]).set(database=name)
        yield url.render_as_string(hide_password=False)
    finally:
        _admin(f"DROP DATABASE {name} WITH (FORCE)")


@pytest.fixture(scope="session")
def empty_database() -> Callable[[], AbstractContextManager[str]]:
    return _empty_database


@pytest.fixture(scope="session")
def migrate() -> Callable[[str, str], None]:
    """Move a database to a revision. "base" removes everything."""

    def run(url: str, revision: str) -> None:
        config = Config(BACKEND / "alembic.ini")
        config.attributes["url"] = url
        move = command.downgrade if revision == "base" else command.upgrade
        move(config, revision)

    return run


# One for each file: the demo company that one file makes must not surprise the next one.
@pytest.fixture(scope="module")
def database_url(migrate: Callable[[str, str], None]) -> Iterator[str]:
    with _empty_database() as url:
        migrate(url, "head")
        yield url


@pytest.fixture(scope="session", autouse=True)
def real_port() -> Iterator[None]:
    with serve(STAGE) as STAGE.url:
        yield


@pytest.fixture
async def engine(database_url: str) -> AsyncIterator[AsyncEngine]:
    engine = create_engine(database_url)
    yield engine
    await engine.dispose()
