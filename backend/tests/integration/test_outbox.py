"""One customer decision, at most one courier action, whatever the courier answers."""

import asyncio
import json
import uuid
from collections.abc import Sequence
from typing import Any

import pytest
from sqlalchemy.exc import NoResultFound
from sqlalchemy.ext.asyncio import AsyncEngine
from sqlalchemy.pool import QueuePool

from integration.outbox_support import (
    ADDRESS,
    BAD_ADDRESS,
    EVENING,
    MORNING,
    PREPAID,
    ROUND,
    RTO,
    STOP,
    SUNDAY,
    WRITES,
    Desk,
    always,
    desk,
    failing,
    wanted,
)
from secondknock.contracts import WriteIntent, WriteOp
from secondknock.db.engine import session_factory
from secondknock.outbox.store import MAX_ROUNDS, Refused, Settled, Unresolved, Withdrawn
from secondknock.tms.errors import RejectCode
from tms_simulator.faults import Fault, FaultPicker, FaultPlan, FaultRule, Operation

DAY = 86_400


# --- faults ---------------------------------------------------------------------------


def assert_one_key_one_body(shop: Desk, write: WriteIntent) -> None:
    """Every request of one write must be the same bytes with the same key."""
    assert len({(seen.path, seen.key, seen.body) for seen in shop.road.writes}) == 1
    assert json.loads(shop.road.writes[0].body) == write.payload


@pytest.mark.parametrize("op", WriteOp)
@pytest.mark.parametrize("fault", Fault)
@pytest.mark.parametrize("calls", [[1], ROUND], ids=["once", "a_whole_round"])
async def test_a_fault_never_changes_the_number_of_effects(
    engine: AsyncEngine, fault: Fault, op: WriteOp, calls: Sequence[int]
) -> None:
    write = WRITES[op]
    async with desk(engine, failing(fault, calls), call_timeout=0.2) as shop:
        decision = await shop.confirm(write)
        assert await shop.drain() == (Settled(decision),)
        assert shop.done == wanted(write)
        assert_one_key_one_body(shop, write)
        [row] = await shop.rows()
        assert row.state == "settled"
        assert row.confirmation
        assert row.finished_at
        assert row.in_doubt_since is None


@pytest.mark.parametrize("op", WriteOp)
async def test_a_read_settles_it_when_every_answer_is_lost(
    engine: AsyncEngine, op: WriteOp
) -> None:
    async with desk(engine, always(Fault.LOST_RESPONSE, Operation(op.value))) as shop:
        decision = await shop.confirm(WRITES[op])
        assert await shop.drain() == (Settled(decision),)
        [row] = await shop.rows()
        assert row.confirmation is not None
        assert row.confirmation["proof"] == "read"
        assert row.attempts == 1
        assert len(shop.effects) == 1


async def test_a_normal_write_costs_one_call(engine: AsyncEngine) -> None:
    async with desk(engine) as shop:
        await shop.confirm(MORNING)
        await shop.drain()
        assert len(shop.road.seen) == 1


# --- the courier already had it -------------------------------------------------------


@pytest.mark.parametrize("op", WriteOp)
async def test_values_from_before_are_no_proof(engine: AsyncEngine, op: WriteOp) -> None:
    """Somebody made the same change earlier. Ours has not happened, so it is not settled."""
    write = WRITES[op]
    # The first write below is call 1. Then one round of ours fails before the effect.
    plan = failing(Fault.ERROR_BEFORE, range(2, 7), Operation(op.value))
    async with desk(engine, plan) as shop:
        await shop.tms.client.write(shop.tms.awb, op, write.payload, uuid.uuid4())
        shop.wait(60)
        decision = await shop.confirm(write)
        assert await shop.drain(seconds=9) == (Unresolved(decision, handed_over=False),)
        assert await shop.states() == ["unknown"]
        assert len(shop.effects) == 1
        assert await shop.drain() == (Settled(decision),)
        assert len(shop.effects) == 2


async def test_a_refusal_with_values_from_before_goes_to_a_person(engine: AsyncEngine) -> None:
    """The same booking exists, ours failed in doubt, and now the courier refuses the date."""
    plan = failing(Fault.ERROR_BEFORE, range(2, 7), Operation.REATTEMPT)
    async with desk(engine, plan) as shop:
        await shop.tms.client.write(shop.tms.awb, WriteOp.REATTEMPT, MORNING.payload, uuid.uuid4())
        decision = await shop.confirm(MORNING)
        await shop.drain(seconds=9)
        shop.wait(2 * DAY)
        assert await shop.recover_until_done() == [Unresolved(decision, handed_over=True)]
        [row] = await shop.rows()
        assert row.error_code == "BAD_DATE"
        assert len(shop.effects) == 1


# --- order ----------------------------------------------------------------------------


async def test_evening_morning_evening_ends_on_evening(engine: AsyncEngine) -> None:
    async with desk(engine) as shop:
        for write in (EVENING, MORNING, EVENING):
            await shop.confirm(write)
        assert {type(result) for result in await shop.drain()} == {Settled}
        assert shop.done == wanted(EVENING, MORNING, EVENING)
        assert len({seen.key for seen in shop.road.writes}) == 3
        state = await shop.tms.client.get_shipment(shop.tms.awb)
        assert state.next_attempt is not None
        assert state.next_attempt.slot == "evening"


async def test_one_decision_goes_in_order(engine: AsyncEngine) -> None:
    async with desk(engine, failing(Fault.LOST_RESPONSE, [1, 3])) as shop:
        decision = await shop.confirm(ADDRESS, PREPAID, MORNING)
        assert await shop.drain() == (Settled(decision),)
        assert shop.done == wanted(ADDRESS, PREPAID, MORNING)


async def test_an_older_conversation_about_the_shipment_goes_first(engine: AsyncEngine) -> None:
    async with desk(engine) as shop:
        newer = await shop.add_conversation()
        old = await shop.confirm(EVENING)
        new = await shop.confirm(MORNING, conversation_id=newer)
        assert await shop.drain(conversation_id=newer) == (Settled(new),)
        assert shop.done == wanted(EVENING, MORNING)
        assert await shop.drain() == (Settled(old),)


async def test_the_drain_stops_when_its_own_conversation_is_finished(engine: AsyncEngine) -> None:
    async with desk(engine) as shop:
        newer = await shop.add_conversation()
        await shop.confirm(EVENING)
        await shop.confirm(MORNING, conversation_id=newer)
        await shop.drain()
        assert shop.done == wanted(EVENING)


# --- refusals -------------------------------------------------------------------------


async def test_a_refused_address_drops_the_booking(engine: AsyncEngine) -> None:
    async with desk(engine) as shop:
        decision = await shop.confirm(BAD_ADDRESS, MORNING)
        refused = Refused(decision, WriteOp.ADDRESS, RejectCode.NOT_SERVICEABLE)
        assert await shop.drain() == (refused,)
        assert await shop.states() == ["rejected", "dropped"]
        assert shop.done == []
        assert len(shop.road.seen) == 1
        # Once the customer has heard of it, a later decision has nothing to do with it.
        await shop.tell(decision)
        await shop.confirm(EVENING)
        await shop.drain()
        assert shop.done == wanted(EVENING)


@pytest.mark.parametrize("failed", [BAD_ADDRESS, PREPAID], ids=["address", "payment"])
@pytest.mark.parametrize("is_known", [False, True], ids=["in_the_queue", "just_refused"])
async def test_a_booking_that_builds_on_a_failed_write_is_dropped(
    engine: AsyncEngine, failed: WriteIntent, is_known: bool
) -> None:
    async with desk(engine) as shop:
        if failed is PREPAID:
            shop.stop_elsewhere()  # The courier refuses everything.
        first = await shop.confirm(failed)
        if is_known:
            await shop.drain()
        second = await shop.confirm(EVENING)
        refused, dropped = await shop.drain()
        assert isinstance(refused, Refused)
        assert refused.decision_id == first
        assert dropped == Withdrawn(second, done=(), too_late=())
        assert await shop.states() == ["rejected", "dropped"]
        assert (await shop.rows())[1].error_code == "EARLIER_FAILED"
        assert shop.done == []
        assert [seen.path.rsplit("/", 1)[-1] for seen in shop.road.writes] == [failed.op.value]


async def test_a_failed_write_drops_only_what_builds_on_it(engine: AsyncEngine) -> None:
    async with desk(engine) as shop:
        other = await shop.add_conversation()
        await shop.confirm(BAD_ADDRESS)
        await shop.confirm(MORNING)
        await shop.confirm(PREPAID)
        await shop.confirm(ADDRESS, EVENING)
        await shop.confirm(STOP, conversation_id=other)
        await shop.drain()
        await shop.drain(conversation_id=other)
        assert shop.done == wanted(PREPAID, ADDRESS, EVENING, STOP)
        states = ["rejected", "dropped", "settled", "settled", "settled", "settled"]
        assert await shop.states() == states


async def test_a_booking_in_another_conversation_is_left_alone(engine: AsyncEngine) -> None:
    async with desk(engine) as shop:
        other = await shop.add_conversation()
        await shop.confirm(BAD_ADDRESS)
        await shop.confirm(EVENING, conversation_id=other)
        await shop.drain()
        await shop.drain(conversation_id=other)
        assert shop.done == wanted(EVENING)


async def taken_back_too_late(shop: Desk, write: WriteIntent) -> None:
    """The courier has done it, we have not heard so, and the customer has changed their mind."""
    await shop.confirm(write)
    assert isinstance((await shop.drain(seconds=9))[0], Unresolved)
    await shop.withdraw(write.op)
    shop.tms.app._picker = FaultPicker(FaultPlan())


@pytest.mark.parametrize("op", [op for op in WriteOp if op is not WriteOp.OPT_OUT])
async def test_the_same_again_after_a_late_change_of_mind_is_sent_once(
    engine: AsyncEngine, op: WriteOp
) -> None:
    write = WRITES[op]
    async with desk(engine, always(Fault.LOST_RESPONSE)) as shop:
        await taken_back_too_late(shop, write)
        second = await shop.confirm(write)
        late, settled = await shop.drain()
        assert isinstance(late, Withdrawn)
        assert late.too_late == (op,)
        assert settled == Settled(second)
        assert shop.done == wanted(write)
        assert (await shop.rows())[1].confirmation["proof"] == "read"  # type: ignore[index]


async def test_the_same_again_is_sent_if_something_came_between(engine: AsyncEngine) -> None:
    async with desk(engine, always(Fault.LOST_RESPONSE)) as shop:
        await taken_back_too_late(shop, EVENING)
        await shop.confirm(MORNING)
        await shop.confirm(EVENING)
        await shop.drain()
        assert shop.done == wanted(EVENING, MORNING, EVENING)


async def test_before_a_repeat_a_courier_that_cannot_be_read_is_asked_again(
    engine: AsyncEngine,
) -> None:
    async with desk(engine, always(Fault.LOST_RESPONSE)) as shop:
        await taken_back_too_late(shop, EVENING)
        await shop.drain()
        shop.tms.app._picker = FaultPicker(always(Fault.ERROR_BEFORE))
        second = await shop.confirm(EVENING)
        assert (await shop.drain(seconds=9))[-1] == Unresolved(second, handed_over=False)
        assert (await shop.rows())[1].state == "queued"
        shop.tms.app._picker = FaultPicker(FaultPlan())
        shop.wait(301)
        assert (await shop.drain())[-1] == Settled(second)
        assert shop.done == wanted(EVENING)


async def test_a_refusal_keeps_what_was_done_before_it(engine: AsyncEngine) -> None:
    async with desk(engine) as shop:
        decision = await shop.confirm(ADDRESS, SUNDAY, STOP)
        [result] = await shop.drain()
        # Too far ahead comes before Sunday.
        assert result == Refused(decision, WriteOp.REATTEMPT, RejectCode.BAD_DATE)
        assert await shop.states() == ["settled", "rejected", "dropped"]
        assert shop.done == wanted(ADDRESS)


async def test_an_unknown_shipment_is_a_refusal(engine: AsyncEngine) -> None:
    async with desk(engine) as shop:
        other = shop.tms.app._tenants[shop.tms.key.secret.get_secret_value()]
        del other.shipments[shop.tms.awb]
        decision = await shop.confirm(RTO)
        assert await shop.drain() == (Refused(decision, WriteOp.RTO, RejectCode.OTHER),)
        assert (await shop.rows())[0].error_code == "NOT_FOUND"


async def test_refused_after_an_unknown_that_wrote_nothing(engine: AsyncEngine) -> None:
    async with desk(engine, failing(Fault.ERROR_BEFORE, ROUND, Operation.REATTEMPT)) as shop:
        decision = await shop.confirm(MORNING)
        assert await shop.drain(seconds=9) == (Unresolved(decision, handed_over=False),)
        shop.wait(2 * DAY)
        [result] = await shop.recover()
        assert result == Refused(decision, WriteOp.REATTEMPT, RejectCode.BAD_DATE)
        assert shop.road.seen[-1].method == "GET"
        assert shop.effects == []


async def lose_every_trace(shop: Desk) -> uuid.UUID:
    """The booking happened, we know nothing of it, and the courier forgot our key."""
    decision = await shop.confirm(MORNING)
    assert await shop.drain(seconds=18) == (Unresolved(decision, handed_over=False),)
    assert len(shop.effects) == 1
    shop.forget_keys()
    shop.wait(2 * DAY)
    return decision


BLIND = FaultPlan(
    script=[
        *(FaultRule(Fault.LOST_RESPONSE, Operation.REATTEMPT, nth=call) for call in ROUND),
        *(FaultRule(Fault.ERROR_BEFORE, Operation.SHIPMENT, nth=call) for call in ROUND),
    ]
)


async def test_refused_after_an_unknown_that_did_write(engine: AsyncEngine) -> None:
    """The refusal is about today's date. The booking exists, and saying "refused" is a lie."""
    async with desk(engine, BLIND) as shop:
        decision = await lose_every_trace(shop)
        assert await shop.recover() == [Settled(decision)]
        assert len(shop.effects) == 1


async def test_not_found_after_an_unknown_is_not_a_refusal(engine: AsyncEngine) -> None:
    async with desk(engine, BLIND) as shop:
        decision = await lose_every_trace(shop)
        [tenant] = shop.tms.app._tenants.values()
        del tenant.shipments[shop.tms.awb]
        assert await shop.recover_until_done() == [Unresolved(decision, handed_over=True)]


async def test_a_courier_that_is_away_does_not_remove_an_older_doubt(engine: AsyncEngine) -> None:
    """The second round wrote nothing. The first one did, so the row must not look unsent."""
    away = [FaultRule(Fault.RATE_LIMIT, Operation.REATTEMPT, nth=call) for call in range(6, 11)]
    async with desk(engine, FaultPlan(script=[*BLIND.script, *away])) as shop:
        decision = await shop.confirm(MORNING)
        assert await shop.drain(seconds=18) == (Unresolved(decision, handed_over=False),)
        shop.wait(20)
        assert await shop.recover() == [Settled(decision)]
        assert len(shop.road.writes) == 10
        [row] = await shop.rows()
        assert row.confirmation is not None
        assert row.confirmation["proof"] == "read"
        assert len(shop.effects) == 1


# --- a wrong key, and a courier that is away ------------------------------------------


@pytest.mark.parametrize("in_doubt", [False, True])
async def test_a_refused_api_key_goes_to_a_person_at_once(
    engine: AsyncEngine, in_doubt: bool
) -> None:
    async with desk(engine, BLIND if in_doubt else None) as shop:
        if in_doubt:
            await lose_every_trace(shop)
        else:
            await shop.confirm(MORNING, STOP)
        rounds = (await shop.rows())[0].attempts
        shop.close_account()
        shop.wait(20)
        [result] = await shop.recover()
        assert result == Unresolved(result.decision_id, handed_over=True)
        row = (await shop.rows())[0]
        assert (row.state, row.error_code) == ("handed_over", "UNAUTHORIZED")
        assert row.attempts == rounds + 1
        assert (row.in_doubt_since is not None) is in_doubt
        event = [event for event in await shop.events() if event.outbox_id == row.id][-1]
        assert event.data["may_have_happened"] is in_doubt


async def test_no_key_any_more_goes_to_a_person(engine: AsyncEngine) -> None:
    async def no_client(tenant_id: uuid.UUID) -> None:
        return None

    async with desk(engine) as shop:
        decision = await shop.confirm(MORNING)
        shop.wait(20)
        reports = [report async for report in shop.outbox.recover(no_client)]
        assert [report.result for report in reports] == [Unresolved(decision, handed_over=True)]
        [row] = await shop.rows()
        assert (row.error_code, row.in_doubt_since) == ("NO_API_KEY", None)
        assert shop.road.seen == []


async def test_a_courier_that_is_away_gets_more_time(engine: AsyncEngine) -> None:
    async with desk(engine, failing(Fault.RATE_LIMIT, range(1, 11))) as shop:
        decision = await shop.confirm(MORNING)
        assert await shop.drain(seconds=12) == (Unresolved(decision, handed_over=False),)
        [row] = await shop.rows()
        # Nothing was written, so there is nothing to doubt.
        assert (row.state, row.error_code) == ("queued", "UNAVAILABLE")
        assert row.in_doubt_since is None
        assert {seen.method for seen in shop.road.seen} == {"POST"}
        assert await shop.recover_until_done() == [Settled(decision)]


async def test_a_refusal_after_the_courier_was_away_needs_no_read(engine: AsyncEngine) -> None:
    async with desk(engine, failing(Fault.RATE_LIMIT, ROUND)) as shop:
        await shop.confirm(BAD_ADDRESS)
        [result] = await shop.drain()
        assert isinstance(result, Refused)
        assert {seen.method for seen in shop.road.seen} == {"POST"}


async def test_a_courier_that_stays_away_is_handed_over(engine: AsyncEngine) -> None:
    async with desk(engine, always(Fault.RATE_LIMIT)) as shop:
        decision = await shop.confirm(MORNING, STOP)
        assert await shop.recover_until_done() == [Unresolved(decision, handed_over=True)]
        assert await shop.states() == ["handed_over", "handed_over"]
        assert {row.in_doubt_since for row in await shop.rows()} == {None}


async def test_a_key_that_belongs_to_another_shipment_is_never_retried(
    engine: AsyncEngine,
) -> None:
    async with desk(engine) as shop:
        decision = await shop.confirm(RTO)
        [row] = await shop.rows()
        other = shop.tms.app.seed_shipment(shop.tms.key.secret.get_secret_value())
        await shop.tms.client.write(other, WriteOp.RTO, {}, row.idempotency_key)
        calls = len(shop.road.seen)
        assert await shop.drain() == (Unresolved(decision, handed_over=True),)
        assert len(shop.road.seen) == calls + 1
        assert shop.effects == []


# --- STOP -----------------------------------------------------------------------------


@pytest.mark.parametrize("decisions", [[[MORNING, STOP]], [[MORNING], [STOP]]])
async def test_a_confirmed_booking_goes_before_the_stop(
    engine: AsyncEngine, decisions: list[list[WriteIntent]]
) -> None:
    async with desk(engine, failing(Fault.LOST_RESPONSE, ROUND)) as shop:
        for writes in decisions:
            await shop.confirm(*writes)
        assert {type(result) for result in await shop.drain()} == {Settled}
        assert shop.done == wanted(MORNING, STOP)


@pytest.mark.parametrize("decisions", [[[ADDRESS, MORNING, STOP]], [[ADDRESS, MORNING], [STOP]]])
async def test_an_unknown_write_does_not_hold_the_stop_for_ever(
    engine: AsyncEngine, decisions: list[list[WriteIntent]]
) -> None:
    async with desk(engine, always(Fault.ERROR_BEFORE, Operation.ADDRESS)) as shop:
        first, *_ = [await shop.confirm(*writes) for writes in decisions]
        assert Unresolved(first, handed_over=True) in await shop.recover_until_done()
        assert await shop.states() == ["handed_over", "dropped", "settled"]
        # The booking belongs to the address that a person must look at now.
        assert shop.done == wanted(STOP)


async def test_a_refused_stop_does_not_hide_an_unconfirmed_booking(engine: AsyncEngine) -> None:
    """`on_rejected` for an opt-out tells the customer that the booking is done."""
    async with desk(engine, always(Fault.ERROR_BEFORE, Operation.REATTEMPT)) as shop:
        decision = await shop.confirm(MORNING, STOP)
        for _ in range(MAX_ROUNDS - 1):
            shop.wait(301)
            assert await shop.recover() == []
        [tenant] = shop.tms.app._tenants.values()
        del tenant.shipments[shop.tms.awb]
        shop.wait(301)
        assert await shop.recover() == [Unresolved(decision, handed_over=True)]
        assert await shop.states() == ["handed_over", "rejected"]


# --- taken back by the customer ---------------------------------------------------------


async def test_what_was_never_sent_is_dropped_at_once(engine: AsyncEngine) -> None:
    async with desk(engine) as shop:
        decision = await shop.confirm(ADDRESS, MORNING)
        [taken] = await shop.withdraw(WriteOp.REATTEMPT)
        assert (taken.decision_id, taken.write, taken.is_new) == (decision, MORNING, True)
        assert await shop.states() == ["queued", "dropped"]
        assert await shop.drain() == (Withdrawn(decision, (WriteOp.ADDRESS,), ()),)
        assert shop.done == wanted(ADDRESS)
        assert ("reattempt", "write_dropped") in await shop.story()


async def test_a_stop_cannot_be_taken_back(engine: AsyncEngine) -> None:
    async with desk(engine) as shop:
        await shop.confirm(MORNING, STOP)
        assert len(await shop.withdraw(*WriteOp)) == 1
        await shop.drain()
        assert shop.done == wanted(STOP)


async def test_a_withdrawal_that_is_rolled_back_changes_nothing(engine: AsyncEngine) -> None:
    async with desk(engine) as shop, session_factory(engine)() as session:
        decision = await shop.confirm(MORNING)
        ids = (shop.conversation_id, shop.shipment_id)
        assert await shop.outbox.withdraw(session, *ids, [WriteOp.REATTEMPT])
        await session.rollback()
        assert await shop.drain() == (Settled(decision),)


async def test_nothing_is_sent_while_the_customer_is_changing_their_mind(
    engine: AsyncEngine,
) -> None:
    """The worker comes in the middle of the transaction that stores the message."""
    async with desk(engine) as shop, session_factory(engine)() as session:
        decision = await shop.confirm(MORNING)
        ids = (shop.conversation_id, shop.shipment_id)
        await shop.outbox.withdraw(session, *ids, [WriteOp.REATTEMPT])
        worker = asyncio.create_task(shop.drain())
        await asyncio.sleep(0.2)
        assert not worker.done()
        await session.commit()
        assert await worker == (Withdrawn(decision, (), ()),)
        assert shop.road.seen == []


async def test_taken_back_between_the_answer_and_saving_it(engine: AsyncEngine) -> None:
    async with desk(engine) as shop:
        decision = await shop.confirm(MORNING)
        reached, go_on = asyncio.Event(), asyncio.Event()
        shop.outbox.pause = reached, go_on
        sending = asyncio.create_task(shop.drain())
        await reached.wait()
        [taken] = await shop.withdraw(WriteOp.REATTEMPT)
        assert taken.in_doubt
        go_on.set()
        done = (WriteOp.REATTEMPT,)
        assert await sending == (Withdrawn(decision, done, too_late=done),)
        assert await shop.states() == ["settled"]


@pytest.mark.parametrize("wrote", [False, True])
async def test_a_doubtful_write_is_only_looked_up(engine: AsyncEngine, wrote: bool) -> None:
    fault = Fault.LOST_RESPONSE if wrote else Fault.ERROR_BEFORE
    async with desk(engine, always(fault)) as shop:
        decision = await shop.confirm(MORNING)
        await shop.drain(seconds=9)
        sent = len(shop.road.writes)
        assert [one.is_new for one in await shop.withdraw(WriteOp.REATTEMPT)] == [True]
        assert [one.is_new for one in await shop.withdraw(WriteOp.REATTEMPT)] == [False]
        assert await shop.states() == ["unknown"]
        shop.tms.app._picker = FaultPicker(FaultPlan())
        shop.tms.app._faults = FaultPlan()
        done = (WriteOp.REATTEMPT,) if wrote else ()
        assert await shop.drain() == (Withdrawn(decision, done, done),)
        assert len(shop.road.writes) == sent
        assert await shop.states() == ["settled" if wrote else "dropped"]


async def test_the_look_comes_a_while_after_the_last_request(engine: AsyncEngine) -> None:
    """A request that we gave up on may still arrive. Give it time before we say "no trace"."""
    async with desk(engine, always(Fault.ERROR_BEFORE)) as shop:
        await shop.confirm(MORNING)
        for _ in range(6):
            shop.wait(301)
            await shop.recover()
        before = shop.tms.time.clock.now()
        await shop.withdraw(WriteOp.REATTEMPT)
        [row] = await shop.rows()
        # Sooner than the usual pause, because the customer waits. But not at once.
        assert (row.next_try_at - before).total_seconds() == pytest.approx(5, abs=0.1)


async def test_a_waiting_customer_shortens_the_pause(engine: AsyncEngine) -> None:
    async with desk(engine, always(Fault.ERROR_BEFORE)) as shop:
        await shop.confirm(MORNING)
        for _ in range(6):
            shop.wait(301)
            await shop.recover()
        now = shop.tms.time.clock.now()
        pauses = []
        for _ in range(2):
            async with session_factory(engine).begin() as session:
                await shop.outbox.hurry(session, shop.shipment_id)
            [row] = await shop.rows()
            pauses.append((row.next_try_at - now).total_seconds())
            shop.wait(1)
        # Asking again does not put it off.
        assert pauses == pytest.approx([5, 5], abs=0.1)


async def test_an_answer_does_not_wait_for_a_late_try(engine: AsyncEngine) -> None:
    """The courier refuses every write. After two rounds the customer hears how it stands, and
    the worker goes on: a minute of silence would not make the answer better."""
    async with desk(engine, always(Fault.ERROR_BEFORE, Operation.REATTEMPT)) as shop:
        decision = await shop.confirm(MORNING)
        timer = shop.tms.time.timer
        started = timer()
        assert await shop.drain() == (Unresolved(decision, handed_over=False),)
        assert timer() - started < 30
        [row] = await shop.rows()
        assert row.attempts == 2
        # The next try is ten seconds away, so another answer comes at once.
        started = timer()
        assert await shop.drain() == (Unresolved(decision, handed_over=False),)
        assert timer() - started < 1
        shop.tms.app._picker = FaultPicker(FaultPlan())
        shop.wait(301)
        assert await shop.recover_until_done() == [Settled(decision)]
        assert shop.done == wanted(MORNING)


async def test_a_withdrawn_write_that_nobody_can_look_up_goes_to_a_person(
    engine: AsyncEngine,
) -> None:
    async with desk(engine, always(Fault.ERROR_BEFORE)) as shop:
        decision = await shop.confirm(MORNING)
        await shop.drain(seconds=9)
        await shop.withdraw(WriteOp.REATTEMPT)
        assert await shop.recover_until_done() == [Unresolved(decision, handed_over=True)]
        [row] = await shop.rows()
        assert (row.state, row.error_code, row.attempts) == ("handed_over", "NO_ANSWER", MAX_ROUNDS)


async def test_a_refusal_of_what_nobody_wants_is_no_news(engine: AsyncEngine) -> None:
    async with desk(engine) as shop:
        decision = await shop.confirm(SUNDAY)
        reached, go_on = asyncio.Event(), asyncio.Event()
        shop.outbox.pause = reached, go_on
        sending = asyncio.create_task(shop.drain())
        await reached.wait()
        await shop.withdraw(WriteOp.REATTEMPT)
        go_on.set()
        assert await sending == (Withdrawn(decision, (), ()),)


# --- a courier whose records are wrong ------------------------------------------------


def wrong_slot(method: str, content: dict[str, Any]) -> dict[str, Any]:
    if content.get("next_attempt"):
        content["next_attempt"]["slot"] = "afternoon"
    return content


async def test_a_wrong_answer_is_settled_by_a_good_read(engine: AsyncEngine) -> None:
    async with desk(engine) as shop:
        shop.road.change = lambda method, content: (
            wrong_slot(method, content) if method == "POST" else content
        )
        decision = await shop.confirm(MORNING)
        assert await shop.drain() == (Settled(decision),)
        assert [seen.method for seen in shop.road.seen] == ["POST", "GET"]


async def test_a_record_that_stays_wrong_goes_to_a_person(engine: AsyncEngine) -> None:
    async with desk(engine) as shop:
        shop.road.change = wrong_slot
        decision = await shop.confirm(MORNING)
        assert await shop.drain() == (Unresolved(decision, handed_over=False),)
        assert await shop.recover_until_done() == [Unresolved(decision, handed_over=True)]
        [row] = await shop.rows()
        assert (row.state, row.error_code) == ("handed_over", "MISMATCH")
        assert row.attempts == MAX_ROUNDS
        assert row.confirmation is None
        assert len(shop.effects) == 1
        assert_one_key_one_body(shop, MORNING)
        last = (await shop.events())[-1]
        assert last.kind == "write_handed_over"
        assert last.data == {
            "op": "reattempt",
            "code": "MISMATCH",
            "attempts": MAX_ROUNDS,
            "may_have_happened": True,
            "courier": {
                "status": "REATTEMPT_SCHEDULED",
                "date": "2026-12-22",
                "slot": "afternoon",
                "differs": ["slot"],
            },
        }


async def test_the_pauses_grow(engine: AsyncEngine) -> None:
    async with desk(engine, always(Fault.ERROR_BEFORE)) as shop:
        await shop.confirm(MORNING)
        shop.wait(20)
        pauses = []
        for _ in range(MAX_ROUNDS - 1):
            await shop.recover()
            [row] = await shop.rows()
            pauses.append((row.next_try_at - shop.tms.time.clock.now()).total_seconds())
            shop.wait(pauses[-1] + 0.1)
        assert pauses == pytest.approx([5, 10, 20, 40, 80, 160, 300, 300, 300, 300, 300], abs=0.1)


# --- saving a decision ----------------------------------------------------------------


async def test_nothing_is_sent_before_the_commit(engine: AsyncEngine) -> None:
    async with desk(engine) as shop, session_factory(engine)() as session:
        await shop.outbox.enqueue(session, shop.conversation_id, shop.shipment_id, [MORNING])
        shop.wait(20)
        assert await shop.drain() == ()
        assert await shop.recover() == []
        await session.rollback()
        assert await shop.drain() == ()
        assert shop.road.seen == []
        assert await shop.rows() == []
        assert await shop.events() == []


@pytest.mark.parametrize("writes", [[], [MORNING, ADDRESS], [STOP, MORNING], [MORNING, EVENING]])
async def test_a_decision_in_the_wrong_order_is_an_error(
    engine: AsyncEngine, writes: list[WriteIntent]
) -> None:
    async with desk(engine) as shop:
        with pytest.raises(ValueError, match="courier order"):
            await shop.confirm(*writes)


async def test_a_conversation_about_another_shipment_is_an_error(engine: AsyncEngine) -> None:
    async with desk(engine) as shop, session_factory(engine)() as session:
        with pytest.raises(NoResultFound):
            await shop.outbox.enqueue(session, shop.conversation_id, uuid.uuid4(), [MORNING])


async def test_two_decisions_saved_at_the_same_moment(engine: AsyncEngine) -> None:
    """The one with the lower number is committed later, while the other is in doubt."""
    plan = failing(Fault.ERROR_BEFORE, ROUND, Operation.REATTEMPT)
    async with desk(engine, plan) as shop, session_factory(engine)() as slow:
        await shop.outbox.enqueue(slow, shop.conversation_id, shop.shipment_id, [PREPAID])
        await shop.confirm(MORNING)
        await shop.drain(seconds=9)
        await slow.commit()
        assert await shop.states() == ["queued", "unknown"]
        assert {type(result) for result in await shop.drain()} == {Settled}
        assert shop.done == wanted(MORNING, PREPAID)


async def test_a_drain_without_time_sends_nothing(engine: AsyncEngine) -> None:
    """A call that is cut off at once could write, and we would not know."""
    async with desk(engine) as shop:
        decision = await shop.confirm(MORNING)
        assert await shop.drain(seconds=1) == (Unresolved(decision, handed_over=False),)
        assert shop.road.seen == []
        assert await shop.states() == ["queued"]


async def test_no_connection_is_held_during_a_courier_call(engine: AsyncEngine) -> None:
    held = []
    async with desk(engine) as shop:

        def look(method: str, content: dict[str, Any]) -> dict[str, Any]:
            assert isinstance(engine.pool, QueuePool)
            held.append(engine.pool.checkedout())
            return content

        shop.road.change = look
        await shop.confirm(ADDRESS, MORNING)
        await shop.drain()
        assert held == [0, 0]


# --- the timeline ---------------------------------------------------------------------


async def test_the_timeline_tells_the_story(engine: AsyncEngine) -> None:
    async with desk(engine, failing(Fault.ERROR_BEFORE, ROUND, Operation.REATTEMPT)) as shop:
        await shop.confirm(PREPAID, MORNING)
        await shop.drain()
        await shop.confirm(BAD_ADDRESS, EVENING)
        await shop.drain()
        assert await shop.story() == [
            ("payment-mode", "write_queued"),
            ("reattempt", "write_queued"),
            ("payment-mode", "write_sent"),
            ("payment-mode", "write_settled"),
            ("reattempt", "write_sent"),
            ("reattempt", "write_unknown"),
            ("reattempt", "write_sent"),
            ("reattempt", "write_settled"),
            ("address", "write_queued"),
            ("reattempt", "write_queued"),
            ("address", "write_sent"),
            ("address", "write_refused"),
            ("reattempt", "write_dropped"),
        ]
        events = await shop.events()
        assert events[7].data["confirmation"] == {
            "proof": "answer",
            "status": "REATTEMPT_SCHEDULED",
            "date": "2026-12-22",
            "slot": "morning",
        }
        assert events[11].data["code"] == "NOT_SERVICEABLE"
        assert {event.conversation_id for event in events} == {shop.conversation_id}


async def test_the_timeline_holds_nothing_personal(engine: AsyncEngine) -> None:
    secret = WriteIntent(
        WriteOp.ADDRESS, {"line1": "CANARY Lane 7", "landmark": "CANARY Gate", "pincode": "400021"}
    )

    def wrong(method: str, content: dict[str, Any]) -> dict[str, Any]:
        content["address"]["landmark"] = "CANARY Temple"
        return content

    async with desk(engine) as shop:
        good = await shop.confirm(secret, PREPAID)
        await shop.drain()
        await shop.tell(good)
        shop.road.change = wrong
        await shop.confirm(secret)
        await shop.recover_until_done()
        assert (await shop.states())[-1] == "handed_over"
        stored = json.dumps([event.data for event in await shop.events()])
        api_key = shop.tms.key.secret.get_secret_value()
        for private in ("CANARY", "400021", "9000000001", "Test Customer", "https", api_key):
            assert private not in stored
