"""The names of the demo's customers: different ones, and never those of a real person."""

import pytest

from secondknock.ingest.intake import (
    LIVE_CHECK_NAME,
    MADE_UP_NAMES,
    OLD_SIMULATED_NAME,
    OLD_VISITOR_NAME,
    SIMULATED_NAMES,
    VISITOR_NAMES,
    one_of,
    shown_name,
)
from secondknock.understanding.words import ENGLISH, HINDI, TAMIL


def test_every_name_is_marked_and_used_once() -> None:
    names = [*VISITOR_NAMES, *SIMULATED_NAMES]
    assert all(name.endswith(" (demo)") for name in names)
    assert len(set(names)) == len(names) == 24
    assert set(names) < MADE_UP_NAMES


def test_no_name_hides_a_word_that_customers_need() -> None:
    """The customer's name is hidden in their messages, so it must not be an ordinary word."""
    words = {word.removesuffix("*") for word in (*ENGLISH, *HINDI, *TAMIL)}
    for name in (*VISITOR_NAMES, *SIMULATED_NAMES):
        assert name.split()[0].lower() not in words


@pytest.mark.parametrize("names", [VISITOR_NAMES, SIMULATED_NAMES])
def test_one_case_always_gets_the_same_name(names: tuple[str, ...]) -> None:
    seeds = [f"case {number}" for number in range(400)]
    assert [one_of(names, seed) for seed in seeds] == [one_of(names, seed) for seed in seeds]
    assert {one_of(names, seed) for seed in seeds} == set(names)


def test_the_desk_gives_the_old_cases_different_names() -> None:
    awbs = [f"DLVTEST{number}" for number in range(400)]
    assert {shown_name(OLD_VISITOR_NAME, awb) for awb in awbs} == set(VISITOR_NAMES)
    assert {shown_name(OLD_SIMULATED_NAME, awb) for awb in awbs} == set(SIMULATED_NAMES)
    for name in ("Rosalind Quibble", VISITOR_NAMES[3], LIVE_CHECK_NAME, "", None):
        assert shown_name(name, awbs[0]) == name
