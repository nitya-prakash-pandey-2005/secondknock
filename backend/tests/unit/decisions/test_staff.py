"""What a person of the team may do for a customer, without a database and without a courier."""

from dataclasses import replace
from datetime import date, datetime

import pytest

from secondknock.clock import IST
from secondknock.contracts import (
    AddressDraft,
    ConversationState,
    Decision,
    DecisionContext,
    Facts,
    Language,
    Lifecycle,
    Pending,
    PincodeStatus,
    Reason,
    Slot,
    StaffBasis,
    TemplateRef,
    WriteIntent,
    WriteOp,
)
from secondknock.decisions.plan import booking_write
from secondknock.decisions.staff import (
    RETURN_REASONS,
    NotPossible,
    act,
    address_write,
    possible_slots,
    return_write,
)

MONDAY = datetime(2026, 12, 21, 10, tzinfo=IST)
CONTEXT = DecisionContext(now=MONDAY, city="Mumbai", pincode=PincodeStatus.OK)
NOTHING = AddressDraft()
NEW = AddressDraft("Flat 12, Example Heights", None, "400021")
WAITING = ConversationState(
    lifecycle=Lifecycle.AWAITING_CUSTOMER, reason=Reason.OTHER, language=Language.EN
)
BOOKED = replace(
    WAITING,
    lifecycle=Lifecycle.DONE,
    facts=Facts(on_date=date(2026, 12, 22), slot=Slot.EVENING),
)
PREPAID = WriteIntent(WriteOp.PREPAID, {"mode": "prepaid"})
STOP = WriteIntent(WriteOp.OPT_OUT)


def decided(state: ConversationState, write: WriteIntent) -> Decision:
    decision = act(state, write, CONTEXT, NOTHING)
    assert isinstance(decision, Decision)
    return decision


@pytest.mark.parametrize("lifecycle", [one for one in Lifecycle if one is not Lifecycle.OPTED_OUT])
def test_an_action_replaces_what_the_bot_had_proposed(lifecycle: Lifecycle) -> None:
    proposed = Pending((booking_write(date(2026, 12, 24), Slot.MORNING),))
    write = booking_write(date(2026, 12, 23), Slot.MORNING)
    decision = decided(replace(WAITING, lifecycle=lifecycle, pending=proposed), write)
    assert decision.writes == (write,)
    assert decision.state.pending == Pending((write,))
    assert decision.state.lifecycle is Lifecycle.WRITING
    # Nothing is said before the courier has confirmed it.
    assert decision.replies == decision.on_unresolved == ()
    day = {"date": "2026-12-23", "slot": "morning"}
    assert decision.on_settled == (TemplateRef("done_reattempt", day),)


def test_a_day_is_still_needed_after_a_correction_unless_one_is_booked() -> None:
    assert decided(WAITING, address_write(NEW)).state.needs_slot
    assert decided(WAITING, PREPAID).state.needs_slot
    assert not decided(BOOKED, address_write(NEW)).state.needs_slot
    assert not decided(WAITING, return_write(StaffBasis.ASKED_BY_PHONE)).state.needs_slot


@pytest.mark.parametrize(
    ("changed", "told"),
    [
        # Nothing of the old address, because the customer never wrote it here.
        ({"landmark": "Blue gate"}, [("done_address_part", "Blue gate")]),
        ({"line1": "Flat 7, Example Lane"}, [("done_address_part", "Flat 7, Example Lane")]),
        (
            {"landmark": "Blue gate", "pincode": "400022"},
            [("done_address_part", "Blue gate, 400022")],
        ),
        (
            {"line1": "Flat 7, Example Lane", "landmark": "Blue gate", "pincode": "400022"},
            [("done_address", "Flat 7, Example Lane, Blue gate, 400022")],
        ),
        ({"landmark": None}, []),
    ],
)
def test_the_customer_reads_only_the_changed_parts_of_an_address(
    changed: dict[str, str | None], told: list[tuple[str, str]]
) -> None:
    old = replace(NEW, landmark="Old mill")
    decision = act(WAITING, address_write(replace(old, **changed)), CONTEXT, old)
    assert isinstance(decision, Decision)
    assert decision.on_settled == tuple(TemplateRef(key, {"address": at}) for key, at in told)
    # The courier always gets all of it.
    assert decision.writes == (address_write(replace(old, **changed)),)


def test_a_stop_says_nothing_and_leaves_open_writes_alone() -> None:
    sent = Pending((PREPAID,))
    decision = decided(replace(WAITING, lifecycle=Lifecycle.WRITING, pending=sent), STOP)
    assert decision.writes == (STOP,)
    assert decision.state.lifecycle is Lifecycle.OPTED_OUT
    assert decision.state.pending == sent
    assert decision.replies == decision.on_settled == decision.on_unresolved == ()
    # A proposal is not with the courier, so it is dropped.
    asked = replace(WAITING, lifecycle=Lifecycle.AWAITING_CONFIRMATION, pending=sent)
    assert decided(asked, STOP).state.pending is None


@pytest.mark.parametrize(
    ("write", "context", "refusal"),
    [
        (address_write(NEW), replace(CONTEXT, pincode=PincodeStatus.NOT_SERVED), "not_served"),
        (address_write(NEW), replace(CONTEXT, pincode=PincodeStatus.BAD_FORMAT), "bad_pincode"),
        (address_write(replace(NEW, pincode=None)), CONTEXT, "bad_pincode"),
        (address_write(replace(NEW, line1="B-17")), CONTEXT, "bad_address"),
        (address_write(replace(NEW, line1=None)), CONTEXT, "bad_address"),
        (PREPAID, replace(CONTEXT, payment_mode="PREPAID"), "already_done"),
        (PREPAID, replace(CONTEXT, payment_mode="PREPAID_PENDING"), "already_done"),
    ],
)
def test_refused_before_the_courier_hears_of_it(
    write: WriteIntent, context: DecisionContext, refusal: str
) -> None:
    found = act(WAITING, write, context, NOTHING)
    assert isinstance(found, NotPossible)
    assert found.endswith(refusal)


def test_after_a_return_only_a_stop_is_possible() -> None:
    returned = replace(WAITING, lifecycle=Lifecycle.DONE, facts=Facts(cancel=True))
    back = return_write(StaffBasis.ASKED_IN_CHAT)
    assert act(returned, back, CONTEXT, NOTHING) is NotPossible.ALREADY_DONE
    for write in (PREPAID, address_write(NEW), booking_write(date(2026, 12, 23), Slot.MORNING)):
        assert act(returned, write, CONTEXT, NOTHING) is NotPossible.RETURNING
    assert decided(returned, STOP).writes == (STOP,)


def test_every_basis_has_a_reason_for_a_return() -> None:
    assert set(RETURN_REASONS) == set(StaffBasis)


@pytest.mark.parametrize(
    ("hour", "today"),
    [
        (8, ("morning", "afternoon", "evening")),
        (9, ("afternoon", "evening")),
        (12, ("evening",)),
        (16, ()),
        (23, ()),
    ],
)
def test_a_slot_that_has_begun_is_not_offered(hour: int, today: tuple[str, ...]) -> None:
    slots = possible_slots(MONDAY.replace(hour=hour))
    assert list(slots) == [date(2026, 12, day) for day in (21, 22, 23, 24)]
    assert slots[date(2026, 12, 21)] == today
    assert len(slots[date(2026, 12, 22)]) == 3
