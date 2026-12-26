"""The demo's scripted customers: labelled, few, and never in anybody else's conversation."""

import asyncio
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager, suppress
from datetime import timedelta
from functools import partial
from itertools import pairwise

import pytest
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncEngine

from integration.outbox_support import always, failing
from integration.worker_support import Office, open_office
from secondknock.clock import IST
from secondknock.contracts import Language, Reason
from secondknock.conversation import store
from secondknock.db.engine import session_factory
from secondknock.db.models import Channel, Conversation, NdrEvent, NdrSource, Tenant
from secondknock.ingest.intake import OLD_SIMULATED_NAME, SIMULATED_NAMES, VISITOR_NAMES, pick
from secondknock.tms.errors import TmsUnavailable
from secondknock.workers.main import JobName
from secondknock.workers.scripts import _SCRIPTS, _TEXTS, Line, next_line
from secondknock.workers.simulated import SimulatedCustomers
from tms_simulator.faults import Fault, Operation

type OpenOffice = Callable[..., AbstractAsyncContextManager[Office]]


@pytest.fixture
def offices(engine: AsyncEngine, database_url: str) -> OpenOffice:
    return partial(open_office, engine, database_url)


def customers(office: Office, per_day: int = 24, fresh: int = 0) -> SimulatedCustomers:
    worker = office.new_worker(
        simulate_customers=True, simulated_per_day=per_day, simulated_fresh_per_day=fresh
    )
    assert worker.simulated
    return worker.simulated


# The last line of a script, and the actions that the courier must have done by then.
ACTIONS = {Line.ADDRESS: "address", Line.PAY: "payment-mode", Line.CANCEL: "rto"}
ACTIONS |= {Line.SOON: "reattempt", Line.LATER: "reattempt", Line.STOP: "opt-out"}


@pytest.mark.parametrize("language", Language)
async def test_the_rules_understand_every_script(offices: OpenOffice, language: Language) -> None:
    """Without a language model, or the demo would stop half way through a conversation."""
    async with offices() as office:
        for reason, scripts in _SCRIPTS.items():
            for script in dict.fromkeys(scripts):
                awb = office.shop.new_shipment(reason_code=reason.value, language=language.value)
                chat = await office.shop.open_chat(office.tenant_id, awb)
                for line in script:
                    await office.shop.chat(chat, _TEXTS[language][line])
                expected = [ACTIONS[line] for line in script if line in ACTIONS]
                where = f"{reason} {script}: {[m.text for m in await office.messages(chat)]}"
                assert [op for op, _ in office.shop.done_for(awb)] == expected, where
                assert (await office.shop.row(chat)).not_understood == 0, where


def test_every_line_exists_in_every_language_and_every_reason_has_a_script() -> None:
    assert set(_SCRIPTS) == set(Reason)
    assert all(set(_TEXTS[language]) == set(Line) for language in Language)


def test_a_customer_follows_one_script_to_its_end() -> None:
    for number in range(50):
        lines = [next_line(Reason.COD, Language.EN, f"id-{number}", said) for said in range(6)]
        assert lines == [next_line(Reason.COD, Language.EN, f"id-{number}", n) for n in range(6)]
        end = lines.index(None)
        assert 2 <= end <= 4
        assert set(lines[end:]) == {None}
    assert {pick(f"id-{n}", 5) for n in range(100)} == set(range(5))


async def test_a_day_in_the_demo(offices: OpenOffice) -> None:
    async with offices() as office:
        office.add_old(300)
        simulated = customers(office, per_day=6, fresh=2)
        made_before = len(office.courier_shipments)
        # From 10:00 in India to 10:00 on the next day, over midnight.
        starts = []
        for _ in range(24 * 6):
            before = len(await office.conversations())
            await simulated.run()
            if len(await office.conversations()) > before:
                starts.append(office.now)
            await office.wait(10)

        rows = await office.conversations()
        assert len(rows) == len(starts) == 6
        assert all(row.simulated for row in rows)
        gaps = [late - early for early, late in pairwise(starts)]
        assert min(gaps) >= timedelta(hours=4)
        # Two on the first day, and the first one of the next.
        assert len(office.courier_shipments) - made_before == 3
        assert {at.astimezone(IST).date().day for at in starts} == {21, 22}
        assert len(office.calls) <= 6 * 7
        # Everybody has said all they had to say.
        for row in rows:
            said = sum(m.author == "customer" for m in await office.messages(row.id))
            open_ = row.lifecycle.startswith("awaiting")
            assert (
                not open_
                or next_line(Reason(row.reason), Language(row.language), row.id, said) is None
            )


async def test_the_daily_cap_holds_and_a_new_day_begins_at_midnight_in_india(
    offices: OpenOffice,
) -> None:
    async with offices() as office:
        office.add_old(100)
        simulated = customers(office, per_day=200)
        for _ in range(3):
            await simulated.start_one(office.tenant_id)
            await office.wait(10)
        assert len(await office.conversations()) == 3
        capped = customers(office, per_day=3)
        # The gap between two is 8 hours: 18:30, and then the next day.
        await office.wait(9 * 60)
        await capped.start_one(office.tenant_id)
        assert len(await office.conversations()) == 3
        await office.wait(5 * 60)
        assert office.now.astimezone(IST).day == 22
        await capped.start_one(office.tenant_id)
        assert len(await office.conversations()) == 4


async def test_the_switch_is_off_unless_it_is_turned_on(offices: OpenOffice) -> None:
    async with offices() as office:
        assert office.worker.simulated is None
        assert JobName.SIMULATED not in {job.name for job in office.worker.jobs()}
        assert customers(office)
        assert JobName.SIMULATED in {job.name for job in office.worker.jobs()}


async def test_they_play_what_polling_finds(offices: OpenOffice) -> None:
    """The sandbox has failures of its own from the last day, and nobody real behind them."""
    assert () not in _SCRIPTS[Reason.REFUSED]
    async with offices(reason_code=Reason.REFUSED.value) as office:
        simulated = customers(office)
        await office.worker.newest()
        (row,) = await office.conversations()
        assert not row.simulated
        # Longer than the reminder and the hand-over together.
        for _ in range(8):
            await office.wait(12)
            await simulated.run()
            await office.worker.timers.run()
        (row,) = await office.conversations(office.shop.awb)
        assert row.simulated
        said = [m.author for m in await office.messages(row.id)]
        assert said.count("customer") >= 1
        assert (row.holder, row.lifecycle) == ("bot", "done")


@pytest.mark.parametrize("reminded", [False, True])
async def test_they_leave_a_conversation_in_which_somebody_wrote(
    offices: OpenOffice, reminded: bool
) -> None:
    async with offices(reason_code=Reason.REFUSED.value) as office:
        simulated = customers(office)
        await office.worker.newest()
        if reminded:
            await office.wait(31)
            await office.worker.timers.run()
        (row,) = await office.conversations()
        await office.shop.chat(row.id, "who is this?")
        for _ in range(4):
            await office.wait(2)
            await simulated.run()
        (row,) = await office.conversations(office.shop.awb)
        assert not row.simulated
        assert [m.author for m in await office.messages(row.id)].count("customer") == 1


async def test_they_leave_a_conversation_that_a_person_holds(offices: OpenOffice) -> None:
    async with offices(reason_code=Reason.REFUSED.value) as office:
        simulated = customers(office)
        await office.worker.newest()
        (row,) = await office.conversations()
        user = await office.shop.add_user(office.tenant_id)
        assert await office.worker.engine.take_over(row.id, user, row.version)
        await office.wait(5)
        await simulated.run()
        (row,) = await office.conversations(office.shop.awb)
        assert not row.simulated
        assert len(await office.messages(row.id)) == 1


async def test_they_do_not_step_in_while_a_message_is_being_saved(offices: OpenOffice) -> None:
    async with offices(reason_code=Reason.REFUSED.value) as office:
        simulated = customers(office)
        await office.worker.newest()
        (row,) = await office.conversations()
        async with session_factory(office.db).begin() as session:
            await store.lock(session, row.id)
            async with asyncio.timeout(5):
                await simulated.adopt(office.tenant_id)
            assert not (await office.shop.row(row.id)).simulated
        await simulated.adopt(office.tenant_id)
        assert (await office.shop.row(row.id)).simulated


@pytest.mark.parametrize("source", [NdrSource.SANDBOX, NdrSource.WEBHOOK, NdrSource.CSV])
async def test_they_never_touch_a_real_conversation(offices: OpenOffice, source: NdrSource) -> None:
    # For this reason every script says something, so silence proves that nobody plays it.
    assert () not in _SCRIPTS[Reason.REFUSED]
    async with offices(reason_code=Reason.REFUSED.value) as office:
        # A visitor is just opening this one: the courier has it, and we do not know it yet.
        simulated = customers(office)
        await simulated.run()
        assert await office.conversations() == []

        event = await office.event(office.shop.awb)
        await office.worker.engine.start(
            office.tenant_id, event, channel=Channel.WEB_CHAT, source=source
        )
        for _ in range(4):
            await office.wait(12)
            await simulated.run()
        (real,) = await office.conversations()
        assert not real.simulated
        assert len(await office.messages(real.id)) == 1


async def test_each_seeded_failure_is_played_once(offices: OpenOffice) -> None:
    async with offices() as office:
        old = office.add_old(8)
        simulated = customers(office, per_day=200)
        for _ in range(len(old)):
            await simulated.start_one(office.tenant_id)
            await office.wait(10)
        assert await office.started_awbs() == set(old)


async def test_only_the_demo_has_them(offices: OpenOffice) -> None:
    async with offices() as office:
        office.add_old(60)
        pilot = await office.shop.our_tenant()
        await customers(office).run()
        assert await office.shop.count(Conversation, Conversation.tenant_id == pilot) == 0
        assert len(await office.conversations()) == 1
        # What polling finds for a shop belongs to a real customer.
        async with session_factory(office.db).begin() as session:
            await session.execute(
                update(Tenant)
                .where(Tenant.id == pilot)
                .values(created_at=office.now - timedelta(days=2))
            )
        await office.worker.newest()
        await customers(office).run()
        theirs = Conversation.tenant_id == pilot
        assert await office.shop.count(Conversation, theirs) == 1
        assert await office.shop.count(Conversation, theirs, Conversation.simulated) == 0


async def test_a_fresh_one_whose_answer_was_lost_leaves_nobody_waiting(
    offices: OpenOffice,
) -> None:
    async with offices() as office:
        before = set(office.courier_shipments)
        simulated = customers(office, fresh=24)
        office.shop.faults(failing(Fault.ERROR_AFTER, [1], Operation.CREATE_NDR))
        await simulated.start_one(office.tenant_id)
        await office.worker.newest()
        made = set(office.courier_shipments) - before
        assert len(made) == 2
        # One of the two is played. The other one is nobody's.
        assert len(await office.started_awbs() & made) == 1


@pytest.mark.parametrize("name", [VISITOR_NAMES[0], SIMULATED_NAMES[0], OLD_SIMULATED_NAME])
async def test_a_lost_one_is_not_played_later_either(offices: OpenOffice, name: str) -> None:
    async with offices() as office:
        office.courier_shipments.pop(office.shop.awb)
        office.shop.new_shipment(customer_name=name)
        await office.wait(2 * 24 * 60)
        await customers(office).start_one(office.tenant_id)
        assert await office.conversations() == []


async def test_two_workers_play_one_customer_once(offices: OpenOffice) -> None:
    async with offices() as office:
        office.add_old(60)
        first, second = customers(office), customers(office)
        await asyncio.gather(first.start_one(office.tenant_id), second.start_one(office.tenant_id))
        (row,) = await office.conversations()
        for _ in range(4):
            await office.wait(1)
            await asyncio.gather(first.answer(office.tenant_id), second.answer(office.tenant_id))
        ids = [m.client_message_id for m in await office.messages(row.id) if m.author == "customer"]
        assert ids == [f"simulated-{n + 1}" for n in range(len(ids))]
        awb = (await office.shop.shipment(row.id)).awb
        operations = [op for op, _ in office.shop.done_for(awb)]
        assert len(operations) == len(set(operations))


async def test_they_wait_while_a_person_holds_the_conversation(offices: OpenOffice) -> None:
    async with offices() as office:
        office.add_old(60)
        simulated = customers(office)
        await simulated.start_one(office.tenant_id)
        (row,) = await office.conversations()
        user = await office.shop.add_user(office.tenant_id)
        assert await office.worker.engine.take_over(row.id, user, row.version)
        await office.wait(5)
        await simulated.answer(office.tenant_id)
        assert len(await office.messages(row.id)) == 1


async def test_a_courier_in_trouble_gets_few_tries(offices: OpenOffice) -> None:
    async with offices() as office:
        office.shop.faults(always(Fault.ERROR_BEFORE))
        simulated = customers(office, fresh=24)
        office.calls.clear()
        for _ in range(30):
            with suppress(TmsUnavailable):
                await simulated.start_one(office.tenant_id)
            await office.wait(1)
        # Three tries in half an hour, each with the five attempts of the courier client.
        assert len(office.calls) <= 15 + 5
        assert await office.shop.count(NdrEvent, NdrEvent.tenant_id == office.tenant_id) == 0
