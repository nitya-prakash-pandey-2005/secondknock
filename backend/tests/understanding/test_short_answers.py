"""A short answer to our own question: "3-5", "after office", "same address", "I never refused".

The question says the rest. Whatever we make of it is only shown, and never booked at once. The
sentences are our own.
"""

from dataclasses import replace
from datetime import datetime
from decimal import Decimal

import pytest

from secondknock.clock import IST
from secondknock.contracts import (
    BrandPolicy,
    Decision,
    DecisionContext,
    Intent,
    Language,
    PincodeStatus,
    Reason,
    Slot,
)
from secondknock.decisions.decide import decide, open_conversation
from secondknock.understanding.pipeline import read_with_rules
from secondknock.understanding.short_answers import in_full

TUESDAY = datetime(2027, 1, 5, 10, 0, tzinfo=IST)
CONTEXT = DecisionContext(TUESDAY, "Pune", pincode=PincodeStatus.OK)
CASH_AT_THE_DOOR = replace(CONTEXT, cod_amount=Decimal("749"), payment_mode="COD")


def _reply(asked: Decision, words: str, context: DecisionContext = CONTEXT) -> Decision:
    expects = "address" in " ".join(ref.key for ref in asked.replies)
    read = read_with_rules(words, expects, TUESDAY.date(), asked.replies)
    return decide(asked.state, read, context)


def _keys(decision: Decision) -> list[str]:
    return [ref.key for ref in decision.replies]


def _each(table: str) -> list[str]:
    return [one.strip() for one in table.replace("\n", "|").split("|") if one.strip()]


NOT_REACHED = open_conversation(Reason.NOT_REACHABLE, Language.EN, BrandPolicy())
WHICH_PART = _reply(NOT_REACHED, "kal")
WHICH_DAY = _reply(NOT_REACHED, "evening")
REFUSED = open_conversation(Reason.REFUSED, Language.EN, BrandPolicy())
WRONG_ADDRESS = open_conversation(Reason.ADDRESS, Language.EN, BrandPolicy())


def _shown(decision: Decision) -> tuple[str, str]:
    assert decision.writes == ()
    shown = next(ref for ref in decision.replies if ref.key == "detail_reattempt")
    assert "not_understood" not in _keys(decision)
    return shown.params["date"], shown.params["slot"]


PARTS = {
    Slot.MORNING: "1st half|first half|early|10 to 12|between 9 and 11|10-12|subah wala",
    Slot.AFTERNOON: "2nd half|second half|lunch time|post lunch|2-4|between 1 and 3|lunch ke baad",
    Slot.EVENING: "after office|office ke baad|late|5-7|between 5 and 7|4 to 6|ऑफिस के बाद",
}


@pytest.mark.parametrize(
    ("words", "slot"), [(words, slot) for slot, table in PARTS.items() for words in _each(table)]
)
def test_a_part_of_the_day(words: str, slot: Slot) -> None:
    assert _shown(_reply(WHICH_PART, words)) == ("2027-01-06", slot.value)


@pytest.mark.parametrize(
    "words",
    _each(
        """
        any|jo bhi ho|koi bhi chalega|whole day|whole day available|din bhar ghar pe hu
        poora din ghar pe hu|jab aap chaho|all day|eppo venumna vaanga|पूरा दिन|कोई भी चलेगा
        """
    ),
)
def test_any_time_gets_a_proposal(words: str) -> None:
    assert _shown(_reply(WHICH_PART, words))[0] == "2027-01-06"


@pytest.mark.parametrize("words", _each("3-5|3 to 5|11-1|10 baje ke baad|after 10"))
def test_hours_in_two_parts_of_the_day_are_asked_without_a_sorry(words: str) -> None:
    """We do not choose for them, and we say why their hours do not fit."""
    assert _keys(_reply(WHICH_PART, words)) == ["no_exact_hour", "ask_slot"]


@pytest.mark.parametrize(
    ("words", "day"),
    [
        ("7", "2027-01-07"),
        ("7 ko", "2027-01-07"),
        ("tomo", "2027-01-06"),
        ("next friday", "2027-01-08"),
        ("is friday", "2027-01-08"),
    ],
)
def test_a_day(words: str, day: str) -> None:
    assert _shown(_reply(WHICH_DAY, words)) == (day, "evening")


@pytest.mark.parametrize(
    "words", ["3-5", "7", "any", "same", "early", "late", "ordered by mistake"]
)
def test_elsewhere_it_stays_as_it_is(words: str) -> None:
    assert in_full(words, ()) == words
    assert in_full(words, _reply(WHICH_PART, "evening").replies) == words


@pytest.mark.parametrize(
    "words",
    _each(
        """
        ordered by mistake|galti se order ho gaya|duplicate order|already bought|no longer needed
        ab zaroorat nahi hai|गलती से ऑर्डर हो गया
        """
    ),
)
def test_not_wanted_after_a_refusal_shows_the_return(words: str) -> None:
    decision = _reply(REFUSED, words)
    assert decision.writes == ()
    assert _keys(decision) == ["detail_return", "confirm"]


@pytest.mark.parametrize(
    "words",
    _each(
        """
        I never refused|I didn't refuse|i did not refuse it|we never refused|nobody refused
        no one refused it|maine mana nahi kiya|mana nahi kiya tha|humne refuse nahi kiya
        मैंने मना नहीं किया|naan refuse pannala|நான் ரெஃப்யூஸ் பண்ணல
        """
    ),
)
def test_i_never_refused_is_noted(words: str) -> None:
    """The brief's most awkward case: the courier wrote "refused", and nobody had asked them."""
    decision = _reply(REFUSED, words)
    assert _keys(decision) == ["noted_dispute", "ask_deliver_or_return"]
    assert decision.state.facts.attempt_disputed


@pytest.mark.parametrize(
    "words",
    _each(
        """
        galti se mana kar diya|mummy ne mana kar diya|someone else refused|my mother refused it
        gharwalo ne mana kar diya|the guard refused|watchman ne mana kar diya
        """
    ),
)
def test_why_it_was_refused_needs_no_sorry(words: str) -> None:
    decision = _reply(REFUSED, words)
    assert decision.writes == ()
    assert _keys(decision) == ["ask_deliver_or_return"]


@pytest.mark.parametrize(
    "words", _each("cash nahi tha isliye|paise nahi the us time|no cash that time")
)
def test_refused_for_want_of_cash_gets_the_two_ways_out(words: str) -> None:
    assert _keys(_reply(REFUSED, words, CASH_AT_THE_DOOR)) == ["ask_payment_or_day"]


@pytest.mark.parametrize(
    "words", _each("same address|address same hai|wahi address|same|pata wahi hai|वही पता|அதே அட்ரஸ்")
)
def test_the_same_address_is_no_riddle(words: str) -> None:
    decision = _reply(WRONG_ADDRESS, words)
    assert "not_understood" not in _keys(decision)
    assert decision.writes == ()
    assert _keys(decision) == _keys(_reply(WRONG_ADDRESS, "address is correct"))


def test_a_stop_is_never_rewritten() -> None:
    for asked in (WHICH_PART, WHICH_DAY, REFUSED, WRONG_ADDRESS):
        read = read_with_rules("stop", False, TUESDAY.date(), asked.replies)
        assert Intent.OPT_OUT in read.intents
