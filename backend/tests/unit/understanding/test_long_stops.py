"""A STOP inside a longer sentence, as polite or as angry people write it, and its look-alikes.

Both matter: a STOP blocks a customer for good.
"""

from datetime import date
from itertools import product

import pytest

from secondknock.contracts import Intent, TemplateRef
from secondknock.understanding.optout import is_opt_out
from secondknock.understanding.pipeline import read_with_rules

TODAY = date(2027, 1, 5)
SHOWN = (
    TemplateRef("detail_reattempt", {"date": "2027-01-06", "slot": "evening"}),
    TemplateRef("confirm"),
)

POLITE = """
    kindly ensure that i do not receive|please make sure i don't get|i do not wish to receive
    i no longer want to receive|i would not like to get|i don't want to ever receive
    i request that i no longer receive
    """
NO_MORE = "any further|any more|further|more of these"
MESSAGES = "messages|msgs|communications|notifications from your company|updates or messages"


def _split(text: str) -> list[str]:
    return [phrase.strip() for phrase in text.replace("\n", "|").split("|") if phrase.strip()]


def test_every_polite_mix_is_a_stop() -> None:
    mixes = product(_split(POLITE), _split(NO_MORE), _split(MESSAGES))
    texts = [" ".join(parts) for parts in mixes]
    assert [text for text in texts if not is_opt_out(text)] == []
    assert len(texts) == 140


@pytest.mark.parametrize(
    "text",
    [
        "I must insist that you cease messaging me at once.",
        "You people keep writing. Seriously, quit spamming me!!",
        "No additional msgs please, I get too many already",
        "No further texts from your side, thank you",
        "I never want to hear from you again",
        "I do not want to be contacted on this number anymore",
        "Please refrain from sending me any promotional messages",
        "Kindly opt me out of all this",
        "Could you please delete my mobile number from your customer database?",
        "I'd like my phone number to be permanently deleted.",
        "I request you to erase my contact details from all your records.",
        "take my name off your mailing list",
        "pls remove my # from ur list",
        "Delte my number",
        "lose my number",
        "Too many messages! Stop it.",
        "bro so many msgs, just stop",
        "This is spam. End this now",
        "The frequency of your messages is excessive and I ask that they stop.",
        "number delete kar do",
        "मेरा नंबर हटाएं",
        "ab aur message nahi please",
        "अब कोई मैसेज नहीं",
    ],
)
def test_a_stop_inside_a_longer_sentence(text: str) -> None:
    assert is_opt_out(text)


@pytest.mark.parametrize(
    "text",
    [
        # What came, or did not come
        "I did not receive any messages from you",
        "I got no more messages after the first one",
        "there were no further updates from the driver",
        "no more messages came since Monday",
        "I don't get any notification on this phone",
        "na call aaya aur koi message nahi",
        "abhi tak koi message nahi",
        # Somebody else, or only some hours
        "tell the driver to stop calling and texting my wife",
        "please don't let him send more messages",
        "stop messaging me at night",
        "no more messages before 10 in the morning",
        # The number is corrected
        "remove my number and use my wife's number",
        "delete my old number, it is wrong",
        "my number was deleted by mistake, please add it",
        # Something else
        "I don't want to update the address",
        "I don't need to text you, just come",
        "why did you stop sending updates?",
        "don't stop the updates",
        "if you stop texting me how will I know",
        "remove my name from the parcel and write Ravi",
        "too many people at the bus stop",
        "the messages are fine, stop at the gate",
        "I am sick of waiting, come tomorrow",
        "how do I opt for online payment",
    ],
)
def test_what_only_looks_like_a_long_stop(text: str) -> None:
    assert not is_opt_out(text)


@pytest.mark.parametrize(
    "text",
    [
        "👍 no more msgs after this",
        "Yes, that is fine. However, ensure I do not receive any further messages after this.",
        "I accept the Wednesday evening delivery and request that no further messages be sent.",
        "book karo. iske baad chup raho",
        "haan theek hai, ab koi message nahi",
        "ok book it. no future msgs",
    ],
)
def test_a_yes_and_then_a_stop_is_both(text: str) -> None:
    read = read_with_rules(text, False, TODAY, SHOWN)
    assert {Intent.CONFIRM, Intent.OPT_OUT} <= read.intents


@pytest.mark.parametrize("text", ["chup raho", "be quiet"])
def test_be_quiet_alone_is_anger_and_no_stop(text: str) -> None:
    assert not is_opt_out(text)
