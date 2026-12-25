"""One conversation for each failed attempt, however often and from wherever we hear of it."""

import asyncio
import itertools
from collections.abc import AsyncIterator, Callable
from contextlib import AbstractAsyncContextManager
from datetime import datetime, time, timedelta
from functools import partial
from typing import Any

import pytest
from pydantic import SecretStr
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncEngine

from integration.outbox_support import Killed, always
from integration.test_engine_crashes import killing
from integration.worker_support import Office, open_office
from secondknock.clock import IST
from secondknock.db.engine import session_factory
from secondknock.db.models import NdrEvent as NdrEventRow
from secondknock.db.models import NdrSource, RateLimit, Tenant
from secondknock.ingest import csv_import
from secondknock.ingest.background import SharedKey, refuse_a_shared_key
from secondknock.ingest.csv_import import Row, import_awbs
from secondknock.ingest.intake import (
    LIVE_CHECK_NAME,
    MOST_STARTS,
    OLD_SIMULATED_NAME,
    OLD_VISITOR_NAME,
    SIMULATED_NAMES,
    VISITOR_NAMES,
)
from secondknock.ingest.poller import SWEEP_SECONDS, Poller
from secondknock.ingest.webhook import LONGEST_BODY
from secondknock.tms.errors import TmsUnavailable
from tms_simulator.faults import Fault, Operation

type OpenOffice = Callable[..., AbstractAsyncContextManager[Office]]
WEBHOOK = "/api/webhooks/tms"


@pytest.fixture
def offices(engine: AsyncEngine, database_url: str) -> OpenOffice:
    return partial(open_office, engine, database_url)


def poller(office: Office) -> Poller:
    return Poller(office.tenant_id, office.worker.engine, office.worker.intake)


async def full_round(reader: Poller, office: Office) -> float:
    """One whole sweep, with the pauses that it asks for. Returns the seconds it took."""
    began = office.now
    while True:
        await office.wait(await reader.sweep() / 60)
        if reader._sweep_page == 1:
            return (office.now - began).total_seconds()


# --- the same event again and again ---------------------


async def test_a_new_failure_is_messaged_once_and_then_costs_one_call_for_each_poll(
    offices: OpenOffice,
) -> None:
    async with offices() as office:
        await office.worker.newest()
        (first,) = await office.conversations()
        assert (first.channel, first.simulated) == ("web_chat", False)
        assert await office.said_by_bot(first.id) == ["title_brand_cash+open_not_reachable"]

        office.calls.clear()
        for _ in range(3):
            await office.worker.newest()
        assert len(office.calls) == 3
        await office.worker.sweep()
        office.new_worker()
        await office.worker.newest()
        assert [c.id for c in await office.conversations()] == [first.id]
        assert len(await office.messages(first.id)) == 1


async def test_poll_sweep_webhook_and_csv_at_the_same_moment(offices: OpenOffice) -> None:
    async with offices(real_time=True) as office:
        shop, awb = office.shop, office.shop.awb
        second = office.new_worker()
        await asyncio.gather(
            office.worker.newest(),
            second.sweep(),
            second.newest(),
            shop.browser.post(WEBHOOK, json={"awb": awb}),
            import_awbs(office.db, second.engine, "demo", [awb]),
        )
        (conversation,) = await office.conversations()
        assert await office.said_by_bot(conversation.id) == ["title_brand_cash+open_not_reachable"]
        mine = NdrEventRow.tenant_id == office.tenant_id
        assert await shop.count(NdrEventRow, mine) == 1


@pytest.mark.parametrize("after", [False, True], ids=["before", "after"])
async def test_a_worker_that_dies_at_any_step_of_a_poll(offices: OpenOffice, after: bool) -> None:
    for kill_at in itertools.count(1):
        async with offices() as office:
            with killing(office.shop, kill_at, after) as reaper:
                try:
                    await office.worker.newest()
                except Killed:
                    assert reaper.dead
            office.new_worker()
            await office.worker.newest()
            (conversation,) = await office.conversations()
            assert await office.said_by_bot(conversation.id) == [
                "title_brand_cash+open_not_reachable"
            ]
            if not reaper.dead:
                # The list, the shipment and the start.
                assert kill_at > 3
                return


async def test_an_older_attempt_never_replaces_a_newer_one(offices: OpenOffice) -> None:
    async with offices() as office:
        old = await office.event(office.shop.awb)
        assert old.attempted_at
        new = old.model_copy(
            update={"ndr_id": "NDRTEST2", "attempted_at": old.attempted_at + timedelta(hours=1)}
        )
        take = partial(office.worker.intake.take, office.tenant_id, source=NdrSource.POLL)
        assert (await take([new])).started == 1
        assert (await take([old])).started == 0
        assert (await take([new, old, new])).started == 0
        (conversation,) = await office.conversations()
        assert conversation.closed_at is None


async def test_the_next_failed_attempt_gets_its_own_conversation(offices: OpenOffice) -> None:
    async with offices() as office:
        first = await office.event(office.shop.awb)
        assert first.attempted_at
        second = first.model_copy(
            update={"ndr_id": "NDRTEST2", "attempted_at": first.attempted_at + timedelta(hours=1)}
        )
        take = partial(office.worker.intake.take, office.tenant_id, source=NdrSource.POLL)
        await take([first])
        await take([second])
        # The sweep still sees the first one, for weeks.
        await take([first, second])
        rows = await office.conversations()
        assert sorted(row.closed_at is None for row in rows) == [False, True]


# --- a long list ---------------------


async def test_two_thousand_seeded_events_start_nothing_and_new_ones_are_found(
    offices: OpenOffice,
) -> None:
    async with offices() as office:
        office.add_old(1_000)
        new = [office.shop.awb, office.shop.new_shipment()]
        office.add_old(1_000)
        new.append(office.shop.new_shipment())

        reader = poller(office)
        await reader.newest()
        assert await office.started_awbs() == {office.shop.awb, new[2]}

        office.calls.clear()
        seconds = await full_round(reader, office)
        assert await office.started_awbs() == set(new)
        # 2,003 events are 41 pages, and one of the new ones had to be started.
        assert len(office.calls) == 42
        assert seconds == pytest.approx(SWEEP_SECONDS, abs=5)
        assert office.most_calls_in_a_window() <= 20


async def test_a_flood_of_new_failures_is_worked_off_in_steps(offices: OpenOffice) -> None:
    async with offices() as office:
        awbs = {office.shop.awb, *(office.shop.new_shipment() for _ in range(24))}
        for started in (10, 20, 25, 25):
            await office.worker.newest()
            assert len(await office.started_awbs()) == started
            await office.wait(2)
        assert MOST_STARTS == 10
        assert await office.started_awbs() == awbs
        assert office.most_calls_in_a_window() <= 20


async def test_the_list_moves_while_we_read_it(offices: OpenOffice) -> None:
    async with offices() as office:
        old = office.add_old(120)
        # The shop's own shipment stands first and is known before the round begins.
        reader = poller(office)
        await reader.newest()
        late = office.shop.new_shipment()

        await reader.sweep()
        # Now it is on the page that we have just read, and everything else moves back.
        office.move_to_front(late)
        while reader._sweep_page != 1:
            await reader.sweep()
        assert late not in await office.started_awbs()
        await full_round(reader, office)
        assert late in await office.started_awbs()

        # The list gets shorter, so an event moves over the edge of a page that we have read.
        another = office.shop.new_shipment()
        await reader.sweep()
        await reader.sweep()
        for awb in old[:60]:
            del office.courier_shipments[awb]
        await reader.sweep()
        assert reader._sweep_page == 1
        assert another not in await office.started_awbs()
        await full_round(reader, office)
        assert another in await office.started_awbs()
        assert len(await office.conversations()) == 3


async def test_new_pages_at_the_end_are_read_at_once(offices: OpenOffice) -> None:
    async with offices() as office:
        office.add_old(48)
        reader = poller(office)
        await reader.newest()
        # Two new pages at once, with a new failure on each of them.
        added = {office.shop.new_shipment() for _ in range(4)}
        office.add_old(60)
        added.add(office.shop.new_shipment())
        await reader.newest()
        assert added <= await office.started_awbs()
        # The list is suddenly short, and the new one is on its first page.
        after = office.shop.new_shipment()
        shipment = office.courier_shipments[after]
        office.courier_shipments.clear()
        await reader.newest()
        assert after not in await office.started_awbs()
        office.courier_shipments[after] = shipment
        await reader.newest()
        assert after in await office.started_awbs()


# --- the courier in trouble ---------------------


async def test_the_courier_is_down_for_an_hour_and_then_back(offices: OpenOffice) -> None:
    async with offices() as office:
        office.add_old(200)
        await office.worker.newest()
        office.shop.faults(always(Fault.ERROR_BEFORE))
        missed = office.shop.new_shipment()
        office.calls.clear()
        for _ in range(30):
            await office.worker.newest()  # The error stays inside.
            assert await office.worker.sweep() is None
            await office.wait(2)
        assert missed not in await office.started_awbs()
        assert office.most_calls_in_a_window() <= 20

        office.shop.faults()
        await office.worker.newest()
        assert missed in await office.started_awbs()
        assert len(await office.conversations(missed)) == 1


async def test_a_start_that_fails_is_tried_again(offices: OpenOffice) -> None:
    async with offices() as office:
        office.shop.faults(always(Fault.ERROR_BEFORE, Operation.SHIPMENT))
        await office.worker.newest()
        assert await office.conversations() == []
        office.shop.faults()
        await office.worker.newest()
        assert len(await office.conversations()) == 1


async def test_events_that_always_fail_do_not_block_the_others(
    offices: OpenOffice, monkeypatch: pytest.MonkeyPatch
) -> None:
    async with offices() as office:
        # More than one pass can try, and all of them come first in the list.
        bad = {office.shop.awb, *(office.shop.new_shipment() for _ in range(MOST_STARTS + 1))}
        good = office.shop.new_shipment()
        start = office.worker.engine.start

        async def fragile(tenant_id: Any, event: Any, **options: Any) -> Any:
            if event.awb in bad:
                raise ValueError(event.awb)
            return await start(tenant_id, event, **options)

        monkeypatch.setattr(office.worker.engine, "start", fragile)
        for _ in range(60):
            if await office.started_awbs():
                break
            await office.worker.newest()
            await office.wait(2)
        assert await office.started_awbs() == {good}


async def test_a_dead_courier_gets_one_start_for_each_pass(offices: OpenOffice) -> None:
    async with offices() as office:
        for _ in range(5):
            office.shop.new_shipment()
        office.shop.faults(always(Fault.ERROR_BEFORE, Operation.SHIPMENT))
        await office.worker.newest()
        # The list, and one start with the five attempts of the courier client.
        assert len(office.calls) <= 1 + 5


async def test_the_worker_leaves_the_last_ten_calls_to_customers(offices: OpenOffice) -> None:
    async with offices() as office:
        for _ in range(24):
            office.shop.new_shipment()
        for _ in range(4):
            await office.worker.newest()
        assert office.most_calls_in_a_window() == 20
        others = RateLimit.tenant_id == office.tenant_id, RateLimit.kind != "background"
        assert await office.shop.count(RateLimit, *others) == 0


async def test_without_a_courier_key_nothing_happens(offices: OpenOffice) -> None:
    async with offices() as office:
        worker = office.new_worker(tms_api_key=SecretStr(""))
        await worker.newest()
        assert await worker.sweep() == SWEEP_SECONDS
        assert office.calls == []


async def test_one_broken_answer_leaves_the_place_in_the_list(offices: OpenOffice) -> None:
    async with offices() as office:
        office.add_old(120)
        reader = poller(office)
        await reader.sweep()
        office.shop.faults(always(Fault.ERROR_BEFORE))
        with pytest.raises(TmsUnavailable):
            await reader.sweep()
        assert reader._sweep_page == 2


# --- which events count as new ---------------------


async def test_what_failed_before_our_time_or_long_ago_is_left_alone(offices: OpenOffice) -> None:
    async with offices() as office:
        office.add_old(1, days=1.1)
        (almost,) = office.add_old(1, days=0.9)
        await office.worker.newest()
        assert await office.started_awbs() == {office.shop.awb, almost}


async def test_a_new_tenant_does_not_message_the_courier_s_history(offices: OpenOffice) -> None:
    async with offices() as office:
        office.add_old(3, days=0.1)
        async with session_factory(office.db).begin() as session:
            await session.execute(
                update(Tenant)
                .where(Tenant.id == office.tenant_id)
                .values(created_at=office.now - timedelta(hours=1))
            )
        await office.worker.newest()
        assert await office.started_awbs() == {office.shop.awb}


async def test_a_failure_that_is_solved_already_starts_nothing(offices: OpenOffice) -> None:
    async with offices() as office:
        office.courier_shipments[office.shop.awb].ndr_open = False
        await office.worker.newest()
        await office.worker.sweep()
        assert await office.conversations() == []


@pytest.mark.parametrize(
    "name",
    [
        *(VISITOR_NAMES[0], SIMULATED_NAMES[-1], LIVE_CHECK_NAME),
        *(OLD_VISITOR_NAME, OLD_SIMULATED_NAME),
    ],
)
async def test_a_failure_that_the_demo_made_is_left_to_its_maker(
    offices: OpenOffice, name: str
) -> None:
    """Its maker may never have got the answer. Then no customer is there to read a message."""
    async with offices() as office:
        lost = office.shop.new_shipment(customer_name=name)
        await office.worker.newest()
        await office.worker.sweep()
        await office.shop.browser.post(WEBHOOK, json={"awb": lost})
        await office.wait(31)
        await office.worker.timers.run()
        assert await office.started_awbs() == {office.shop.awb}


# --- contact hours ---------------------


async def test_a_failure_at_night_is_messaged_in_the_morning(offices: OpenOffice) -> None:
    async with offices(brand="Quiet Brand") as office:
        await office.add_brand("Quiet Brand", (time(9), time(21)))
        await office.add_brand("Another Brand")
        day_and_night = office.shop.new_shipment(brand="Another Brand")
        for at in (
            datetime(2026, 12, 21, 21, 0, tzinfo=IST),
            # Midnight in India, and 18:30 in London on the day before.
            datetime(2026, 12, 21, 23, 59, tzinfo=IST),
            datetime(2026, 12, 22, 0, 0, tzinfo=IST),
            datetime(2026, 12, 22, 5, 30, tzinfo=IST),
            datetime(2026, 12, 22, 8, 59, tzinfo=IST),
        ):
            office.set_clock(at)
            await office.worker.newest()
            assert await office.started_awbs() == {day_and_night}, at
        office.set_clock(datetime(2026, 12, 22, 9, 0, tzinfo=IST))
        await office.worker.newest()
        assert await office.started_awbs() == {day_and_night, office.shop.awb}


async def test_the_hours_of_the_only_brand_count_for_every_shipment(offices: OpenOffice) -> None:
    async with offices(brand="Name At The Courier") as office:
        await office.add_brand("Our Shop", (time(9), time(21)))
        office.set_clock(datetime(2026, 12, 21, 23, 0, tzinfo=IST))
        await office.worker.newest()
        assert await office.started_awbs() == set()
        office.set_clock(datetime(2026, 12, 22, 9, 0, tzinfo=IST))
        await office.worker.newest()
        assert await office.started_awbs() == {office.shop.awb}


# --- the webhook ---------------------


@pytest.mark.parametrize("wrap", [lambda e: e, lambda e: {"data": [{"shipment": e}]}])
async def test_a_webhook_starts_the_conversation_early(
    offices: OpenOffice, wrap: Callable[[Any], Any]
) -> None:
    async with offices() as office:
        answer = await office.shop.browser.post(WEBHOOK, json=wrap({"awb": office.shop.awb}))
        assert (answer.status_code, answer.content) == (202, b"")
        (conversation,) = await office.conversations()
        source = NdrEventRow.source == "webhook"
        mine = NdrEventRow.tenant_id == office.tenant_id
        assert await office.shop.count(NdrEventRow, mine, source) == 1
        await office.worker.newest()
        assert [c.id for c in await office.conversations()] == [conversation.id]


async def test_what_a_webhook_says_is_not_believed(offices: OpenOffice) -> None:
    async with offices() as office:
        forged = {
            "awb": office.shop.awb,
            "ndr_id": "FORGED",
            "reason_code": "ADDRESS_ISSUE",
            "customer": {"name": "Forged Name"},
        }
        await office.shop.browser.post(WEBHOOK, json=forged)
        (conversation,) = await office.conversations()
        assert conversation.reason == "CUSTOMER_NOT_REACHABLE"
        assert (await office.shop.shipment(conversation.id)).customer_name == "Test Customer"


BROKEN = {
    "empty": b"",
    "text": b"not json",
    "list": b"[]",
    "null": b"null",
    "no number": b'{"awb": null}',
    "a number": b'{"awb": 12345}',
    "a path": b'{"awb": "../../v1/sandbox/tenants"}',
    "a NUL": b'{"awb": "A\\u0000B"}',
    "too long": b'{"awb": "' + b"A" * 65 + b'"}',
    "not text": b"\xff\xfe\x00",
    "deep": b"[" * 10_000,
    "huge": b'{"awb": "DLVTEST1", "more": "' + b"x" * 1_000_000 + b'"}',
    "wide": b"[" + b"0," * 5_000 + b'{"awb": "DLVTEST1"}]',
}


@pytest.mark.parametrize("name", BROKEN)
async def test_a_broken_webhook_costs_no_courier_call(offices: OpenOffice, name: str) -> None:
    async with offices() as office:
        body = BROKEN[name]
        answer = await office.shop.browser.post(WEBHOOK, content=body)
        assert (answer.status_code, answer.content) == (202, b"")
        assert office.calls == []


async def test_a_body_without_an_end_is_not_read_to_the_end(offices: OpenOffice) -> None:
    async with offices() as office:
        sent = 0

        async def endless() -> AsyncIterator[bytes]:
            nonlocal sent
            for _ in range(1_000):
                sent += 1
                yield b"x" * 1024

        answer = await office.shop.browser.post(WEBHOOK, content=endless())
        assert answer.status_code == 202
        assert sent <= LONGEST_BODY // 1024 + 1


async def test_a_flood_of_forged_webhooks_leaves_the_courier_to_others(
    offices: OpenOffice,
) -> None:
    async with offices() as office:
        for number in range(200):
            answer = await office.shop.browser.post(WEBHOOK, json={"awb": f"DLVFORGED{number}"})
            assert answer.status_code == 202
        assert len(office.calls) == 3
        # They also wait behind customers.
        others = RateLimit.tenant_id == office.tenant_id, RateLimit.kind != "background"
        assert await office.shop.count(RateLimit, *others) == 0
        assert await office.conversations() == []
        # What the flood pushed out is found by polling.
        await office.shop.browser.post(WEBHOOK, json={"awb": office.shop.awb})
        assert await office.conversations() == []
        await office.worker.newest()
        assert len(await office.conversations()) == 1


async def test_a_repeated_webhook_is_looked_up_once(offices: OpenOffice) -> None:
    async with offices() as office:
        for _ in range(20):
            await office.shop.browser.post(WEBHOOK, json={"awb": office.shop.awb})
        # The event and the shipment.
        assert len(office.calls) == 2
        assert len(await office.conversations()) == 1


async def test_a_webhook_cannot_wake_an_old_failure(offices: OpenOffice) -> None:
    async with offices() as office:
        (old,) = office.add_old(1)
        await office.shop.browser.post(WEBHOOK, json={"awb": old})
        assert await office.conversations() == []


async def test_a_webhook_while_the_courier_is_down(offices: OpenOffice) -> None:
    async with offices() as office:
        office.shop.faults(always(Fault.ERROR_BEFORE))
        answer = await office.shop.browser.post(WEBHOOK, json={"awb": office.shop.awb})
        assert answer.status_code == 202
        assert await office.conversations() == []


# --- one key, one tenant ---------------------


async def test_two_of_our_tenants_on_one_key_are_refused(offices: OpenOffice) -> None:
    async with offices() as office:
        settings = office.shop.settings
        # The evaluators have their own keys.
        await refuse_a_shared_key(settings, office.db)
        await office.shop.our_tenant()
        with pytest.raises(SharedKey, match=r"2 tenants .* share TMS_API_KEY"):
            await refuse_a_shared_key(settings, office.db)
        no_key = settings.model_copy(update={"tms_api_key": SecretStr("")})
        await refuse_a_shared_key(no_key, office.db)


async def test_a_csv_import_refuses_a_shared_key(offices: OpenOffice, database_url: str) -> None:
    async with offices() as office:
        await office.shop.our_tenant()
        changes = {"database_url": SecretStr(database_url)}
        settings = office.shop.settings.model_copy(update=changes)
        with pytest.raises(SharedKey):
            await csv_import._run("demo", settings, ["awb", office.shop.awb])
        assert office.calls == []
        assert await office.conversations() == []


# --- CSV ---------------------


async def test_a_csv_file_starts_old_failures_too_and_can_be_repeated(offices: OpenOffice) -> None:
    async with offices() as office:
        old = office.add_old(2)
        files = [*old, office.shop.awb, "DLVNOBODY1"]
        engine = office.worker.engine
        found = await import_awbs(office.db, engine, "demo", files)
        assert found == {Row.STARTED: 3, Row.UNKNOWN: 1}
        assert await office.started_awbs() == {*old, office.shop.awb}
        again = await import_awbs(office.db, engine, "demo", files)
        assert again == {Row.NOTHING_TO_DO: 3, Row.UNKNOWN: 1}
        assert len(await office.conversations()) == 3


async def test_a_csv_import_stops_asking_a_dead_courier(offices: OpenOffice) -> None:
    async with offices() as office:
        office.shop.faults(always(Fault.ERROR_BEFORE))
        awbs = [office.shop.new_shipment() for _ in range(20)]
        found = await import_awbs(office.db, office.worker.engine, "demo", awbs)
        assert found == {Row.FAILED: 20}
        assert len(office.calls) == 15
