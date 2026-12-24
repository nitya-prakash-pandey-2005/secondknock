"""Numbers as people say them to the keyboard: hours, days of the month and pincodes."""

import pytest

from secondknock.understanding.spoken import (
    dates_in_digits,
    digits_in_figures,
    hours_in_digits,
    number_of,
)


@pytest.mark.parametrize(
    ("word", "number"),
    [
        ("seven", 7),
        ("saat", 7),
        ("सात", 7),
        ("ezhu", 7),
        ("ஏழு", 7),
        ("छह", 6),
        ("ரெண்டு", 2),
        ("baarah", 12),
        ("house", None),
        ("घर", None),
    ],
)
def test_a_number_word_in_four_languages(word: str, number: int | None) -> None:
    assert number_of(word) == number


@pytest.mark.parametrize(
    ("said", "figures"),
    [
        ("paanch baje", "5 baje"),
        ("kal paanch chhe baje ke beech", "kal 5 se 6 baje ke beech"),
        ("शाम सात बजे", "शाम 7 बजे"),
        ("காலைல பத்து மணிக்கு", "காலைல 10 மணிக்கு"),
        ("five pm", "5 pm"),
        ("gali number teen", "gali number teen"),
        ("do din baad", "do din baad"),
    ],
)
def test_hours(said: str, figures: str) -> None:
    assert hours_in_digits(said) == figures


@pytest.mark.parametrize(
    ("said", "figures"),
    [
        ("छह तारीख की शाम", "6 तारीख की शाम"),
        ("pandrah tarikh ko", "15 tarikh ko"),
        ("ezhu thethi", "7 thethi"),
        ("irubathi onnu thethi", "21 thethi"),
        ("the sixth of january", "the 6th of january"),
        ("january the twenty sixth", "january the 26th"),
        ("twenty six january", "26 january"),
        ("on the seventh please", "on the 7th please"),
        ("second floor", "second floor"),
        ("the first time", "the first time"),
        ("ek date bata do", "ek date bata do"),
        ("one may ask", "one may ask"),
        ("do teen baar", "do teen baar"),
    ],
)
def test_days_of_the_month(said: str, figures: str) -> None:
    assert dates_in_digits(said) == figures


@pytest.mark.parametrize(
    ("said", "figures"),
    [
        ("pin five six zero zero three eight", "pin 560038"),
        ("five six double zero three eight", "560038"),
        ("fifty six zero zero thirty eight", "560038"),
        ("पिन एक एक शून्य शून्य एक छह", "पिन 110016"),
        ("chaar ek ek zero do ek", "411021"),
        ("two three days", "two three days"),
        ("flat number three", "flat number three"),
    ],
)
def test_a_long_row_of_digits(said: str, figures: str) -> None:
    assert digits_in_figures(said) == figures
