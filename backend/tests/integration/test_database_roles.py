"""The role the API and worker use can do its work and cannot touch the rules or the past.

This runs the real migration step of a deployment: deploy/db/migrate.py.
"""

import asyncio
import os
import subprocess
import sys
from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager
from pathlib import Path

import pytest
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import create_async_engine

BACKEND = Path(__file__).resolve().parents[2]
OWNER, APP = "secondknock_owner", "secondknock_app"
PASSWORD = "test-only"
NORMAL_WORK = [
    """INSERT INTO tenants (id, kind, opt_out_scope)
        VALUES (md5('t')::uuid, 'demo', 'shipment')""",
    """INSERT INTO shipments (id, tenant_id, awb, status, read_at)
        VALUES (md5('s')::uuid, md5('t')::uuid, 'TEST1001', 'ndr', now())""",
    """INSERT INTO timeline_events (id, tenant_id, shipment_id, actor, kind)
        VALUES (gen_random_uuid(), md5('t')::uuid, md5('s')::uuid, 'bot', 'contacted')""",
    """INSERT INTO rate_limits (id, tenant_id, key_fingerprint, kind, expires_at)
        VALUES (gen_random_uuid(), md5('t')::uuid, repeat('ab', 32), 'customer', now())""",
    "SELECT * FROM timeline_events",
    "SELECT version_num FROM alembic_version",
    "UPDATE shipments SET status = 'booked'",
    "DELETE FROM rate_limits",
    "DELETE FROM sessions",
]


def run(url: str, *statements: str) -> None:
    async def execute() -> None:
        engine = create_async_engine(url, isolation_level="AUTOCOMMIT")
        try:
            async with engine.connect() as connection:
                for statement in statements:
                    await connection.execute(text(statement))
        finally:
            await engine.dispose()

    asyncio.run(execute())


def as_role(url: str, role: str) -> str:
    changed = make_url(url).set(username=role, password=PASSWORD)
    return changed.render_as_string(hide_password=False)


def migrate_as_owner(url: str) -> None:
    environment = os.environ | {"DATABASE_URL": as_role(url, OWNER)}
    script = BACKEND.parent / "deploy" / "db" / "migrate.py"
    subprocess.run([sys.executable, script], cwd=BACKEND, env=environment, check=True)


@pytest.fixture(scope="module")
def app_url(empty_database: Callable[[], AbstractContextManager[str]]) -> Iterator[str]:
    server = os.environ["TEST_DATABASE_URL"]
    run(server, *(f"CREATE ROLE {role} LOGIN PASSWORD '{PASSWORD}'" for role in (OWNER, APP)))
    try:
        with empty_database() as url:
            run(url, f"ALTER DATABASE {make_url(url).database} OWNER TO {OWNER}")
            migrate_as_owner(url)
            # The second release runs the same step again.
            migrate_as_owner(url)
            yield as_role(url, APP)
    finally:
        run(server, *(f"DROP ROLE {role}" for role in (OWNER, APP)))


def test_the_app_role_can_do_its_normal_work(app_url: str) -> None:
    run(app_url, *NORMAL_WORK)


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE timeline_events SET kind = 'changed'",
        "DELETE FROM timeline_events",
        "TRUNCATE timeline_events",
        "DROP TRIGGER timeline_events_append_only ON timeline_events",
        "ALTER TABLE timeline_events DISABLE TRIGGER ALL",
        "DROP TABLE timeline_events",
        "DROP FUNCTION refuse_timeline_change CASCADE",
        "SET session_replication_role = replica",
        "ALTER TABLE shipments ADD COLUMN extra text",
        "DROP TABLE shipments",
        "CREATE TABLE extra (id int)",
        "TRUNCATE tenants CASCADE",
        "UPDATE alembic_version SET version_num = '0000'",
        f"SET ROLE {OWNER}",
        "CREATE ROLE extra",
    ],
)
def test_the_app_role_cannot_change_the_rules_or_the_past(app_url: str, statement: str) -> None:
    with pytest.raises(DBAPIError) as refused:
        run(app_url, statement)
    # 42501 is "insufficient privilege": the role is stopped before any trigger.
    assert getattr(refused.value.orig, "sqlstate", None) == "42501"


def test_even_the_owner_cannot_rewrite_the_timeline(app_url: str) -> None:
    with pytest.raises(DBAPIError, match="append-only"):
        run(as_role(app_url, OWNER), "DELETE FROM timeline_events")
