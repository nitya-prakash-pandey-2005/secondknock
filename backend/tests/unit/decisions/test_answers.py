"""Short true answers, corrections, and messages without a request."""

from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal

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
    Question,
    Reason,
    Slot,
    TemplateRef,
    Understanding,
)
from secondknock.decisions.decide import decide, open_conversation
from secondknock.decisions.state import settled

CTX = DecisionContext(now=datetime(2026, 12, 22, 10, 0, tzinfo=IST), city="Pune")
YES = Understanding(frozenset({Intent.CONFIRM}), "rule")
CANCEL = Understanding(frozenset({Intent.CANCEL}), "rule")
TOMORROW_EVENING = Understanding(
    frozenset({Intent.RESCHEDULE}), "rule", day=DayWord.TOMORROW, slot=Slot.EVENING
)
BOOKED = {"date": "2026-12-23", "slot": "evening"}


def asks(question: Question) -> Understanding:
    return Understanding(frozenset({Intent.UNKNOWN}), "rule", question=question)


def start(reason: Reason = Reason.NOT_REACHABLE) -> ConversationState:
    return open_conversation(reason, Language.EN, BrandPolicy()).state


def after(
    *messages: Understanding, reason: Reason = Reason.NOT_REACHABLE, ctx: DecisionContext = CTX
) -> Decision:
    """The courier confirms every write."""
    state, decision = start(reason), Decision(start(reason))
    for u in messages:
        decision = decide(state, u, ctx)
        state = settled(decision.state) if decision.writes else decision.state
    return replace(decision, state=state)


def keys(decision: Decision) -> list[str]:
    return [ref.key for ref in decision.replies]


ANSWERS = {
    Question.WHO: "answer_who",
    Question.CONTENTS: "answer_contents",
    Question.AMOUNT: "answer_amount_unknown",
    Question.STATUS: "answer_not_booked",
    Question.EXACT_TIME: "answer_exact_time",
    Question.CALL: "answer_call",
    Question.THANKS: "answer_thanks",
}


@pytest.mark.parametrize(("question", "answer"), ANSWERS.items())
def test_an_answer_and_then_the_open_question(question: Question, answer: str) -> None:
    decision = after(asks(question))
    assert keys(decision) == [answer, "ask_day_slot"]
    assert decision.writes == ()


@pytest.mark.parametrize("question", list(Question))
def test_a_question_never_starts_a_write_and_keeps_the_proposal(question: Question) -> None:
    asked = after(TOMORROW_EVENING, asks(question))
    answer = "answer_needs_yes" if question is Question.STATUS else ANSWERS[question]
    assert keys(asked) == [answer, "detail_reattempt", "confirm"]
    assert asked.writes == ()
    assert [w.op.value for w in after(TOMORROW_EVENING, asks(question), YES).writes] == [
        "reattempt"
    ]


def test_many_questions_do_not_end_the_conversation() -> None:
    decision = after(*map(asks, Question), *map(asks, Question))
    assert decision.handover_reason is None
    assert decision.state.not_understood == 0


def test_status_says_booked_only_after_the_courier_confirmed() -> None:
    for messages in ((), (TOMORROW_EVENING,)):
        assert "already_booked" not in keys(after(*messages, asks(Question.STATUS)))
    booked = after(TOMORROW_EVENING, YES, asks(Question.STATUS))
    assert booked.replies == (TemplateRef("already_booked", BOOKED),)
    assert booked.state.lifecycle is Lifecycle.DONE


def test_a_booking_that_is_over_is_not_called_booked() -> None:
    state = after(TOMORROW_EVENING, YES).state
    later = replace(CTX, now=datetime(2026, 12, 24, 10, 0, tzinfo=IST))
    assert keys(decide(state, asks(Question.STATUS), later))[0] == "answer_not_booked"


@pytest.mark.parametrize(
    ("amount", "mode", "expected"),
    [
        (Decimal("1499.00"), "COD", TemplateRef("answer_amount", {"amount": "1499"})),
        (Decimal("1499.50"), None, TemplateRef("answer_amount", {"amount": "1499.50"})),
        (Decimal("1499"), "PREPAID", TemplateRef("answer_amount_online")),
        (Decimal("1499"), "prepaid_link", TemplateRef("answer_amount_online")),
        (None, None, TemplateRef("answer_amount_unknown")),
        (None, "COD", TemplateRef("answer_amount_unknown")),
        (Decimal("0"), "COD", TemplateRef("answer_amount_unknown")),
    ],
)
def test_the_amount_comes_from_the_shipment(
    amount: Decimal | None, mode: str | None, expected: TemplateRef
) -> None:
    ctx = replace(CTX, cod_amount=amount, payment_mode=mode)
    assert after(asks(Question.AMOUNT), ctx=ctx).replies[0] == expected


def test_after_the_change_to_online_payment_no_cash_is_asked_for() -> None:
    online = Understanding(frozenset({Intent.PREPAID}), "rule")
    ctx = replace(CTX, cod_amount=Decimal("1499"), payment_mode="COD")
    decision = after(online, YES, asks(Question.AMOUNT), reason=Reason.COD, ctx=ctx)
    assert keys(decision)[0] == "answer_amount_online"


def test_thanks_after_the_end_gets_one_short_line() -> None:
    thanked = after(TOMORROW_EVENING, YES, asks(Question.THANKS))
    assert keys(thanked) == ["answer_thanks"]
    assert thanked.state.lifecycle is Lifecycle.DONE
    returned = after(CANCEL, YES, asks(Question.THANKS))
    assert keys(returned) == ["answer_thanks"]


def test_a_question_after_a_return_does_not_offer_a_delivery() -> None:
    assert keys(after(CANCEL, YES, asks(Question.WHO))) == ["answer_who", "return_already_sent"]
    assert keys(after(CANCEL, YES, asks(Question.STATUS))) == ["return_already_sent"]
    assert keys(after(CANCEL, YES, asks(Question.CALL))) == ["return_already_sent"]


# --- days, slots and addresses --------------------------------------------------------


def test_a_correction_replaces_one_detail_and_needs_a_new_yes() -> None:
    morning = replace(TOMORROW_EVENING, slot=Slot.MORNING)
    correction = Understanding(
        frozenset({Intent.DENY, Intent.RESCHEDULE}), "rule", slot=Slot.EVENING
    )
    decision = after(morning, correction)
    assert decision.writes == ()
    assert decision.replies == (TemplateRef("detail_reattempt", BOOKED), TemplateRef("confirm"))
    assert dict(after(morning, correction, YES).writes[0].payload) == BOOKED


@pytest.mark.parametrize(
    ("day", "note", "offered"),
    [
        (date(2026, 12, 23), [], "2026-12-23"),
        (date(2026, 12, 21), ["day_past"], "2026-12-22"),
        (date(2026, 12, 30), ["day_too_far"], "2026-12-25"),
    ],
)
def test_a_calendar_date_gets_the_same_replies_as_a_day_word(
    day: date, note: list[str], offered: str
) -> None:
    said = Understanding(frozenset({Intent.RESCHEDULE}), "rule", on_date=day, slot=Slot.EVENING)
    decision = after(said)
    assert keys(decision) == [*note, "detail_reattempt", "confirm"]
    assert dict(decision.replies[-2].params)["date"] == offered


def test_a_clear_day_with_an_unclear_slot_asks_only_for_the_slot() -> None:
    unclear = Understanding(
        frozenset({Intent.RESCHEDULE}), "rule", day=DayWord.TOMORROW, needs_clarification=True
    )
    ask_slot = [TemplateRef("ask_slot", {"date": "2026-12-23"})]
    assert list(after(unclear).replies) == ask_slot
    # The morning from before is not what they mean now.
    morning = Understanding(frozenset({Intent.RESCHEDULE}), "rule", slot=Slot.MORNING)
    decision = after(morning, unclear)
    assert list(decision.replies) == ask_slot
    assert decision.state.facts.slot is None


def test_a_right_address_leads_to_the_day() -> None:
    right = Understanding(frozenset({Intent.RESCHEDULE}), "rule", address=AddressDraft())
    decision = after(right, reason=Reason.ADDRESS)
    assert keys(decision) == ["ask_day_slot"]
    assert keys(after(right, TOMORROW_EVENING, reason=Reason.ADDRESS)) == [
        "detail_reattempt",
        "confirm",
    ]
