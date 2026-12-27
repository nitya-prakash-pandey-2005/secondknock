"""We offered to change the order to online payment, and the customer wants to pay cash after all.

Then no later yes may switch it: they have refused exactly that. Who has no cash still gets the
online payment. The sentences are our own.
"""

from datetime import datetime

import pytest

from secondknock.clock import IST
from secondknock.contracts import (
    BrandPolicy,
    Decision,
    DecisionContext,
    Intent,
    Language,
    Reason,
    WriteOp,
)
from secondknock.decisions.decide import decide, open_conversation
from secondknock.understanding.asides import insists_on_cash
from secondknock.understanding.pipeline import read_with_rules

TUESDAY = datetime(2027, 1, 5, 10, 0, tzinfo=IST)
CONTEXT = DecisionContext(TUESDAY, "Pune")
HOW_TO_PAY = open_conversation(Reason.COD, Language.EN, BrandPolicy())


def _say(before: Decision, words: str) -> Decision:
    read = read_with_rules(words, False, TUESDAY.date(), before.replies)
    return decide(before.state, read, CONTEXT)


def _keys(decision: Decision) -> list[str]:
    return [reply.key for reply in decision.replies]


ONLINE = _say(HOW_TO_PAY, "I want to pay online")
ONLINE_AND_A_DAY = _say(HOW_TO_PAY, "I want to pay online, come tomorrow evening")


def test_the_two_questions_that_these_tests_answer() -> None:
    assert _keys(ONLINE) == ["detail_prepaid", "confirm"]
    assert _keys(ONLINE_AND_A_DAY) == ["detail_prepaid", "detail_reattempt", "confirm"]


@pytest.mark.parametrize(
    "words",
    [
        "no no, cash is fine. come on friday evening",
        "no, come on friday evening",
        "cash is fine, friday evening",
        "nahi nahi, cash hi dunga, friday shaam ko bhejo",
        "nahi nahi cash hi theek hai friday shaam ko bhejo",
        "online nahi, cash hi dunga, friday shaam ko bhejo",
        "नहीं, कैश ही दूँगा, शुक्रवार शाम को भेजो",
        "illa illa, cash dhan ok. friday evening vaanga",
        "illa illa cash dhan ok friday evening vaanga",
        "இல்ல, கேஷ் தரேன், வெள்ளிக்கிழமை சாயங்காலம் வாங்க",
    ],
)
def test_only_the_visit_is_shown_and_booked(words: str) -> None:
    shown = _say(ONLINE, words)
    assert shown.writes == ()
    assert _keys(shown) == ["detail_reattempt", "confirm"]
    assert [write.op for write in _say(shown, "yes").writes] == [WriteOp.REATTEMPT]


@pytest.mark.parametrize("words", ["cash hi dunga", "nahi, cash hi dunga", "cash is fine"])
def test_cash_says_nothing_against_the_day_that_we_showed(words: str) -> None:
    shown = _say(ONLINE_AND_A_DAY, words)
    assert shown.writes == ()
    assert _keys(shown) == ["detail_reattempt", "confirm"]


def test_a_no_to_the_day_does_not_refuse_the_payment() -> None:
    shown = _say(ONLINE_AND_A_DAY, "no, friday morning")
    assert _keys(shown) == ["detail_prepaid", "detail_reattempt", "confirm"]


@pytest.mark.parametrize(
    "words",
    [
        "no cash with me, come on friday evening",
        "cash nahi hai, friday shaam ko bhejo",
        "कैश नहीं है, शुक्रवार शाम को भेजो",
        "cash illa, friday evening vaanga",
        "friday evening",
        "online is ok, friday evening",
    ],
)
def test_who_has_no_cash_keeps_the_online_payment(words: str) -> None:
    shown = _say(ONLINE, words)
    assert shown.writes == ()
    assert _keys(shown) == ["detail_prepaid", "detail_reattempt", "confirm"]


def test_a_yes_still_switches_to_online_payment() -> None:
    assert [write.op for write in _say(ONLINE, "yes").writes] == [WriteOp.PREPAID]


@pytest.mark.parametrize(
    "words", ["cash hi nahi hai", "cash dhan illa", "கேஷே இல்ல", "cash hi dunga?", "no cash"]
)
def test_these_do_not_insist_on_cash(words: str) -> None:
    assert not insists_on_cash(words)


@pytest.mark.parametrize("words", ["saturday dopahar ka kardo", "kal shaam ka kardo"])
def test_do_it_is_not_a_card(words: str) -> None:
    read = read_with_rules(words, False, TUESDAY.date(), HOW_TO_PAY.replies)
    assert Intent.RESCHEDULE in read.intents
    assert Intent.PREPAID not in read.intents


def test_a_card_is_still_a_card() -> None:
    read = read_with_rules("card se payment kardo", False, TUESDAY.date(), HOW_TO_PAY.replies)
    assert Intent.PREPAID in read.intents
