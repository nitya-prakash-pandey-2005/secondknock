"""Which part of the address is wrong, in the words of the customer."""

from time import perf_counter

import pytest

from secondknock.contracts import AddressDraft, AddressPart, Intent
from secondknock.understanding.address import bare_house_number
from secondknock.understanding.rules import understand_by_rules
from secondknock.understanding.the_rest import (
    has_no_landmark,
    names_the_wrong_part,
    says_the_rest_is_right,
)

HOUSE, LANDMARK, PINCODE = AddressPart.HOUSE, AddressPart.LANDMARK, AddressPart.PINCODE


@pytest.mark.parametrize(
    ("text", "part"),
    [
        ("only the pincode is wrong", PINCODE),
        ("Only pincode is wrong, it is 400069", PINCODE),
        ("just change the pincode to 400069", PINCODE),
        ("the pincode is not correct", PINCODE),
        ("pincode is wrong, correct one is 400069", PINCODE),
        ("the flat number is wrong", HOUSE),
        ("Pincode is right but the house number is wrong", HOUSE),
        ("please update the landmark", LANDMARK),
        ("pincode galat hai, 400069", PINCODE),
        ("bas pincode change karna hai", PINCODE),
        ("pincode sahi nahi hai", PINCODE),
        ("ghar ka number galat hai", HOUSE),
        ("सिर्फ पिनकोड गलत है", PINCODE),
        ("पिनकोड ही गलत है", PINCODE),
        ("मकान नंबर गलत है", HOUSE),
        ("பின்கோடு மட்டும் தப்பு", PINCODE),
        ("பின்கோடு மட்டும் மாத்துங்க", PINCODE),
        ("வீட்டு எண் தவறு", HOUSE),
        ("pincode mattum thappu", PINCODE),
        ("house number mattum maathunga", HOUSE),
    ],
)
def test_the_customer_names_the_wrong_part(text: str, part: AddressPart) -> None:
    assert names_the_wrong_part(text) is part
    read = understand_by_rules(text, True)
    assert read.wrong_part is part
    assert Intent.ADDRESS in read.intents


@pytest.mark.parametrize(
    "text",
    [
        # Two parts, so one of them alone would leave the other one wrong.
        "house number and pincode are wrong",
        "pincode aur landmark dono galat hai",
        "the address is wrong",
        "you came at the wrong time",
        "pincode galat nahi hai",
        "the pincode is not wrong",
        "the pincode is correct",
        "400069",
        "tomorrow evening",
        "yes correct",
    ],
)
def test_nothing_is_named(text: str) -> None:
    assert names_the_wrong_part(text) is None


@pytest.mark.parametrize(
    "text",
    [
        "the rest is same",
        "Rest of the address is correct",
        "Pincode is 400069, rest all correct",
        "everything else is fine",
        "same pincode",
        "the pincode is the same",
        "baaki sab same hai",
        "baki sahi hai, pincode 400069",
        "बाकी सब सही है",
        "बाकी पता वही है",
        "மத்ததெல்லாம் சரி",
        "மீதி அப்படியே",
        "matha ellam same",
        "mathathellam sari dhaan",
    ],
)
def test_the_rest_is_right(text: str) -> None:
    assert says_the_rest_is_right(text)
    assert not understand_by_rules(text, True).day


@pytest.mark.parametrize(
    "text",
    [
        "the rest is not correct",
        "rest is wrong",
        "baaki sab galat hai",
        "baaki sab sahi nahi hai",
        "बाकी सही नहीं है",
        "மத்தது சரி இல்ல",
        "i need rest today",
        "near the rest house, on the correct road",
        "baaki kal batata hu",
        "sab theek hai",
    ],
)
def test_the_rest_is_not_right(text: str) -> None:
    assert not says_the_rest_is_right(text)


@pytest.mark.parametrize(
    "text",
    [
        "no landmark here",
        "there is no landmark",
        "koi landmark nahi hai",
        "लैंडमार्क नहीं है",
        "landmark illa",
        "லேண்ட்மார்க் எதுவும் இல்ல",
    ],
)
def test_there_is_no_landmark(text: str) -> None:
    assert has_no_landmark(text)
    assert understand_by_rules(text, True).has_no_landmark


@pytest.mark.parametrize("text", ["landmark galat nahi hai", "near City Mall", "no", "illa"])
def test_a_landmark_is_not_denied(text: str) -> None:
    assert not has_no_landmark(text)


@pytest.mark.parametrize(
    ("text", "house"),
    [
        ("302", "302"),
        ("302 hai", "302"),
        ("it's 45", "45"),
        ("12/A", "12/A"),
        ("no. 7", "7"),
        ("B-17 please", "B-17"),
        ("नंबर 45 है", "45"),
        ("12A thaan", "12A"),
    ],
)
def test_a_bare_house_number(text: str, house: str) -> None:
    assert bare_house_number(text) == house


@pytest.mark.parametrize(
    "text", ["400069", "9000000012", "5 pm", "23 december", "yes", "", "5 baje"]
)
def test_other_numbers_are_no_house(text: str) -> None:
    assert bare_house_number(text) is None


@pytest.mark.parametrize(
    "piece", ["no.", "no. ", "h no.", "h.no ", "number ", "n0.", "नंबर ", "its "]
)
def test_a_trick_message_is_read_at_once(piece: str) -> None:
    """With two ways to read "no.", forty of them would keep the server busy for days."""
    started = perf_counter()
    assert bare_house_number(piece * 60 + "x") is None
    assert perf_counter() - started < 1


def test_a_part_that_is_right_corrects_nothing() -> None:
    assert understand_by_rules("the pincode is correct", True).address == AddressDraft()
