"""What customers told us is deleted after a time, or when they ask. What we did for them stays."""

import json
import uuid
from collections.abc import AsyncIterator, Callable
from contextlib import AbstractAsyncContextManager
from datetime import UTC, datetime, timedelta
from functools import partial
from typing import Any

import pytest
from sqlalchemy import select, text, update
from sqlalchemy.ext.asyncio import AsyncEngine

from integration.desk_support import DESK, add_team
from integration.engine_support import (
    ADDRESS_TEXT,
    BOOK_TOMORROW,
    NEW_ADDRESS,
    STOPPED,
    Shop,
    open_shop,
)
from integration.outbox_support import always
from integration.signing_in import open_site
from integration.test_chat_api import CHAT, code, open_chat, say, send
from integration.worker_support import Office, open_office
from secondknock.admin import AdminError, forget
from secondknock.contracts import WriteOp
from secondknock.conversation import forget as module
from secondknock.conversation.forget import NotFinished, forget_old, forget_parcel
from secondknock.conversation.ledger import DatabaseLedger
from secondknock.db.engine import session_factory
from secondknock.db.models import (
    DELETED_TEXT,
    Conversation,
    LlmCall,
    Message,
    NdrSource,
    OutboxWrite,
    Role,
    Shipment,
    TelegramLink,
    Tenant,
)
from secondknock.understanding.llm_ledger import LlmCall as Call
from secondknock.understanding.llm_ledger import Outcome, ProviderName
from secondknock.workers.main import JobName
from tms_simulator.faults import Fault

type OpenShop = Callable[..., AbstractAsyncContextManager[Shop]]
type OpenOffice = Callable[..., AbstractAsyncContextManager[Office]]

A_DAY = 24 * 60
# Of the shipment, of the new address, and a word that only the customer has used.
OLD_ADDRESS = ("Test Customer", "Example Street", "560038")
PRIVATE = (*OLD_ADDRESS, "Example Heights", "MG Road", "City Mall", "400021", "quuxley")


@pytest.fixture
def shops(engine: AsyncEngine, database_url: str) -> OpenShop:
    return partial(open_shop, engine, database_url, reason_code="ADDRESS_ISSUE")


@pytest.fixture
def offices(engine: AsyncEngine, database_url: str) -> OpenOffice:
    return partial(open_office, engine, database_url, reason_code="ADDRESS_ISSUE")


@pytest.fixture
async def shop(shops: OpenShop) -> AsyncIterator[Shop]:
    async with shops() as shop:
        yield shop


async def rows_of(db: AsyncEngine, tenant_id: uuid.UUID) -> str:
    """Every row of every table that belongs to this tenant, as text."""
    rows: list[str] = []
    async with db.connect() as connection:
        tables = await connection.scalars(
            text("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")
        )
        for table in tables.all():
            found = await connection.scalars(
                text(f"SELECT t::text FROM {table} t WHERE t::text LIKE :mine"),  # noqa: S608
                {"mine": f"%{tenant_id}%"},
            )
            rows += found.all()
    return "\n".join(rows)


def left(rows: str) -> list[str]:
    return [word for word in PRIVATE if word.casefold() in rows.casefold()]


async def talk(shop: Shop, chat: str) -> None:
    """A new address and a new day, both confirmed by the courier."""
    for words in (ADDRESS_TEXT, "yes", "tomorrow evening", "yes", "thanks, says quuxley"):
        await shop.chat(chat, words)
    assert [op for op, _ in shop.done] == ["address", "reattempt"]


async def forget_now(shop: Shop) -> int:
    """As if a long time had passed. Postgres stamps the rows with its own, real clock."""
    now = datetime.now(UTC)
    return await forget_old(session_factory(shop.db), now + timedelta(days=1), now)


async def test_the_worker_deletes_it_after_the_days_in_the_settings(offices: OpenOffice) -> None:
    async with offices() as office:
        worker = office.new_worker(keep_customer_data_days=30)
        assert JobName.OLD_TEXTS in [job.name for job in worker.jobs()]
        await worker.newest()
        [row] = await office.conversations(office.shop.awb)
        await talk(office.shop, row.id)

        await office.wait(30 * A_DAY - 5)
        await worker.delete_old_texts()
        # The courier has the new address, so ours is that one too.
        told = [word for word in PRIVATE if word not in ("Example Street", "560038")]
        assert left(await rows_of(office.db, office.tenant_id)) == told

        # Not `wait`, which would make the case new again.
        office.set_clock(office.now + timedelta(minutes=10))
        await worker.delete_old_texts()
        assert left(await rows_of(office.db, office.tenant_id)) == []


async def test_what_we_did_for_them_stays(shop: Shop) -> None:
    tenant = await shop.our_tenant()
    chat = await shop.open_chat(tenant)
    await talk(shop, chat)
    async with session_factory(shop.db)() as session:
        mine = OutboxWrite.conversation_id == chat
        query = select(OutboxWrite).where(mine).order_by(OutboxWrite.seq)
        before = list(await session.scalars(query))
    row, kinds = await shop.row(chat), [event.kind for event in await shop.events(chat)]
    await forget_now(shop)

    async with session_factory(shop.db)() as session:
        after = list(await session.scalars(query))
    assert before[0].payload == NEW_ADDRESS
    assert [write.payload for write in after] == [{}, BOOK_TOMORROW[1]]
    for old, new in zip(before, after, strict=True):
        same = ("op", "state", "idempotency_key", "confirmation", "finished_at", "attempts")
        assert [getattr(old, name) for name in same] == [getattr(new, name) for name in same]
    assert [event.kind for event in await shop.events(chat)] == [*kinds, "texts_deleted"]
    now = await shop.row(chat)
    # An old case does not come back to the top of the desk's list.
    assert (now.updated_at, now.lifecycle) == (row.updated_at, row.lifecycle)
    assert now.closed_at
    assert now.facts == {name: v for name, v in row.facts.items() if name not in NEW_ADDRESS}


async def test_a_second_time_changes_nothing(shop: Shop) -> None:
    chat = await shop.open_chat(await shop.our_tenant())
    await talk(shop, chat)
    await forget_now(shop)
    version, events = (await shop.row(chat)).version, len(await shop.events(chat))
    assert await forget_now(shop) == 0
    assert ((await shop.row(chat)).version, len(await shop.events(chat))) == (version, events)


async def test_a_stop_still_holds_for_the_next_parcel(shop: Shop) -> None:
    tenant = await shop.our_tenant(scope="person")
    chat = await shop.open_chat(tenant)
    assert await shop.chat(chat, "STOP") == [STOPPED]
    await forget_now(shop)
    assert left(await rows_of(shop.db, tenant)) == []

    second = await shop.open_chat(tenant, shop.new_shipment(phone="9000000001"))
    assert (await shop.row(second)).lifecycle == "opted_out"
    assert await shop.count(Message, Message.conversation_id == second) == 0


async def test_a_stop_in_a_case_that_is_over_counts_and_is_deleted_later(shop: Shop) -> None:
    tenant = await shop.our_tenant(scope="person")
    chat = await shop.open_chat(tenant)
    await talk(shop, chat)
    await forget_now(shop)
    await shop.chat(chat, "STOP. Never write to quuxley again")
    assert (await shop.row(chat)).lifecycle == "opted_out"
    assert [op for op, _ in shop.done] == ["address", "reattempt", "opt-out"]
    assert left(await rows_of(shop.db, tenant)) == ["quuxley"]
    await forget_now(shop)
    assert left(await rows_of(shop.db, tenant)) == []


async def test_a_write_on_its_way_keeps_its_address(shop: Shop) -> None:
    tenant = await shop.our_tenant()
    chat = await shop.open_chat(tenant)
    await shop.chat(chat, ADDRESS_TEXT)
    shop.faults(always(Fault.ERROR_BEFORE))
    await shop.chat(chat, "yes")
    assert await shop.count_open(chat) == 1
    sessions, now = session_factory(shop.db), datetime.now(UTC)
    before = await rows_of(shop.db, tenant)
    await forget_now(shop)
    with pytest.raises(NotFinished):
        await forget_parcel(sessions, tenant, shop.awb, now)
    assert await rows_of(shop.db, tenant) == before

    shop.faults()
    await shop.worker(2)
    assert shop.done == [("address", NEW_ADDRESS)]
    await forget_now(shop)
    assert left(await rows_of(shop.db, tenant)) == []


async def test_a_new_failure_of_the_same_parcel_starts_afresh(offices: OpenOffice) -> None:
    async with offices() as office:
        event = await office.event(office.shop.awb)
        take = partial(office.worker.intake.take, office.tenant_id, source=NdrSource.POLL)
        await take([event])
        [old] = await office.conversations(office.shop.awb)
        await office.shop.chat(old.id, "wait, says quuxley")
        await office.wait(91 * A_DAY)
        await office.worker.delete_old_texts()
        assert left(await rows_of(office.db, office.tenant_id)) == []
        again = event.model_copy(update={"ndr_id": "NDRAGAIN", "attempted_at": office.now})
        await take([again])
        await office.worker.delete_old_texts()

        first, second = await office.conversations(office.shop.awb)
        assert (first.id, first.forgotten_at is None) == (old.id, False)
        assert second.forgotten_at is second.closed_at is None
        # The new case needs the address that the courier has just told us.
        assert left(await rows_of(office.db, office.tenant_id)) == list(OLD_ADDRESS)
        assert await office.shop.chat(second.id, "tomorrow evening")


async def test_many_old_cases_go_in_small_steps(
    shop: Shop, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(module, "BATCH", 2)
    await forget_now(shop)  # What other tests left behind.
    tenant = await shop.our_tenant()
    chats = [await shop.open_chat(tenant, shop.new_shipment()) for _ in range(5)]
    assert await forget_now(shop) == 5
    assert all([(await shop.row(chat)).forgotten_at for chat in chats])
    assert left(await rows_of(shop.db, tenant)) == []


async def test_the_customer_s_page_after_that(offices: OpenOffice) -> None:
    async with offices() as office:
        chat = await open_chat(office, reason="ADDRESS_ISSUE")
        chat = await say(office, chat["id"], ADDRESS_TEXT)
        await office.wait(91 * A_DAY)
        await office.worker.delete_old_texts()
        page = (await office.shop.browser.get(f"{CHAT}/{chat['id']}")).json()
        assert {message["text"] for message in page["messages"]} == {DELETED_TEXT}
        assert len(page["messages"]) == len(chat["messages"])
        assert page["ended"] is True
        assert left(json.dumps(page)) == []
        assert code(await send(office, chat["id"], "yes")) == (409, "conversation_ended")


async def test_every_place_that_can_hold_a_word_of_the_customer(database_url: str) -> None:
    """Each table with a text that somebody has told us, also those that a talk seldom fills."""
    async with open_site(database_url) as site:
        team = await add_team(site)
        address = {"line1": "Example Heights", "landmark": "City Mall", "pincode": "400021"}
        write = {"op": "address", "payload": address, "said": address}
        row = await team.conversation(
            shipment={"customer_name": "Test Customer"} | address,
            facts={"on_date": None, "slot": None, "attempt_disputed": True} | address,
            pending={"decision_id": None, "writes": [write]},
            lifecycle="handed_over",
            handover_reason="asked_for_human",
        )
        yes = await team.message(row, "customer", "quuxley", client_message_id="quuxley-1")
        reply = {"key": "detail_address", "params": {"address": "MG Road, 400021"}}
        saved = await team.write(
            row, WriteOp.ADDRESS, address | {"city": "Mumbai"}, yes=yes, reported_at=yes.created_at
        )
        async with site.sessions.begin() as session:
            await session.execute(
                text("UPDATE decisions SET replies = CAST(:replies AS jsonb) WHERE id = :id"),
                {
                    "replies": json.dumps({"on_settled": [reply], "on_unresolved": [reply]}),
                    "id": saved.decision_id,
                },
            )
        await team.llm_call(row, "0.1")
        async with site.sessions.begin() as session:
            await session.execute(
                update(LlmCall)
                .where(LlmCall.conversation_id == row.id)
                .values(masked_text="quuxley", answer={"note": "quuxley"})
            )
        await team.add(
            TelegramLink(
                tenant_id=team.tenant_id,
                conversation_id=row.id,
                chat_hash="ab" * 32,
                chat_box=b"quuxley",
            )
        )
        browser = await team.browser(Role.VIEWER)
        path = f"{DESK}/conversations/{row.ref}"
        assert (await browser.get(path)).json()["handover_reason"] == "asked_for_human"

        db = site.app.state.engine
        assert "Mumbai" in await rows_of(db, team.tenant_id)
        now = datetime.now(UTC)
        assert await forget_parcel(site.sessions, team.tenant_id, await awb_of(site, row), now) == 1
        rows = await rows_of(db, team.tenant_id)
        assert left(rows) == []
        assert "Mumbai" not in rows
        assert b"quuxley".hex() not in rows

        detail = (await browser.get(path)).json()
        assert [message["text"] for message in detail["messages"]] == [DELETED_TEXT]
        assert detail["customer_name"] is None
        assert detail["receipts"][0]["wanted"] == {}
        assert detail["receipts"][0]["customer_words"] == DELETED_TEXT
        assert (detail["lifecycle"], detail["handover_reason"]) == ("closed", None)
        assert detail["facts"]["attempt_disputed"] is True


async def test_the_answer_of_a_language_model_that_comes_too_late(shop: Shop) -> None:
    """It is on its way while the words are deleted. Then nothing of it is kept."""
    tenant = await shop.our_tenant()
    chat = await shop.open_chat(tenant)
    await shop.chat(chat, "well, says quuxley")
    sessions = session_factory(shop.db)
    async with sessions() as session:
        words = select(Message.id).where(
            Message.conversation_id == chat, Message.author == "customer"
        )
        [message_id] = await session.scalars(words)
    ledger = DatabaseLedger(sessions, tenant, chat, message_id)
    call = Call(
        ProviderName.GROQ, "a-model", Outcome.OK, "well, says quuxley", {"note": "quuxley"}, 5, 5
    )
    await ledger.record(call)
    assert left(await rows_of(shop.db, tenant))[-1] == "quuxley"
    await forget_now(shop)
    await ledger.record(call)
    assert left(await rows_of(shop.db, tenant)) == []
    async with sessions() as session:
        kept = await session.scalars(select(LlmCall).where(LlmCall.conversation_id == chat))
        # What it cost still counts.
        assert [(one.masked_text, one.answer, one.tokens_in) for one in kept] == [
            (DELETED_TEXT, None, 5)
        ] * 2


async def awb_of(site: Any, row: Conversation) -> str:
    async with site.sessions() as session:
        return (await session.get_one(Shipment, row.shipment_id)).awb  # type: ignore[no-any-return]


async def test_one_customer_asks_and_the_others_stay(shop: Shop) -> None:
    tenant, name = await shop.our_tenant(), f"shop-{uuid.uuid4().hex[:8]}"
    # Before anything happens: a server whose clock is behind the one of the database.
    sessions, now = session_factory(shop.db), datetime.now(UTC)
    async with sessions.begin() as session:
        await session.execute(update(Tenant).where(Tenant.id == tenant).values(name=name))
    chat, other = await shop.open_chat(tenant), shop.new_shipment()
    await talk(shop, chat)
    second = await shop.open_chat(tenant, other)

    done = await forget(sessions, name, shop.awb, now)
    assert done == "Deleted: the name, the address and every text. Conversations: 1."
    assert (await shop.shipment(chat)).line1 is (await shop.shipment(chat)).customer_name is None
    assert (await shop.shipment(second)).line1 == "Flat 1, Example Street"
    assert (await shop.row(second)).forgotten_at is None
    assert left(await rows_of(shop.db, tenant)) == list(OLD_ADDRESS)
    for tenant_name, awb in ((name, "DLVSIM0"), ("nobody", shop.awb)):
        with pytest.raises(AdminError):
            await forget(sessions, tenant_name, awb, now)
