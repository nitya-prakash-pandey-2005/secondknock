"""The desk stays quick with 50,000 conversations: its queries go through an index."""

import re
import time
import uuid
from collections.abc import AsyncIterator, Callable, Iterator
from contextlib import AbstractContextManager
from typing import Any

import pytest
from sqlalchemy import event, text

from integration.desk_support import DESK, Team, browser_of
from integration.signing_in import Site, open_site
from integration.stream import open_stream
from secondknock.api.access import COOKIE
from secondknock.db.models import Role, Tenant

MANY = 50_000
# Users, sessions and brands are so few that reading them all is right.
_READS_A_WHOLE_TABLE = re.compile(
    r"Seq Scan on (?:conversations|messages|shipments|timeline_events|decisions|outbox)"
)
# Each table in one statement. One conversation in a hundred waits for a person, and there are
# four messages, four timeline entries and one courier action for each.
FILL = """
INSERT INTO shipments (id, tenant_id, awb, status, customer_name, read_at)
SELECT gen_random_uuid(), CAST(:tenant AS uuid), 'TEST' || n, 'NDR', 'Test Customer', now()
FROM generate_series(1, CAST(:many AS int)) n;
INSERT INTO conversations (id, tenant_id, shipment_id, channel, lifecycle, reason, language,
                           facts, created_at, updated_at)
SELECT lpad(substr(awb, 5), 43, '0'), tenant_id, id, 'web_chat',
       CASE WHEN substr(awb, 5)::int % 100 = 0 THEN 'handed_over'
            WHEN substr(awb, 5)::int % 10 = 0 THEN 'awaiting_customer' ELSE 'done' END,
       'OTHER', 'en', '{}', now() - substr(awb, 5)::int * interval '1 minute',
       now() - substr(awb, 5)::int * interval '1 minute'
FROM shipments;
INSERT INTO messages (id, tenant_id, conversation_id, author, text, created_at)
SELECT gen_random_uuid(), tenant_id, id, CASE WHEN n % 2 = 1 THEN 'bot' ELSE 'customer' END,
       'yes', created_at + n * interval '1 second'
FROM conversations, generate_series(1, 4) n;
INSERT INTO timeline_events (id, tenant_id, shipment_id, conversation_id, actor, kind, at)
SELECT gen_random_uuid(), tenant_id, shipment_id, id, 'bot', 'message_sent',
       created_at + n * interval '1 second'
FROM conversations, generate_series(1, 4) n;
INSERT INTO decisions (id, tenant_id, conversation_id, message_id, understood_by, replies)
SELECT gen_random_uuid(), m.tenant_id, m.conversation_id, m.id, 'rule', '{}'
FROM messages m JOIN conversations c ON c.id = m.conversation_id
WHERE m.created_at = c.created_at + interval '4 seconds';
INSERT INTO outbox (id, tenant_id, conversation_id, shipment_id, decision_id, position, op,
                    payload, idempotency_key, state, finished_at)
SELECT gen_random_uuid(), d.tenant_id, c.id, c.shipment_id, d.id, 0, 'reattempt', '{}',
       gen_random_uuid(), 'settled', now()
FROM decisions d JOIN conversations c ON c.id = d.conversation_id;
"""


@pytest.fixture
def big_database(
    empty_database: Callable[[], AbstractContextManager[str]],
    migrate: Callable[[str, str], None],
) -> Iterator[str]:
    with empty_database() as url:
        migrate(url, "head")
        yield url


@pytest.fixture
async def team(big_database: str) -> AsyncIterator[Team]:
    async with open_site(big_database) as site:
        tenant = Tenant(id=uuid.uuid4(), kind="pilot", opt_out_scope="shipment")
        team = Team(site, tenant.id, uuid.uuid4())
        await team.add(tenant)
        async with site.sessions.begin() as db:
            for statement in FILL.split(";\n")[:-1]:
                values = {"tenant": tenant.id, "many": MANY}
                used = {name: v for name, v in values.items() if f":{name}" in statement}
                await db.execute(text(statement), used)
        engine = site.app.state.engine.execution_options(isolation_level="AUTOCOMMIT")
        async with engine.connect() as connection:
            await connection.execute(text("VACUUM ANALYZE"))
        yield team


async def test_every_page_of_the_desk_is_quick(team: Team) -> None:
    site: Site = team.site
    sent: list[tuple[str, Any]] = []

    def remember(connection: Any, cursor: Any, statement: str, values: Any, *rest: Any) -> None:
        sent.append((statement, values))

    async def ask(path: str) -> Any:
        sent.clear()
        started = time.monotonic()
        answer = await browser.get(f"{DESK}/{path}")
        assert answer.status_code == 200, answer.text
        # Far above what it needs, because the machine that runs this may be busy.
        assert time.monotonic() - started < 3, path
        return answer.json()

    async def plans(*, without: str = "\0") -> str:
        """How Postgres runs what was just sent. Fails if it reads a big table from end to end."""
        found = []
        async with site.app.state.engine.connect() as connection:
            for statement, values in [*sent]:
                if statement.startswith("SELECT") and without not in statement:
                    explained = await connection.exec_driver_sql(f"EXPLAIN {statement}", values)
                    found += [statement, *explained.scalars()]
        plan = "\n".join(found)
        assert plan
        assert not _READS_A_WHOLE_TABLE.search(plan), plan
        return plan

    user = await team.user(Role.VIEWER)
    browser = await browser_of(site, user)
    event.listen(site.app.state.engine.sync_engine, "before_cursor_execute", remember)

    first = await ask("conversations")
    assert first["counts"] == {"needs_human": 500, "active": 4_500, "done": 45_000}
    # The counts have to look at every conversation of the tenant. Everything else has not.
    plan = await plans(without="count(")
    assert "ix_conversations_needs_human" in plan

    others = await ask("conversations?needs_human=false")
    plan = await plans(without="count(")
    assert "ix_conversations_newest" in plan

    await ask(f"conversations?cursor={others['next_cursor']}")
    plan = await plans(without="count(")
    assert "ix_conversations_newest" in plan

    waiting = await ask("conversations?needs_human=true")
    assert len(waiting["items"]) == 50
    plan = await plans(without="count(")
    assert "ix_conversations_needs_human" in plan

    detail = await ask(f"conversations/{first['items'][0]['ref']}")
    assert len(detail["messages"]) == 4
    assert len(detail["receipts"]) == 1
    await plans()

    # These read whole tables of one tenant, and still have to answer in time.
    await ask("conversations?awb=4999")
    await ask("conversations?outcome=booked&from=2020-01-01")
    await ask("overview")
    await ask("metrics")

    sent.clear()
    headers = {"Cookie": f"{COOKIE}={browser.cookies[COOKIE]}", "Last-Event-ID": "199000"}
    async with open_stream(site.app, f"{DESK}/events", headers) as page:
        assert page.numbers[-1] == 4 * MANY
    await plans()
