"""STOP in a message that is too long to read. It is permanent, so both mistakes are bad."""

import time

import pytest

from secondknock.conversation.engine import says_stop


@pytest.mark.parametrize("before", range(60, 200))
@pytest.mark.parametrize("words", ["STOP.", "stop messaging me", "unsubscribe"])
def test_a_stop_is_found_wherever_it_stands(words: str, before: int) -> None:
    text = "blah " * before + ". " + words + " " + "blah " * 150
    assert says_stop(text)


@pytest.mark.parametrize("before", range(60, 200))
@pytest.mark.parametrize(
    "words",
    [
        "please don't stop",
        "please don't stop calling me",
        "at the bus stop",
        "I live at the bus stop.",
        "why stop",
    ],
)
def test_a_sentence_that_we_cut_is_not_a_stop(words: str, before: int) -> None:
    text = "blah " * before + words + " " + "blah " * 150
    assert not says_stop(text)


@pytest.mark.parametrize(
    "text",
    [
        "stop1 " * 20_000,
        "delivxry tomorrxw paymxnt " * 5_000,
        "10 to 11 " * 12_000,
        "s.t.o." * 20_000,
        " \n" * 60_000 + "x",
        "\ufdfa" * 100_000,
        "க்" * 60_000,
    ],
)
def test_hostile_text_takes_little_time(text: str) -> None:
    began = time.process_time()
    says_stop(text)
    assert time.process_time() - began < 3
