"""The migrations: up from empty, down to empty, and equal to the models."""

import asyncio
from collections.abc import Callable
from contextlib import AbstractContextManager

from sqlalchemy import text

from secondknock.db.engine import create_engine
from secondknock.db.models import Base

type NewDatabase = Callable[[], AbstractContextManager[str]]
type Migrate = Callable[[str, str], None]

SPEC_TABLES = {
    *("tenants", "brands", "users", "sessions", "shipments", "ndr_events", "conversations"),
    *("messages", "decisions", "outbox", "timeline_events", "opt_outs", "timers", "llm_calls"),
    *("rate_limits", "eval_runs", "calls", "speech_calls", "telegram_links"),
}

# What Postgres really has, not what a tool thinks it has: Alembic's own comparison does not
# look at check constraints.
COLUMNS = """
    SELECT table_name, column_name, data_type, udt_name, is_nullable, column_default,
           identity_generation, numeric_precision, numeric_scale
    FROM information_schema.columns
    WHERE table_schema = 'public' AND table_name <> 'alembic_version'
"""
CONSTRAINTS = """
    SELECT conrelid::regclass::text, conname, pg_get_constraintdef(oid)
    FROM pg_constraint
    WHERE connamespace = 'public'::regnamespace AND conrelid::regclass::text <> 'alembic_version'
"""
INDEXES = """
    SELECT tablename, indexname, indexdef FROM pg_indexes
    WHERE schemaname = 'public' AND tablename <> 'alembic_version'
"""


def rows(url: str, query: str) -> set[tuple[object, ...]]:
    async def run() -> set[tuple[object, ...]]:
        engine = create_engine(url)
        async with engine.connect() as connection:
            found = {tuple(row) for row in await connection.execute(text(query))}
        await engine.dispose()
        return found

    return asyncio.run(run())


def create_from_models(url: str) -> None:
    async def run() -> None:
        engine = create_engine(url)
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        await engine.dispose()

    asyncio.run(run())


def test_the_migration_builds_exactly_the_models(
    empty_database: NewDatabase, migrate: Migrate
) -> None:
    with empty_database() as migrated, empty_database() as modelled:
        migrate(migrated, "head")
        create_from_models(modelled)
        for query in (COLUMNS, CONSTRAINTS, INDEXES):
            built = rows(migrated, query)
            assert built
            assert built == rows(modelled, query)


def test_down_removes_everything_and_up_works_again(
    empty_database: NewDatabase, migrate: Migrate
) -> None:
    left = """
        SELECT relname FROM pg_class WHERE relnamespace = 'public'::regnamespace
        UNION SELECT proname FROM pg_proc WHERE pronamespace = 'public'::regnamespace
    """
    with empty_database() as url:
        migrate(url, "head")
        migrate(url, "base")
        assert rows(url, left) == {("alembic_version",), ("alembic_version_pkc",)}
        migrate(url, "head")
        assert {table for table, *_ in rows(url, COLUMNS)} == SPEC_TABLES


def test_every_table_has_a_tenant_and_every_time_a_zone(database_url: str) -> None:
    columns = rows(database_url, COLUMNS)
    tenants = {table for table, column, *_ in columns if column == "tenant_id"}
    assert tenants == SPEC_TABLES - {"tenants"}
    nullable = {row[:2] for row in columns if row[1] == "tenant_id" and row[4] == "YES"}
    assert nullable == set()
    assert "timestamp without time zone" not in {row[2] for row in columns}


def test_no_column_can_hold_a_readable_phone(database_url: str) -> None:
    names = {column for _, column, *_ in rows(database_url, COLUMNS) if "phone" in str(column)}
    assert names == {"phone_hash"}
