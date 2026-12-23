"""Whatever a customer types, nothing crashes, hangs, or changes meaning by its spacing."""

import time
from collections.abc import Callable

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from secondknock.understanding.address import must_stay_local, parse_address
from secondknock.understanding.dates import find_day
from secondknock.understanding.language import detect_language
from secondknock.understanding.optout import is_opt_out
from secondknock.understanding.rules import understand_by_rules

EVERYTHING: list[Callable[[str], object]] = [
    is_opt_out,
    find_day,
    detect_language,
    lambda text: parse_address(text, expecting=True),
    lambda text: parse_address(text, expecting=False),
    lambda text: must_stay_local(text, expecting=False),
    lambda text: understand_by_rules(text, expecting_address=True),
    lambda text: understand_by_rules(text, expecting_address=False),
]
MESSAGES = [
    "STOP",
    "stop wasting my time",
    "kal nahi parso shaam ko",
    "yes but in the evening",
    "don't cancel, come tomorrow",
    "kal aaya tha koi nahi",
    "हाँ, कल शाम को भेज दीजिए",
    "நாளை மறுநாள் மாலை வாருங்கள்",
    "Flat 5, Rose Street, near City Mall, pincode 400050",
    "deliver after 5 pm on Friday",
]
HOSTILE = [
    "1 " * 250,
    "a" * 500,
    "12-" * 166,
    "near " * 100,
    "kal nahi " * 55,
    "ke paas " * 62,
    "pin " * 125,
    "123456 " * 71,
    "s t o " * 83,
    ", . ? " * 83,
    "day after " * 50,
    "\u200b" * 500,
    "\ufdfa" * 500,
    "tomorow " * 62,
    "क" + "\u093c" * 499,
    "a1" * 250,
]
SOUP = st.lists(
    st.sampled_from(
        [
            "kal",
            "parso",
            "nahi",
            "mat",
            "haan",
            "stop",
            "near",
            "ke",
            "paas",
            "pin",
            "400021",
            "40002",
            "flat",
            "5",
            ",",
            ".",
            "?",
            "cancel",
            "tomorrow",
            "not",
            "or",
            "evening",
            "koi",
            "aaya",
            "tha",
            "நாளை",
            "வேண்டாம்",
            "कल",
            "नहीं",
            "5",
            "pm",
            "discount",
            "if",
            "message",
            "band",
            "karo",
            "landmark",
            ":",
            "road",
            "9000000001",
            "\u200d",
        ]
    ),
    max_size=25,
).map(" ".join)


@given(st.one_of(st.text(max_size=500), SOUP))
@settings(max_examples=400, deadline=None)
def test_no_input_crashes_anything(text: str) -> None:
    for function in EVERYTHING:
        function(text)


@given(st.sampled_from(MESSAGES), st.data())
@settings(max_examples=400, deadline=None)
def test_spacing_case_and_hidden_characters_change_nothing(text: str, data: st.DataObject) -> None:
    hidden = st.sampled_from(["", "", "", "\u200b", "\u200d", "\ufeff", "\u2060"])
    changed = "".join(
        data.draw(st.sampled_from([char, char.upper(), char.lower()]))
        + data.draw(hidden)
        + (data.draw(st.sampled_from(["", " ", "  \u00a0"])) if char == " " else "")
        for char in text
    )
    plain, noisy = understand_by_rules(text, False), understand_by_rules(f"  {changed} ", False)
    assert noisy.intents == plain.intents
    assert (noisy.day, noisy.slot, noisy.language) == (plain.day, plain.slot, plain.language)
    assert is_opt_out(changed) == is_opt_out(text)
    assert must_stay_local(changed, False) == must_stay_local(text, False)


@pytest.mark.parametrize("text", HOSTILE, ids=range(len(HOSTILE)))
def test_hostile_text_is_read_quickly(text: str) -> None:
    for function in EVERYTHING:
        start = time.perf_counter()
        function(text)
        assert time.perf_counter() - start < 0.5
