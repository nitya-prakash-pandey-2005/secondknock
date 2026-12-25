"""Which message may bring the bot back after it has promised a person."""

from datetime import UTC, date, datetime

import pytest

from secondknock.contracts import (
    BrandPolicy,
    ConversationState,
    DecisionContext,
    Facts,
    Intent,
    Language,
    Lifecycle,
    Pending,
    Reason,
    Slot,
    Understanding,
    WriteIntent,
    WriteOp,
)
from secondknock.decisions.handover import (
    ask_again,
    is_solved_by_success,
    matters_after_stop,
    reopened,
    stronger,
)
from secondknock.decisions.state import HandoverReason as Why

WAITING = ConversationState(
    Lifecycle.HANDED_OVER, Reason.NOT_REACHABLE, Language.EN, not_understood=2
)
ASKS = {
    WriteOp.REATTEMPT: Intent.RESCHEDULE,
    WriteOp.ADDRESS: Intent.ADDRESS,
    WriteOp.PREPAID: Intent.PREPAID,
    WriteOp.RTO: Intent.CANCEL,
}
EVERYTHING = frozenset(ASKS)
ALLOWED: dict[Why, frozenset[WriteOp]] = {
    Why.NOT_UNDERSTOOD: EVERYTHING,
    Why.ASKED_FOR_HUMAN: EVERYTHING,
    Why.SAYS_THEY_HAVE_IT: EVERYTHING,
    Why.SAYS_THEY_PAID: EVERYTHING,
    Why.NEEDS_HELP: EVERYTHING,
    Why.WRONG_NUMBER: frozenset(),
    Why.NO_REPLY: EVERYTHING,
    Why.FIX_SAVED_NO_SLOT: EVERYTHING,
    Why.ACTION_NOT_ALLOWED: EVERYTHING,
    Why.WITHDRAWN_TOO_LATE: EVERYTHING,
    Why.PINCODE_FAILURES: EVERYTHING,
    Why.TOO_MANY_CHANGES: EVERYTHING - {WriteOp.REATTEMPT},
    Why.CHANGED_MIND_AFTER_RETURN: frozenset(),
    Why.COURIER_REFUSED: frozenset(),
    Why.COURIER_UNCLEAR: frozenset(),
    Why.COURIER_SAYS_OPTED_OUT: frozenset(),
}


def meaning(*intents: Intent, unclear: bool = False) -> Understanding:
    return Understanding(frozenset(intents), "rule", needs_clarification=unclear)


@pytest.mark.parametrize("reason", Why)
def test_each_reason_allows_what_the_design_says(reason: Why) -> None:
    back = {op for op, intent in ASKS.items() if reopened(WAITING, meaning(intent), reason, _ANY)}
    assert back == ALLOWED[reason]


_ANY = BrandPolicy()


def test_only_clear_requests_that_the_brand_allows() -> None:
    def back(u: Understanding, policy: BrandPolicy = _ANY) -> bool:
        return reopened(WAITING, u, Why.NOT_UNDERSTOOD, policy) is not None

    assert back(meaning(Intent.RESCHEDULE))
    assert not back(meaning(Intent.RESCHEDULE, unclear=True))
    assert not back(meaning(Intent.RESCHEDULE, Intent.HUMAN))
    assert not back(meaning(Intent.CONFIRM))
    assert not back(meaning(Intent.DENY))
    assert not back(meaning(Intent.UNKNOWN, unclear=True))
    no_returns = BrandPolicy(allowed_ops=frozenset({WriteOp.REATTEMPT}))
    assert back(meaning(Intent.RESCHEDULE), no_returns)
    assert not back(meaning(Intent.CANCEL), no_returns)


def test_a_returned_parcel_cannot_be_booked() -> None:
    returned = ConversationState(
        Lifecycle.HANDED_OVER, Reason.OTHER, Language.EN, facts=Facts(cancel=True)
    )
    assert reopened(returned, meaning(Intent.RESCHEDULE), Why.ASKED_FOR_HUMAN, _ANY) is None


def test_it_goes_on_where_it_was() -> None:
    wish = meaning(Intent.PREPAID)
    fresh = reopened(WAITING, wish, Why.NOT_UNDERSTOOD, _ANY)
    assert fresh
    assert (fresh.lifecycle, fresh.not_understood) == (Lifecycle.AWAITING_CUSTOMER, 0)
    pending = Pending((WriteIntent(WriteOp.REATTEMPT, {"date": "2026-12-23", "slot": "evening"}),))
    writing = ConversationState(Lifecycle.HANDED_OVER, Reason.OTHER, Language.EN, pending=pending)
    still = reopened(writing, wish, Why.ASKED_FOR_HUMAN, _ANY)
    assert still
    assert (still.lifecycle, still.pending) == (Lifecycle.WRITING, pending)


def test_a_stop_ends_everything_but_a_problem_at_the_courier() -> None:
    kept = {reason for reason in Why if matters_after_stop(reason)}
    assert kept == {
        Why.CHANGED_MIND_AFTER_RETURN,
        Why.COURIER_REFUSED,
        Why.COURIER_UNCLEAR,
        Why.COURIER_SAYS_OPTED_OUT,
        Why.WITHDRAWN_TOO_LATE,
        Why.SAYS_THEY_HAVE_IT,
        Why.SAYS_THEY_PAID,
        Why.WRONG_NUMBER,
    }
    assert not matters_after_stop(None)


@pytest.mark.parametrize(
    ("old", "new", "kept"),
    [
        (None, Why.NO_REPLY, Why.NO_REPLY),
        (Why.NO_REPLY, Why.NOT_UNDERSTOOD, Why.NOT_UNDERSTOOD),
        (Why.ASKED_FOR_HUMAN, Why.NO_REPLY, Why.ASKED_FOR_HUMAN),
        (Why.SAYS_THEY_HAVE_IT, Why.NOT_UNDERSTOOD, Why.SAYS_THEY_HAVE_IT),
        (Why.WRONG_NUMBER, Why.ASKED_FOR_HUMAN, Why.WRONG_NUMBER),
        (Why.ASKED_FOR_HUMAN, Why.COURIER_UNCLEAR, Why.COURIER_UNCLEAR),
        (Why.COURIER_UNCLEAR, Why.ASKED_FOR_HUMAN, Why.COURIER_UNCLEAR),
        (Why.COURIER_UNCLEAR, Why.WITHDRAWN_TOO_LATE, Why.COURIER_UNCLEAR),
        (Why.COURIER_REFUSED, Why.COURIER_SAYS_OPTED_OUT, Why.COURIER_SAYS_OPTED_OUT),
    ],
)
def test_a_smaller_reason_never_hides_a_bigger_one(old: Why | None, new: Why, kept: Why) -> None:
    assert stronger(old, new) == kept


def test_a_booking_ends_only_what_it_solves() -> None:
    kept = {reason for reason in Why if not is_solved_by_success(reason)}
    assert kept == {
        Why.ASKED_FOR_HUMAN,
        Why.SAYS_THEY_HAVE_IT,
        Why.SAYS_THEY_PAID,
        Why.NEEDS_HELP,
        Why.WRONG_NUMBER,
        Why.CHANGED_MIND_AFTER_RETURN,
        Why.COURIER_REFUSED,
        Why.COURIER_UNCLEAR,
        Why.COURIER_SAYS_OPTED_OUT,
    }
    assert not is_solved_by_success(None)


@pytest.mark.parametrize(
    ("reason", "facts", "expected", "lifecycle"),
    [
        (Reason.NOT_REACHABLE, Facts(), "ask_day_slot", Lifecycle.AWAITING_CUSTOMER),
        (Reason.ADDRESS, Facts(), "ask_address", Lifecycle.AWAITING_CUSTOMER),
        (Reason.REFUSED, Facts(), "ask_deliver_or_return", Lifecycle.AWAITING_CUSTOMER),
        (Reason.REFUSED, Facts(cancel=True), "return_already_sent", Lifecycle.DONE),
        (
            Reason.NOT_REACHABLE,
            Facts(on_date=date(2026, 12, 23), slot=Slot.EVENING),
            "already_booked",
            Lifecycle.DONE,
        ),
    ],
)
def test_after_a_person_the_bot_asks_what_is_still_open(
    reason: Reason, facts: Facts, expected: str, lifecycle: Lifecycle
) -> None:
    ctx = DecisionContext(now=datetime(2026, 12, 21, 6, tzinfo=UTC), city="Mumbai")
    state = ConversationState(Lifecycle.AWAITING_CUSTOMER, reason, Language.EN, facts=facts)
    decision = ask_again(state, ctx)
    assert [ref.key for ref in decision.replies] == [expected]
    assert decision.state.lifecycle is lifecycle
