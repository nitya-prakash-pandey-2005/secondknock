""" "No this is wrong" is a no, although "no problem" is a yes.

People type no comma. The rule for "no problem" let small words stand between the two, so "no the
address is wrong" booked a delivery, and "no i want it" sent the parcel back.
"""

from collections.abc import Mapping
from dataclasses import replace
from datetime import datetime
from decimal import Decimal
from itertools import product

import pytest

from secondknock.clock import IST
from secondknock.contracts import (
    BrandPolicy,
    Decision,
    DecisionContext,
    Language,
    PincodeStatus,
    Reason,
)
from secondknock.decisions.decide import decide, open_conversation
from secondknock.understanding.pipeline import read_with_rules

TUESDAY = datetime(2027, 1, 5, 10, 0, tzinfo=IST)
CONTEXT = DecisionContext(TUESDAY, "Pune", pincode=PincodeStatus.OK)
CASH = replace(CONTEXT, cod_amount=Decimal("749"), payment_mode="COD")


def _reply(asked: Decision, words: str) -> Decision:
    expects = "address" in " ".join(ref.key for ref in asked.replies)
    read = read_with_rules(words, expects, TUESDAY.date(), asked.replies)
    return decide(asked.state, read, CASH)


def _after(reason: Reason, *answers: str) -> Decision:
    decision = open_conversation(reason, Language.EN, BrandPolicy())
    for words in answers:
        decision = _reply(decision, words)
    return decision


def _keys(decision: Decision) -> list[str]:
    return [ref.key for ref in decision.replies]


def _writes(decision: Decision) -> list[str]:
    return [write.op.value for write in decision.writes]


def _each(table: str) -> list[str]:
    return [one.strip() for one in table.replace("\n", "|").split("|") if one.strip()]


# Every question that waits for a yes, and what a yes does.
QUESTIONS: Mapping[str, Decision] = {
    "reattempt": _after(Reason.NOT_REACHABLE, "kal", "evening"),
    "rto": _after(Reason.REFUSED, "return it"),
    "payment-mode": _after(Reason.COD, "pay online"),
    "address": _after(Reason.ADDRESS, "flat 302, sunrise apartments, baner road", "411045"),
}

CLAUSES = _each(
    """
    this is wrong|its wrong|it's wrong|that is wrong|you are wrong|wrong|there is a problem
    there is an issue|i have a problem|i have a doubt|it is a problem|this is a mistake
    you are late|it is late|its too late|it is cancelled|i did not cancel|the address is old
    the address is wrong|address is wrong|i am out|i am busy|i am not home|its not ok
    it is not fine|this is not correct|my number is wrong|the number is wrong|the time is wrong
    the date is wrong|the day is wrong|it is the wrong day|its the wrong address|i am worried
    you got it wrong|we are not here|there is some mistake|this is wrong number|wrong number
    again wrong|again wrong address|everything is wrong|all wrong|very wrong|too many problems
    lot of problems|same problem|same issue again|only problem
    """
)
BEFORE = ("no", "arre no", "sorry no", "yes no", "i said no", "actually no")


@pytest.mark.parametrize("op", QUESTIONS)
@pytest.mark.parametrize(("before", "clause"), product(BEFORE, CLAUSES))
def test_no_and_a_sentence_is_never_a_yes(op: str, before: str, clause: str) -> None:
    assert _writes(_reply(QUESTIONS[op], f"{before} {clause}")) == []


@pytest.mark.parametrize("op", QUESTIONS)
@pytest.mark.parametrize(
    "words",
    _each(
        """
        not my problem|dont be wrong|never this is wrong|not this it is wrong|galat hai nahi chahta
        galat address hai nahi|time galat hai nahi chalega|गलत है नहीं|nahi bhai galat hai
        nahi address galat|illa thappu|illa problem irukku|नहीं ये गलत है|இல்ல தப்பு
        """
    ),
)
def test_a_wrong_with_a_no_somewhere_is_never_a_yes(op: str, words: str) -> None:
    assert _writes(_reply(QUESTIONS[op], words)) == []


@pytest.mark.parametrize(
    "words",
    _each(
        """
        no i want it|no i need it|no we want it|no i want the parcel|no i want my order
        no i need this order|actually no i want it|i told you no i want it|no please i want it
        no i want to pay cash
        """
    ),
)
def test_no_i_want_it_sends_nothing_back(words: str) -> None:
    decision = _reply(QUESTIONS["rto"], words)
    assert decision.writes == ()
    assert "detail_return" not in _keys(decision) or "confirm" in _keys(decision)


@pytest.mark.parametrize("op", QUESTIONS)
@pytest.mark.parametrize(
    "words",
    _each(
        """
        no problem|no issue|no issues|no worries|no objection|not a problem|not an issue
        nothing wrong|not wrong|koi dikkat nahi|problem nahi hai|galat nahi hai|kuch galat nahi
        koi problem nahi|problem illa|thappu illa|गलत नहीं है|कोई दिक्कत नहीं
        """
    ),
)
def test_nothing_is_wrong_is_still_a_yes(op: str, words: str) -> None:
    assert _writes(_reply(QUESTIONS[op], words)) == [op]


@pytest.mark.parametrize("words", _each("nahi chahiye|no need for it, return it|i dont want it"))
def test_who_does_not_want_it_still_agrees_to_the_return(words: str) -> None:
    assert _writes(_reply(QUESTIONS["rto"], words)) == ["rto"]


@pytest.mark.parametrize(
    ("words", "same"),
    [
        ("no you never came", "you never came"),
        ("no i have shifted", "i have shifted"),
        ("no i already received it", "i already received it"),
        ("no i will be there tomorrow evening", "i will be there tomorrow evening"),
        ("no the address is correct", "the address is correct"),
        ("sorry no it was delivered", "it was delivered"),
    ],
)
@pytest.mark.parametrize("reason", [Reason.NOT_REACHABLE, Reason.ADDRESS, Reason.REFUSED])
def test_where_nothing_waits_for_a_yes_the_sentence_counts(
    reason: Reason, words: str, same: str
) -> None:
    """ "No, you never came" is no refusal of the parcel."""
    asked = _after(reason)
    assert _keys(_reply(asked, words)) == _keys(_reply(asked, same))


@pytest.mark.parametrize("words", _each("i already got it|already got it|i have got the parcel"))
def test_who_has_the_parcel_gets_a_person(words: str) -> None:
    assert _keys(_reply(QUESTIONS["reattempt"], words)) == ["handover"]
