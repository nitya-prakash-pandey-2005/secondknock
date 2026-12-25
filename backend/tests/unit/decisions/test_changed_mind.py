"""A yes counts for the last thing that we showed, and for nothing that was refused before."""

from dataclasses import replace
from datetime import datetime

from secondknock.clock import IST
from secondknock.contracts import (
    BrandPolicy,
    DayWord,
    Decision,
    DecisionContext,
    Intent,
    Language,
    Reason,
    Slot,
    TemplateRef,
    Understanding,
    WriteOp,
)
from secondknock.decisions.decide import decide, open_conversation

CTX = DecisionContext(now=datetime(2026, 12, 22, 10, 0, tzinfo=IST), city="Pune")
START = open_conversation(Reason.NOT_REACHABLE, Language.EN, BrandPolicy()).state

YES = Understanding(frozenset({Intent.CONFIRM}), "rule")
NO = Understanding(frozenset({Intent.DENY}), "rule")
EVENING = Understanding(
    frozenset({Intent.RESCHEDULE}), "rule", day=DayWord.TOMORROW, slot=Slot.EVENING
)
RETURN_OR_NOT = Understanding(
    frozenset({Intent.CANCEL, Intent.RESCHEDULE}), "rule", needs_clarification=True
)


def after(*messages: Understanding) -> Decision:
    decision = Decision(START)
    for u in messages:
        decision = decide(decision.state, u, CTX)
    return decision


def keys(replies: tuple[TemplateRef, ...]) -> list[str]:
    return [ref.key for ref in replies]


def test_a_yes_books_what_was_shown() -> None:
    assert [write.op for write in after(EVENING, YES).writes] == [WriteOp.REATTEMPT]


def test_ok_after_a_refused_day_asks_for_the_day_again() -> None:
    decision = after(EVENING, NO, YES)
    assert decision.writes == ()
    assert keys(decision.replies) == ["ask_day_slot"]


def test_a_yes_to_deliver_or_return_books_neither() -> None:
    asked = after(EVENING, RETURN_OR_NOT)
    assert keys(asked.replies) == ["ask_deliver_or_return"]
    assert after(EVENING, RETURN_OR_NOT, YES).writes == ()


def test_who_names_an_hour_hears_that_we_promise_none() -> None:
    at_seven = replace(EVENING, names_an_hour=True)
    assert keys(after(at_seven).replies)[0] == "no_exact_hour"
    assert "no_exact_hour" not in keys(after(EVENING).replies)


def test_a_yes_with_an_hour_books_and_says_so_after_the_courier_has_confirmed() -> None:
    done = after(EVENING, replace(YES, names_an_hour=True))
    assert [write.op for write in done.writes] == [WriteOp.REATTEMPT]
    assert keys(done.on_settled) == ["done_reattempt", "no_exact_hour"]
    assert "no_exact_hour" not in keys(after(EVENING, YES).on_settled)
