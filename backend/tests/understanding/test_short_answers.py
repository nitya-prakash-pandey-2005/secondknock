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
from secondknock.decisions.decide import decide, on_settled, open_conversation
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
    Slot.MORNING: "10|11|1st half|first half|early|10 to 12|between 9 and 11|10-12|subah wala",
    Slot.AFTERNOON: "lunch|2nd half|second half|lunch time|post lunch|2-4|1 to 3|lunch ke baad",
    Slot.EVENING: "6|after office|office ke baad|late|5-7|between 5 and 7|4 to 6|ऑफिस के बाद",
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


SHALL_WE = _reply(WHICH_PART, "evening")
RETURN = _reply(REFUSED, "return it")
NO_MONEY = open_conversation(Reason.COD, Language.EN, BrandPolicy())
ONLINE = _reply(NO_MONEY, "pay online", CASH_AT_THE_DOOR)


@pytest.mark.parametrize(
    "words",
    _each(
        """
        cancel return|cancel the return|return cancel karo|return cancel kar do|stop the return
        please cancel the return|i want to cancel the return|return request cancel kar do
        i don't want to return it|I do not want to return this|I don’t want it returned
        never asked to return|dont want it sent back|return venam|ரிட்டர்ன் வேண்டாம்
        return ki zaroorat nahi|no need to return|return not needed|mujhe return nahi chahiye
        wapas nahi chahiye|वापस नहीं चाहिए|रिटर्न की ज़रूरत नहीं|return rok do|hold the return
        keep it|mujhe rakhna hai|arre return cancel kar do yaar, mujhe chahiye
        by mistake|galti se bola|रिटर्न कैंसिल करो|ரிட்டர்ன் கேன்சல் பண்ணுங்க
        """
    ),
)
def test_cancel_the_return_sends_nothing_back(words: str) -> None:
    """It was read as "cancel", and that is a yes to a return."""
    decision = _reply(RETURN, words)
    assert decision.writes == ()
    assert _keys(decision) == ["ask_day_slot"]


@pytest.mark.parametrize(
    "words",
    _each(
        """
        cancel|cancel it|yes return|haan wapas|return kar do|cancel, return it|cancel and return
        cancel the order and return it|i dont want it return it|dont want it, please return
        nahi chahiye, return kar do
        """
    ),
)
def test_who_repeats_the_return_agrees_to_it(words: str) -> None:
    assert [write.op.value for write in _reply(RETURN, words).writes] == ["rto"]


@pytest.mark.parametrize("words", _each("no need|mat bhejo|मत भेजो|don't send it|venam|வேண்டாம்"))
def test_what_may_mean_both_shows_the_return_again(words: str) -> None:
    """Do not send the parcel, or do not send it back?"""
    decision = _reply(RETURN, words)
    assert decision.writes == ()
    assert _keys(decision) == ["detail_return", "confirm"]


@pytest.mark.parametrize(
    "words",
    _each(
        """
        change time|change the day|time change karo|time badal do|koi aur din|kisi aur din
        some other day|another time|कोई और दिन|வேற நாள்
        """
    ),
)
def test_another_time_asks_which(words: str) -> None:
    for asked in (SHALL_WE, WHICH_PART):
        decision = _reply(asked, words)
        assert decision.writes == ()
        assert _keys(decision) == ["ask_day_slot"]


@pytest.mark.parametrize(
    ("asked", "words", "keys"),
    [
        (REFUSED, "1", ["ask_day_slot"]),
        (REFUSED, "first one", ["ask_day_slot"]),
        (REFUSED, "2", ["detail_return", "confirm"]),
        (REFUSED, "second one", ["detail_return", "confirm"]),
        (REFUSED, "wapas", ["detail_return", "confirm"]),
        (NO_MONEY, "1", ["detail_prepaid", "confirm"]),
        (NO_MONEY, "dusra", ["ask_day_slot"]),
        (ONLINE, "kaise karu", ["detail_prepaid", "confirm"]),
        (ONLINE, "how", ["detail_prepaid", "confirm"]),
        (WRONG_ADDRESS, "maps link", ["ask_address"]),
        (WRONG_ADDRESS, "which address do you have", ["ask_address"]),
        (WRONG_ADDRESS, "abhi bhejta hu", ["ask_address"]),
    ],
)
def test_an_answer_that_only_fits_our_question(
    asked: Decision, words: str, keys: list[str]
) -> None:
    decision = _reply(asked, words, CASH_AT_THE_DOOR)
    assert decision.writes == ()
    assert _keys(decision) == keys


@pytest.mark.parametrize(
    "words",
    _each(
        """
        dont want to pay online|online nahi|no online|online payment nahi karunga|link mat bhejo
        i will not pay online|cancel online payment|ऑनलाइन नहीं|ஆன்லைன் வேண்டாம்
        """
    ),
)
def test_who_will_not_pay_online_pays_at_the_door(words: str) -> None:
    for asked in (NO_MONEY, ONLINE):
        decision = _reply(asked, words, CASH_AT_THE_DOOR)
        assert decision.writes == ()
        assert _keys(decision) == ["ask_day_slot"]


@pytest.mark.parametrize(
    "words", _each("self pickup|I will collect it from your hub|hub se le lunga")
)
def test_who_fetches_it_themselves_needs_a_person(words: str) -> None:
    assert _keys(_reply(SHALL_WE, words)) == ["handover"]


@pytest.mark.parametrize(
    "words", _each("gate pe rakh dena|leave it at the door|drop it at my gate")
)
def test_a_parcel_without_a_hand_needs_a_person(words: str) -> None:
    assert _keys(_reply(SHALL_WE, words)) == ["handover"]


def test_who_comes_to_the_gate_needs_no_person() -> None:
    assert "handover" not in _keys(_reply(NOT_REACHED, "kal shaam ko gate pe de dena"))


@pytest.mark.parametrize(
    ("asked", "words", "language"),
    [
        (WHICH_PART, "2-4", None),
        (WHICH_PART, "5 to 7", None),
        (WHICH_PART, "whole day", Language.EN),
        (WHICH_PART, "jo bhi ho", Language.HINGLISH),
        (WHICH_PART, "office ke baad", Language.HINGLISH),
        (WHICH_PART, "पूरा दिन", Language.HI),
        (WHICH_PART, "எப்போ வேணும்னாலும்", Language.TA),
        (WHICH_DAY, "7", None),
        (WHICH_DAY, "agle monday", Language.HINGLISH),
        (REFUSED, "ab zaroorat nahi", Language.HINGLISH),
        (WRONG_ADDRESS, "wahi address", Language.HINGLISH),
    ],
)
def test_the_reply_stays_in_their_language(
    asked: Decision, words: str, language: Language | None
) -> None:
    """We read "2-4" as "2 se 4 baje", and an English talk stays English."""
    assert read_with_rules(words, False, TUESDAY.date(), asked.replies).language is language


# --- after the courier has done it -----------------------------------------------------


def _agreed(asked: Decision, context: DecisionContext = CONTEXT) -> Decision:
    decision = _reply(asked, "yes", context)
    assert decision.writes
    return on_settled(decision.state, decision.on_settled)


BOOKED = _agreed(SHALL_WE)
SENT_BACK = _agreed(RETURN)
SWITCHED = _agreed(ONLINE, CASH_AT_THE_DOOR)


@pytest.mark.parametrize("words", _each("change time|time change karna hai|koi aur din"))
def test_another_time_for_a_booking_asks_what_to_change(words: str) -> None:
    assert _keys(_reply(BOOKED, words)) == ["ask_what_to_change"]


@pytest.mark.parametrize("words", _each("cancel return|return cancel karo|galti se bola"))
def test_only_a_person_can_take_a_return_back(words: str) -> None:
    decision = _reply(SENT_BACK, words)
    assert decision.writes == ()
    assert _keys(decision) == ["handover"]


@pytest.mark.parametrize(
    "words", _each("where is the link|link kahan hai|upi id|how to pay|pay online|gpay karunga")
)
def test_an_order_is_switched_to_online_once(words: str) -> None:
    """A second switch would be a second write of the same thing."""
    decision = _reply(SWITCHED, words, CASH_AT_THE_DOOR)
    assert _keys(decision) == ["done_prepaid", "ask_day_slot"]
    shown = _reply(decision, "kal shaam", CASH_AT_THE_DOOR)
    assert _keys(shown) == ["detail_reattempt", "confirm"]
    for yes in ("haan", "yes, i will pay by upi"):
        writes = _reply(shown, yes, CASH_AT_THE_DOOR).writes
        assert [write.op.value for write in writes] == ["reattempt"]


@pytest.mark.parametrize("words", _each("link nahi aaya|link not received|no link|लिंक नहीं आया"))
def test_a_missing_link_needs_a_person(words: str) -> None:
    assert _keys(_reply(SWITCHED, words, CASH_AT_THE_DOOR)) == ["handover"]


@pytest.mark.parametrize(
    "words",
    _each(
        """
        address sahi hai kal shaam ko bhej do|address same hai kal shaam ko bhej do
        address is correct send tomorrow evening|mera address sahi hai kal shaam bhejo
        address to sahi hi hai kal shaam aana|पता सही है कल शाम को भेज दो
        """
    ),
)
def test_two_sentences_without_a_full_stop(words: str) -> None:
    """Nobody is asked for an address that they have just called right."""
    assert _shown(_reply(WRONG_ADDRESS, words)) == ("2027-01-06", "evening")


@pytest.mark.parametrize(
    "words",
    _each("address sahi nahi hai|address sahi hai kya|address correct karo|address is not right"),
)
def test_an_address_that_nobody_called_right(words: str) -> None:
    assert _keys(_reply(WRONG_ADDRESS, words))[-1] == "ask_address"


def test_this_number_and_not_that_one() -> None:
    """The old number was silently kept, and the driver would have gone there again."""
    decision = _reply(NOT_REACHED, "my flat number is 302 not 203, deliver tomorrow morning")
    assert decision.writes == ()
    assert decision.state.facts.address.line1 == "flat number 302"
    assert _keys(decision) == ["ask_pincode"]


def test_a_stop_is_never_rewritten() -> None:
    for asked in (WHICH_PART, WHICH_DAY, REFUSED, WRONG_ADDRESS):
        read = read_with_rules("stop", False, TUESDAY.date(), asked.replies)
        assert Intent.OPT_OUT in read.intents
