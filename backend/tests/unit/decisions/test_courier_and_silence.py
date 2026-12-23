"""What happens when the customer is silent or the courier refuses a confirmed write."""

from dataclasses import replace
from datetime import datetime

import pytest

from secondknock.clock import IST
from secondknock.contracts import (
    AddressDraft,
    BrandPolicy,
    ConversationState,
    DayWord,
    Decision,
    DecisionContext,
    Intent,
    Language,
    Lifecycle,
    Reason,
    Slot,
    TemplateRef,
    Understanding,
    WriteOp,
)
from secondknock.decisions.decide import decide, on_rejected, on_silence, open_conversation
from secondknock.decisions.state import HandoverReason, settled

TUESDAY = datetime(2026, 12, 22, 10, 0, tzinfo=IST)
CTX = DecisionContext(now=TUESDAY, city="Pune")
START = open_conversation(Reason.ADDRESS, Language.EN, BrandPolicy()).state

YES = Understanding(frozenset({Intent.CONFIRM}), "rule")
STOP = Understanding(frozenset({Intent.OPT_OUT}), "rule")
EVENING = Understanding(
    frozenset({Intent.RESCHEDULE}), "rule", day=DayWord.TOMORROW, slot=Slot.EVENING
)
ADDRESS = Understanding(
    frozenset({Intent.ADDRESS}),
    "local_address",
    address=AddressDraft("12 Example Road", "Example School", "560038"),
)
NEW_PINCODE = replace(ADDRESS, address=AddressDraft(pincode="400021"))


def after(*messages: Understanding, start: ConversationState = START) -> Decision:
    """Send messages without an answer from the courier to the last one."""
    decision = Decision(start)
    for u in messages:
        state = settled(decision.state) if decision.writes else decision.state
        decision = decide(state, u, CTX)
    return decision


def keys(replies: tuple[TemplateRef, ...]) -> list[str]:
    return [ref.key for ref in replies]


def ops(decision: Decision) -> list[str]:
    return [write.op.value for write in decision.writes]


# --- silence --------------------------------------------------------------------------


def test_the_first_silence_gets_one_reminder_and_the_second_a_person() -> None:
    first = on_silence(START, reminded=False)
    assert keys(first.replies) == ["reminder"]
    assert first.handover_reason is None

    second = on_silence(first.state, reminded=True)
    assert second.replies == ()
    assert second.handover_reason == HandoverReason.NO_REPLY
    assert second.state.lifecycle is Lifecycle.HANDED_OVER


def test_a_reminder_repeats_a_waiting_confirmation() -> None:
    reminder = on_silence(after(EVENING).state, reminded=False)
    assert keys(reminder.replies)[0] == "reminder"
    assert keys(reminder.replies)[-1] == "confirm"
    assert ops(decide(reminder.state, YES, CTX)) == ["reattempt"]


def test_a_saved_fix_without_a_slot_has_its_own_reason() -> None:
    state = settled(after(ADDRESS, YES).state)
    assert keys(on_silence(state, reminded=False).replies) == ["reminder_slot"]
    assert on_silence(state, reminded=True).handover_reason == HandoverReason.FIX_SAVED_NO_SLOT


@pytest.mark.parametrize(
    "lifecycle",
    [
        Lifecycle.WRITING,
        Lifecycle.DONE,
        Lifecycle.HANDED_OVER,
        Lifecycle.OPTED_OUT,
        Lifecycle.CLOSED,
    ],
)
@pytest.mark.parametrize("reminded", [False, True])
def test_no_reminder_when_we_are_not_waiting(lifecycle: Lifecycle, reminded: bool) -> None:
    state = replace(START, lifecycle=lifecycle)
    assert on_silence(state, reminded) == Decision(state)


# --- the courier refuses --------------------------------------------------------------


@pytest.mark.parametrize(
    ("code", "key"),
    [("BAD_PINCODE", "pincode_bad_format"), ("NOT_SERVICEABLE", "pincode_not_served")],
)
def test_a_refused_pincode_is_asked_again_and_counts_as_a_failure(code: str, key: str) -> None:
    refused = on_rejected(after(ADDRESS, YES).state, WriteOp.ADDRESS, code, CTX)
    assert refused.replies == (TemplateRef(key, {"pincode": "560038"}),)
    assert refused.state.pincode_failures == 1
    assert refused.writes == ()

    again = after(NEW_PINCODE, YES, start=refused.state)
    assert dict(again.writes[0].payload) == {
        "line1": "12 Example Road",
        "landmark": "Example School",
        "pincode": "400021",
    }


def test_the_third_refused_pincode_goes_to_a_person() -> None:
    state = replace(after(ADDRESS, YES).state, pincode_failures=2)
    refused = on_rejected(state, WriteOp.ADDRESS, "NOT_SERVICEABLE", CTX)
    assert refused.handover_reason == HandoverReason.PINCODE_FAILURES


def test_a_booking_behind_a_refused_address_waits_for_a_new_yes() -> None:
    state = after(ADDRESS, EVENING, YES).state
    refused = on_rejected(state, WriteOp.ADDRESS, "NOT_SERVICEABLE", CTX)
    assert refused.writes == ()
    assert decide(refused.state, YES, CTX).writes == ()
    assert ops(after(NEW_PINCODE, YES, start=refused.state)) == ["address", "reattempt"]


def test_a_refused_first_line_asks_for_the_street() -> None:
    refused = on_rejected(after(ADDRESS, YES).state, WriteOp.ADDRESS, "BAD_ADDRESS", CTX)
    assert keys(refused.replies) == ["ask_street"]
    street = replace(ADDRESS, address=AddressDraft("12 Example Road, Sample Nagar"))
    assert dict(after(street, YES, start=refused.state).writes[0].payload) == {
        "line1": "12 Example Road, Sample Nagar",
        "landmark": "Example School",
        "pincode": "560038",
    }


def test_after_midnight_the_nearest_day_is_offered_again() -> None:
    today = replace(EVENING, day=DayWord.TODAY)
    state = after(today, YES).state
    midnight = replace(CTX, now=datetime(2026, 12, 23, 0, 1, tzinfo=IST))
    refused = on_rejected(state, WriteOp.REATTEMPT, "BAD_DATE", midnight)
    assert keys(refused.replies)[0] == "day_past"
    assert refused.writes == ()
    accepted = decide(refused.state, YES, midnight)
    assert dict(accepted.writes[0].payload) == {"date": "2026-12-23", "slot": "evening"}


@pytest.mark.parametrize(
    ("code", "note"),
    [("SUNDAY", "day_sunday"), ("BAD_DATE", "day_refused"), ("BAD_SLOT", "day_refused")],
)
def test_a_day_that_only_the_courier_refuses_is_not_offered_again(code: str, note: str) -> None:
    refused = on_rejected(after(EVENING, YES).state, WriteOp.REATTEMPT, code, CTX)
    assert keys(refused.replies)[0] == note
    assert refused.state.lifecycle is Lifecycle.AWAITING_CONFIRMATION
    assert refused.state.pending is not None
    offered = refused.state.pending.writes[0].payload
    assert dict(offered) == {"date": "2026-12-24", "slot": "evening"}


def test_what_was_done_before_the_refusal_is_told_and_kept() -> None:
    state = after(ADDRESS, EVENING, YES).state
    refused = on_rejected(state, WriteOp.REATTEMPT, "BAD_DATE", CTX)
    assert keys(refused.replies)[0] == "done_address"
    assert refused.state.needs_slot
    # The address is saved, so only the booking is written now.
    assert ops(decide(refused.state, YES, CTX)) == ["reattempt"]


@pytest.mark.parametrize(
    ("messages", "op", "code"),
    [
        ((EVENING, YES), WriteOp.REATTEMPT, "SOMETHING_NEW"),
        ((ADDRESS, YES), WriteOp.ADDRESS, "SUNDAY"),
        ((EVENING,), WriteOp.REATTEMPT, "BAD_DATE"),
    ],
    ids=["unknown code", "code of another write", "moved on"],
)
def test_any_other_refusal_goes_to_a_person(
    messages: tuple[Understanding, ...], op: WriteOp, code: str
) -> None:
    refused = on_rejected(after(*messages).state, op, code, CTX)
    assert refused.handover_reason == HandoverReason.COURIER_REFUSED
    assert refused.writes == ()
    assert keys(refused.replies) == ["handover"]
    assert refused.state.pending is None


def test_a_refusal_of_a_write_we_do_not_know_keeps_the_real_one_in_flight() -> None:
    writing = after(ADDRESS, YES).state
    refused = on_rejected(writing, WriteOp.REATTEMPT, "BAD_DATE", CTX)
    assert refused.handover_reason == HandoverReason.COURIER_REFUSED
    assert refused.state.pending == writing.pending
    assert settled(refused.state).facts.address == AddressDraft(
        "12 Example Road", "Example School", "560038"
    )


def test_a_customer_the_courier_has_opted_out_gets_no_message() -> None:
    refused = on_rejected(after(EVENING, YES).state, WriteOp.REATTEMPT, "OPTED_OUT", CTX)
    assert refused.state.lifecycle is Lifecycle.OPTED_OUT
    assert refused.handover_reason == HandoverReason.COURIER_SAYS_OPTED_OUT
    assert (refused.replies, refused.writes, refused.on_settled) == ((), (), ())


def test_a_refused_booking_does_not_stop_the_opt_out_behind_it() -> None:
    both = replace(YES, intents=YES.intents | STOP.intents)
    refused = on_rejected(after(EVENING, both).state, WriteOp.REATTEMPT, "BAD_DATE", CTX)
    assert ops(refused) == ["opt-out"]
    assert keys(refused.on_settled) == ["opted_out"]
    assert refused.replies == ()
    assert refused.state.lifecycle is Lifecycle.OPTED_OUT
    assert refused.handover_reason == HandoverReason.COURIER_REFUSED


def test_a_refused_opt_out_still_blocks_and_tells_the_desk() -> None:
    refused = on_rejected(after(STOP).state, WriteOp.OPT_OUT, "SOMETHING_NEW", CTX)
    assert refused.state.lifecycle is Lifecycle.OPTED_OUT
    assert keys(refused.replies) == ["opted_out"]
    assert refused.handover_reason == HandoverReason.COURIER_REFUSED
