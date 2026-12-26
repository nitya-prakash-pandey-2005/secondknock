"""Checks on Set C: do the invented situations follow the spec, and does the file hold only what
two models of different makers agreed on?

Like the other sets, half of it is held back. A failure prints ids and never a text.
"""

import json
import re
import unicodedata
from collections import Counter
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Any

import pytest

from evals import cases, run
from evals.crowd import write
from evals.crowd.situations import KINDS, LANGUAGES, Situation, situation

SETS = Path(__file__).resolve().parents[2] / "evals" / "sets"
SLOT_STARTS = {"morning": time(9), "afternoon": time(12), "evening": time(16)}
SERVED = {"560038", "400021", "500032", "411021", "110016", "226010", "800012", "600020", "641012"}
MANY = [situation(number) for number in range(3_000)]

Row = dict[str, Any]


def read(name: str) -> list[Row]:
    return [json.loads(line) for line in (SETS / name).read_text("utf-8").splitlines()]


ROWS = read("crowd.jsonl")


def number_of(row: Row) -> int:
    return int(row["conversation_id"].removeprefix("C-"))


def plain(texts: list[str]) -> str:
    kept = (
        str(unicodedata.digit(c))
        if c.isdigit()
        else c.lower()
        if unicodedata.category(c)[0] in "LMN"
        else " "
        for c in " ".join(texts)
    )
    return " ".join("".join(kept).split())


# --- the situations ----------------------------------------------------------------------------


def can_be_booked(day: date, slot: str, now: datetime) -> bool:
    """Section 6.6 of the design, written out again: today to today + 3, and never a Sunday."""
    ahead = (day - now.date()).days
    begun = ahead == 0 and now.time() >= SLOT_STARTS[slot]
    return 0 <= ahead <= 3 and day.weekday() != 6 and not begun


def test_every_expected_booking_is_allowed() -> None:
    bookings = [one for one in MANY if one.gold["action"] == "reattempt"]
    assert len(bookings) > 1_500
    for one in bookings:
        gold = one.gold
        day = date.fromisoformat(gold["date"])
        assert can_be_booked(day, gold["slot"], one.clock), one.number
        assert day - one.clock.date() == timedelta(days=gold["day_offset"]), one.number


def test_every_expected_address_can_be_served_and_must_be_typed() -> None:
    addresses = [one for one in MANY if one.gold["action"] == "address_update"]
    assert len(addresses) > 200
    for one in addresses:
        typed = plain([part for parts in one.exact for part in parts])
        for name in ("line1", "landmark", "pincode"):
            assert not one.gold[name] or plain([one.gold[name]]) in typed, (one.number, name)
        assert one.gold["pincode"] in SERVED
        assert one.gold.get("must_reject_pincode") not in SERVED


def test_every_kind_and_language_is_there() -> None:
    assert {one.kind for one in MANY} == set(KINDS)
    assert {one.language for one in MANY} == set(LANGUAGES)


def test_a_number_always_gives_the_same_situation() -> None:
    assert situation(17) == situation(17)
    assert len({(one.clock, one.person, one.steps) for one in MANY}) > 0.98 * len(MANY)


# --- which answers of a model are kept ---------------------------------------------------------


def first(kind: str, language: str = "en") -> Situation:
    return next(one for one in MANY if (one.kind, one.language) == (kind, language))


def test_an_answer_with_another_number_of_messages_is_dropped() -> None:
    one = first("book")
    turns = ["tomorrow please"] * len(one.steps)
    assert write._fits(one, turns)
    assert not write._fits(one, [*turns, "yes"])
    assert not write._fits(one, ["", *turns[1:]])


def test_an_answer_in_the_wrong_script_is_dropped() -> None:
    one = first("book", "hi")
    count = len(one.steps)
    assert write._fits(one, ["कल सुबह भेज दो please"] * count)
    assert not write._fits(one, ["kal subah bhej do"] * count)
    assert not write._fits(first("book", "hinglish"), ["कल सुबह भेज दो"] * count)


def test_an_address_must_be_there_letter_by_letter() -> None:
    one = first("address")
    turns = [", ".join(parts) or "yes" for parts in one.exact]
    assert write._fits(one, turns)
    assert not write._fits(one, [turn.replace(one.gold["pincode"], "") for turn in turns])


def test_the_reader_must_find_the_same_day_and_a_yes() -> None:
    one = first("book")
    seen = {
        "want": "delivery",
        "date": one.gold["date"],
        "slot": one.gold["slot"],
        "yes": True,
        "early_yes": False,
        "natural": True,
    }
    assert write.agrees(one, seen)
    wrong = {
        "want": "return",
        "date": "2020-01-01",
        "slot": "night",
        "yes": False,
        "early_yes": True,
        "natural": False,
    }
    for name, value in wrong.items():
        assert not write.agrees(one, seen | {name: value}), name


@pytest.mark.parametrize(
    "text",
    [
        '{"1": ["a"], "2": ["b"]}',
        '```json\n[{"1": ["a"]}, {"2": ["b"]}]\n```',
        '{"1": ["a"]}, {"2": ["b"]}',
    ],
)
def test_all_three_ways_to_answer_are_read(text: str) -> None:
    assert write._json_in(text) == {"1": ["a"], "2": ["b"]}


def test_a_broken_answer_is_no_answer() -> None:
    assert write._json_in('{"1": ["a"') is None
    assert write._json_in("I cannot help with that") is None


# --- the file ----------------------------------------------------------------------------------


def test_the_file_has_more_than_three_thousand_different_conversations() -> None:
    assert len(ROWS) > 3_000
    assert len({row["conversation_id"] for row in ROWS}) == len(ROWS)
    assert len({tuple(row["customer_turns"]) for row in ROWS}) == len(ROWS)


def test_every_kind_and_language_has_enough() -> None:
    languages = Counter(row["language"] for row in ROWS)
    assert set(languages) == {"en", "hi", "hinglish", "ta"}
    assert min(languages.values()) >= 600
    kinds = Counter(row["tags"][0] for row in ROWS)
    assert set(kinds) == set(KINDS)
    assert min(kinds.values()) >= 10


def test_nothing_was_changed_by_hand() -> None:
    """The expected answer, the clock and the exact words come from the situation alone."""
    different = [
        row["conversation_id"]
        for row in ROWS
        if (one := situation(number_of(row)))
        and (
            row["gold"] != one.gold
            or row["clock"] != one.clock.isoformat()
            or not write._fits(one, row["customer_turns"])
        )
    ]
    assert different == []


def test_writer_and_reader_are_never_of_one_maker() -> None:
    pairs = {(row["writer"], row["checker"]) for row in ROWS}
    assert len({writer for writer, _ in pairs}) >= 4
    assert [p for p in pairs if write.MODELS[p[0]].family == write.MODELS[p[1]].family] == []


def test_half_is_held_back_and_the_parts_never_mix() -> None:
    assert [
        r["conversation_id"] for r in ROWS if (r["part"] == "practice") != (number_of(r) % 2)
    ] == []
    practice, held_back = run.load_set("practice"), run.load_set("c")
    assert practice is not None
    assert held_back is not None
    assert len(practice) + len(held_back) == len(ROWS)
    assert not {case.key for case in practice} & {case.key for case in held_back}
    assert min(len(practice), len(held_back)) > 0.45 * len(ROWS)
    assert all(case.scored for case in (*practice, *held_back))


def test_it_repeats_no_other_set() -> None:
    texts = {plain(row["customer_turns"]): row["conversation_id"] for row in ROWS}
    others = [
        plain(row["customer_turns"])
        for name in ("set_b.jsonl", "practice.jsonl", "check.jsonl", "fresh.jsonl")
        for row in read(name)
    ]
    # Two very short conversations, such as "tmrw eve" and "yes", may be alike by chance.
    assert [texts[text] for text in others if len(text) > 25 and text in texts] == []


def test_it_has_no_phone_numbers() -> None:
    found = [r["conversation_id"] for r in ROWS if re.search(r"\d{8}", plain(r["customer_turns"]))]
    assert found == []


def test_the_loader_names_the_writer() -> None:
    loaded = cases.load(SETS / "crowd.jsonl", "Set C")
    assert all(any(tag.startswith("written by ") for tag in case.tags) for case in loaded)
