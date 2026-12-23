"""Rules the database enforces, whatever the code above it does."""

import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from secondknock.db.engine import session_factory
from secondknock.db.models import (
    Conversation,
    Message,
    NdrEvent,
    OptOut,
    OutboxWrite,
    Shipment,
    Tenant,
    TimelineEvent,
    Timer,
)

NOW = datetime(2026, 12, 21, 10, 0, tzinfo=UTC)
HASH = "ab" * 32


@dataclass
class Case:
    """One tenant with one shipment and one conversation."""

    session: AsyncSession
    tenant: Tenant
    shipment: Shipment
    conversation: Conversation

    async def refuses(self, row: object, constraint: str) -> None:
        with pytest.raises(IntegrityError, match=constraint):
            async with self.session.begin_nested():
                self.session.add(row)

    async def accepts(self, row: object) -> None:
        async with self.session.begin_nested():
            self.session.add(row)

    def write(self, **values: Any) -> OutboxWrite:
        defaults = {
            "tenant_id": self.tenant.id,
            "conversation_id": self.conversation.id,
            "shipment_id": self.shipment.id,
            "decision_id": uuid.uuid4(),
            "position": 0,
            "op": "rto",
            "payload": {},
        }
        return OutboxWrite(**defaults | values)

    def message(self, **values: Any) -> Message:
        defaults = {
            "tenant_id": self.tenant.id,
            "conversation_id": self.conversation.id,
            "author": "customer",
            "text": "hello",
        }
        return Message(**defaults | values)


async def add_case(session: AsyncSession) -> Case:
    tenant = Tenant(id=uuid.uuid4(), kind="demo", opt_out_scope="shipment")
    session.add(tenant)
    await session.flush()
    shipment = Shipment(
        id=uuid.uuid4(), tenant_id=tenant.id, awb="DLVTEST100001", status="NDR", read_at=NOW
    )
    session.add(shipment)
    await session.flush()
    conversation = Conversation(
        tenant_id=tenant.id,
        shipment_id=shipment.id,
        channel="web_chat",
        lifecycle="awaiting_customer",
        reason="OTHER",
        language="en",
        facts={},
    )
    session.add(conversation)
    await session.flush()
    return Case(session, tenant, shipment, conversation)


@pytest.fixture
async def session(engine: AsyncEngine) -> AsyncIterator[AsyncSession]:
    async with session_factory(engine)() as session:
        yield session


@pytest.fixture
async def case(session: AsyncSession) -> Case:
    return await add_case(session)


async def test_an_ndr_is_stored_once_per_tenant(case: Case) -> None:
    def event(owner: Case) -> NdrEvent:
        return NdrEvent(
            tenant_id=owner.tenant.id,
            shipment_id=owner.shipment.id,
            ndr_id="NDR1",
            reason="OTHER",
            is_open=True,
            source="poll",
        )

    await case.accepts(event(case))
    await case.refuses(event(case), "uq_ndr_events_tenant_id_ndr_id")
    await case.accepts(event(await add_case(case.session)))


async def test_a_message_sent_twice_is_stored_once(case: Case) -> None:
    await case.accepts(case.message(client_message_id="m1"))
    await case.refuses(
        case.message(client_message_id="m1"), "uq_messages_conversation_id_client_message_id"
    )
    # Our own messages have no client ID and must not block each other.
    await case.accepts(case.message(author="bot"))
    await case.accepts(case.message(author="bot"))


@pytest.mark.parametrize("state", ["in_flight", "unknown"])
async def test_one_unsettled_write_per_shipment(case: Case, state: str) -> None:
    first = case.write(state=state)
    await case.accepts(first)
    await case.accepts(case.write(state="queued"))
    await case.accepts(case.write(state="queued"))
    for second in ("in_flight", "unknown"):
        await case.refuses(case.write(state=second), "uq_outbox_one_in_flight")
    first.state = "settled"
    await case.session.flush()
    await case.accepts(case.write(state="in_flight"))


async def test_a_key_is_never_used_for_two_writes(case: Case) -> None:
    key = uuid.uuid4()
    await case.accepts(case.write(idempotency_key=key))
    await case.refuses(case.write(idempotency_key=key), "uq_outbox_idempotency_key")


async def test_a_row_cannot_point_to_another_tenants_row(case: Case) -> None:
    other = await add_case(case.session)
    await case.refuses(case.write(shipment_id=other.shipment.id), "fk_outbox_tenant_id_shipment_id")
    await case.refuses(
        case.message(conversation_id=other.conversation.id),
        "fk_messages_tenant_id_conversation_id",
    )


async def test_values_outside_our_lists_are_refused(case: Case) -> None:
    await case.refuses(case.write(op="refund"), "ck_outbox_op")
    await case.refuses(case.write(state="failed"), "ck_outbox_state")
    await case.refuses(case.message(author="robot"), "ck_messages_author")


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE timeline_events SET kind = 'changed'",
        "DELETE FROM timeline_events",
        "TRUNCATE timeline_events",
    ],
)
async def test_the_timeline_only_grows(case: Case, statement: str) -> None:
    await case.accepts(
        TimelineEvent(
            tenant_id=case.tenant.id, shipment_id=case.shipment.id, actor="bot", kind="contacted"
        )
    )
    with pytest.raises(DBAPIError, match="append-only"):
        async with case.session.begin_nested():
            await case.session.execute(text(statement))


async def test_an_opt_out_names_one_target_and_never_a_phone(case: Case) -> None:
    def opt_out(**values: Any) -> OptOut:
        return OptOut(tenant_id=case.tenant.id, **values)

    await case.refuses(opt_out(scope="person"), "ck_opt_outs_one_target")
    await case.refuses(
        opt_out(scope="person", phone_hash=HASH, shipment_id=case.shipment.id),
        "ck_opt_outs_one_target",
    )
    await case.refuses(opt_out(scope="person", phone_hash="9000000001"), "ck_opt_outs_phone_hash")
    await case.accepts(opt_out(scope="person", phone_hash=HASH))
    await case.refuses(opt_out(scope="person", phone_hash=HASH), "uq_opt_outs_tenant_id_phone_hash")
    await case.accepts(opt_out(scope="shipment", shipment_id=case.shipment.id))


async def test_a_submitted_key_needs_an_expiry(case: Case) -> None:
    def tenant(**values: Any) -> Tenant:
        return Tenant(kind="evaluation", opt_out_scope="shipment", **values)

    await case.refuses(tenant(tms_key_encrypted=b"x"), "ck_tenants_submitted_key_expires")
    later = NOW + timedelta(hours=24)
    fingerprint = uuid.uuid4().hex * 2
    await case.accepts(
        tenant(tms_key_encrypted=b"x", tms_key_delete_after=later, key_fingerprint=fingerprint)
    )
    await case.refuses(tenant(key_fingerprint=fingerprint), "uq_tenants_kind_key_fingerprint")


async def test_one_waiting_timer_of_each_kind(case: Case) -> None:
    def timer(**values: Any) -> Timer:
        return Timer(
            tenant_id=case.tenant.id, conversation_id=case.conversation.id, due_at=NOW, **values
        )

    await case.accepts(timer(kind="reminder", fired_at=NOW))
    await case.accepts(timer(kind="reminder"))
    await case.refuses(timer(kind="reminder"), "uq_timers_one_waiting")
    await case.accepts(timer(kind="handover"))


async def test_conversation_ids_are_long_and_random(case: Case) -> None:
    other = await add_case(case.session)
    assert len(case.conversation.id) == 43
    assert case.conversation.id != other.conversation.id


async def test_a_failed_statement_does_not_quote_its_values(case: Case) -> None:
    canary = "CANARY-LANE-7"
    fails = text("SELECT CAST(:line AS text), 1 / length(CAST(:nothing AS text))")
    with pytest.raises(DBAPIError, match="division by zero") as caught:
        await case.session.execute(fails, {"line": canary, "nothing": ""})
    assert canary not in str(caught.value)
