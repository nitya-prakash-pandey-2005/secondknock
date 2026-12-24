"""What nobody understood, and what the courier never confirmed: both end with a person."""

from dataclasses import replace
from datetime import date, datetime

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
from secondknock.decisions.decide import (
    decide,
    on_rejected,
    on_settled,
    on_unclear,
    open_conversation,
)
from secondknock.decisions.state import HandoverReason, forget, record, returned_to_bot

CTX = DecisionContext(now=datetime(2026, 12, 22, 10, 0, tzinfo=IST), city="Pune")
START = open_conversation(Reason.NOT_REACHABLE, Language.EN, BrandPolicy()).state

UNCLEAR = Understanding(frozenset({Intent.UNKNOWN}), "rule", needs_clarification=True)
OFF_TOPIC = Understanding(frozenset({Intent.OFF_TOPIC}), "rule")
YES = Understanding(frozenset({Intent.CONFIRM}), "rule")
STOP = Understanding(frozenset({Intent.OPT_OUT}), "rule")
HUMAN = Understanding(frozenset({Intent.HUMAN}), "rule")
EVENING = Understanding(
    frozenset({Intent.RESCHEDULE}), "rule", day=DayWord.TOMORROW, slot=Slot.EVENING
)
PREPAID = Understanding(frozenset({Intent.PREPAID}), "rule")


def after(*messages: Understanding) -> Decision:
    decision = Decision(START)
    for u in messages:
        decision = decide(decision.state, u, CTX)
    return decision


def keys(replies: tuple[TemplateRef, ...]) -> list[str]:
    return [ref.key for ref in replies]


# --- three times in a row ----------------------------------------------------------------


def test_the_third_message_in_a_row_that_we_do_not_understand_goes_to_a_person() -> None:
    assert keys(after(UNCLEAR, UNCLEAR).replies) == ["not_understood", "ask_day_slot"]
    third = after(UNCLEAR, UNCLEAR, UNCLEAR)
    assert third.handover_reason == HandoverReason.NOT_UNDERSTOOD
    assert third.state.lifecycle is Lifecycle.HANDED_OVER
    assert keys(third.replies) == ["handover"]


@pytest.mark.parametrize("clear", [EVENING, OFF_TOPIC])
def test_a_message_that_we_understand_starts_the_count_again(clear: Understanding) -> None:
    decision = after(UNCLEAR, UNCLEAR, clear, UNCLEAR, UNCLEAR)
    assert decision.handover_reason is None
    assert decision.state.not_understood == 2


# --- a write that nobody could confirm ---------------------------------------------------


def test_an_unclear_write_goes_to_a_person_and_nothing_is_called_done() -> None:
    unclear = on_unclear(after(EVENING, YES).state, ())
    assert unclear.handover_reason == HandoverReason.COURIER_UNCLEAR
    assert keys(unclear.replies) == ["courier_unclear"]
    assert unclear.writes == ()
    assert unclear.state.lifecycle is Lifecycle.HANDED_OVER
    assert unclear.state.pending is None
    assert unclear.state.facts.on_date is None


def test_after_stop_an_unclear_write_is_only_for_the_desk() -> None:
    closing = (TemplateRef("received_before_stop"), TemplateRef("opted_out"))
    unclear = on_unclear(after(EVENING, YES, STOP).state, closing)
    assert unclear.state.lifecycle is Lifecycle.OPTED_OUT
    assert unclear.handover_reason == HandoverReason.COURIER_UNCLEAR
    # The engine sends it only if the customer has not had the closing message yet.
    assert unclear.replies == closing


# --- a write that the courier confirmed --------------------------------------------------


def test_a_confirmed_write_is_told_with_its_next_question() -> None:
    writing = after(PREPAID, YES)
    done = on_settled(writing.state, writing.on_settled)
    assert keys(done.replies) == ["done_prepaid", "ask_day_slot"]
    assert done.state.lifecycle is Lifecycle.AWAITING_CUSTOMER


def test_the_next_question_is_left_out_when_a_person_has_taken_over() -> None:
    writing = after(PREPAID, YES)
    handed_over = decide(writing.state, HUMAN, CTX).state
    done = on_settled(handed_over, writing.on_settled)
    assert keys(done.replies) == ["done_prepaid"]
    assert done.state.facts.prepaid
    assert done.state.lifecycle is Lifecycle.HANDED_OVER


def test_an_older_write_does_not_settle_a_newer_one() -> None:
    writing = after(PREPAID, YES, EVENING, YES)
    done = on_settled(
        writing.state,
        (TemplateRef("done_prepaid"), TemplateRef("ask_day_slot")),
        newer_in_flight=True,
    )
    assert keys(done.replies) == ["done_prepaid"]
    assert done.state == writing.state


def test_a_fix_whose_slot_the_brand_leaves_to_a_person_says_so() -> None:
    policy = BrandPolicy(allowed_ops=frozenset({WriteOp.PREPAID}))
    ctx = replace(CTX, policy=policy)
    writing = decide(decide(START, PREPAID, ctx).state, YES, ctx)
    done = on_settled(writing.state, writing.on_settled)
    assert keys(done.replies) == ["done_prepaid", "handover"]


# --- the customer moved on while we were writing -----------------------------------------


def test_what_was_noted_too_early_can_be_taken_back() -> None:
    booking = after(EVENING, YES).writes
    noted = record(START, booking)
    assert noted.facts.on_date == date(2026, 12, 23)
    assert forget(noted, [WriteOp.REATTEMPT]).facts == START.facts

    everything = replace(
        noted,
        facts=replace(noted.facts, address=AddressDraft("a", "b", "c"), prepaid=True, cancel=True),
    )
    ops = [WriteOp.ADDRESS, WriteOp.PREPAID, WriteOp.RTO, WriteOp.OPT_OUT]
    assert forget(everything, ops).facts == noted.facts


def test_a_refusal_after_the_customer_moved_on_goes_to_a_person() -> None:
    state = after(EVENING, YES).state
    refused = on_rejected(replace(state, pending=None), WriteOp.REATTEMPT, "BAD_DATE", CTX)
    assert refused.handover_reason == HandoverReason.COURIER_REFUSED


# --- a person gives the conversation back ------------------------------------------------


@pytest.mark.parametrize("with_courier", [False, True])
def test_the_bot_starts_fresh_when_a_person_returns_the_conversation(with_courier: bool) -> None:
    held: ConversationState = replace(after(UNCLEAR, UNCLEAR, EVENING, YES, HUMAN).state)
    held = replace(held, not_understood=2, pincode_failures=2)
    state = returned_to_bot(held, with_courier=with_courier)
    assert (state.not_understood, state.pincode_failures) == (0, 0)
    if with_courier:
        # The old yes is still being written, so its result must find its place.
        assert (state.lifecycle, state.pending) == (Lifecycle.WRITING, held.pending)
    else:
        assert (state.lifecycle, state.pending) == (Lifecycle.AWAITING_CUSTOMER, None)


@pytest.mark.parametrize("lifecycle", [Lifecycle.DONE, Lifecycle.CLOSED, Lifecycle.OPTED_OUT])
def test_an_ended_conversation_stays_ended_when_it_is_returned(lifecycle: Lifecycle) -> None:
    state = replace(START, lifecycle=lifecycle)
    assert returned_to_bot(state, with_courier=False).lifecycle is lifecycle
