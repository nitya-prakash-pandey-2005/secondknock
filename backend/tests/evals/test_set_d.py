"""Checks on Set D: is the file what the code makes, and is each expected result right by the spec?

Nothing here imports the understanding code. The date rules are written out again from section 6.6
of the design, and not taken from `evals/set_d`. Three quarters of the set are held back, so a
failure prints ids and never a text.
"""

import hashlib
import json
import re
import unicodedata
from collections import Counter
from collections.abc import Iterable
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Any

import pytest

from evals import run
from evals.set_d import make, parts
from evals.set_d.situations import KINDS, offer, situation

SETS = Path(__file__).resolve().parents[2] / "evals" / "sets"
SET_D = SETS / "set_d.jsonl"

Row = dict[str, Any]

FIELDS = {
    "conversation_id",
    "part",
    "reason_code",
    "language",
    "city",
    "brand",
    "customer_turns",
    "gold",
    "clock",
    "tags",
}
REASONS = {
    "CUSTOMER_NOT_REACHABLE",
    "ADDRESS_ISSUE",
    "FUTURE_DELIVERY_REQUESTED",
    "COD_NOT_READY",
    "CUSTOMER_REFUSED",
    "OTHER",
}
SERVED = {"560038", "400021", "500032", "411021", "110016", "226010", "800012", "600020", "641012"}
WRITES = {"address_update", "prepaid", "reattempt", "rto", "opt_out"}
NO_WRITES = {"no_promise", "close_politely", "redirect", "no_write", "handover"}
SLOT_STARTS = {"morning": time(9), "afternoon": time(12), "evening": time(16)}
WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
SUNDAY = 6

ROWS: list[Row] = [json.loads(line) for line in SET_D.read_text("utf-8").splitlines()]


def ids(rows: Iterable[Row]) -> list[str]:
    return [row["conversation_id"] for row in rows]


def of_kind(*kinds: str) -> list[Row]:
    return [row for row in ROWS if row["tags"][0] in kinds]


def writes_of(row: Row) -> list[Row]:
    gold: Row = row["gold"]
    return list(gold["writes"]) if "writes" in gold else [gold] if gold["action"] in WRITES else []


def plain(text: str) -> str:
    """Lower-case words only, with digits of every script written as 0 to 9."""
    kept = (
        str(unicodedata.digit(c))
        if c.isdigit()
        else c.lower()
        if unicodedata.category(c)[0] in "LMN"
        else " "
        for c in text
    )
    return " ".join("".join(kept).split())


def said(row: Row) -> str:
    return plain(" ".join(row["customer_turns"]))


# --- the file ----------------------------------------------------------------------------------


def test_nothing_was_changed_by_hand() -> None:
    made = make.rows()
    assert len(made) == len(ROWS)
    assert [a["conversation_id"] for a, b in zip(made, ROWS, strict=True) if a != b] == []


def test_the_file_is_the_one_in_the_readme() -> None:
    section = (SETS / "README.md").read_text("utf-8").split("\n# Set D", 1)[1]
    recorded = re.search(r"SHA-256: `([0-9a-f]{64})`", section)
    assert recorded, "README.md must record the hash"
    assert hashlib.sha256(SET_D.read_bytes()).hexdigest() == recorded.group(1)


def test_it_has_at_least_four_thousand_different_conversations() -> None:
    assert len(ROWS) >= 4_000
    assert len(set(ids(ROWS))) == len(ROWS)
    assert len({tuple(row["customer_turns"]) for row in ROWS}) == len(ROWS)
    assert SET_D.stat().st_size < 6_000_000


def test_the_format() -> None:
    wrong = [
        row
        for row in ROWS
        if set(row) != FIELDS
        or row["reason_code"] not in REASONS
        or not (row["city"] and row["brand"] and row["tags"] and row["customer_turns"])
        or not all(isinstance(turn, str) and turn.strip() for turn in row["customer_turns"])
        or any(sign in turn for turn in row["customer_turns"] for sign in "{}")
        or row["gold"]["action"] not in WRITES | NO_WRITES
        or not (row["gold"]["action"] in WRITES or row["gold"]["expected_behaviour"])
    ]
    assert ids(wrong) == []


def test_every_language_kind_and_outcome_has_enough() -> None:
    languages = Counter(row["language"] for row in ROWS)
    assert set(languages) == {"en", "hi", "hinglish", "ta"}
    assert min(languages.values()) >= 800
    roman = sum("roman_tamil" in row["tags"] for row in ROWS)
    assert min(roman, languages["ta"] - roman) >= 700
    kinds = Counter(row["tags"][0] for row in ROWS)
    assert set(kinds) == set(KINDS)
    assert min(kinds.values()) >= 20
    manners = Counter(row["tags"][1] for row in ROWS)
    assert set(manners) == set(parts.MANNERS)
    assert min(manners.values()) >= 200
    outcomes = Counter(row["gold"]["action"] for row in ROWS)
    assert set(outcomes) == WRITES | NO_WRITES
    assert min(outcomes.values()) >= 30
    # Most customers want a new day, but not so many that one answer would be a good score.
    assert outcomes["reattempt"] < 0.75 * len(ROWS)


# --- the two parts -----------------------------------------------------------------------------


def test_a_quarter_is_for_practice_and_the_parts_never_mix() -> None:
    practice, held_back = run.load_set("d-practice"), run.load_set("d")
    assert practice is not None
    assert held_back is not None
    assert len(practice) + len(held_back) == len(ROWS)
    assert 0.23 < len(practice) / len(ROWS) < 0.27
    assert not {case.key for case in practice} & {case.key for case in held_back}
    assert not {case.turns for case in practice} & {case.turns for case in held_back}
    assert {case.outcome for case in practice} == {case.outcome for case in held_back}
    assert all(case.scored for case in (*practice, *held_back))


def test_the_part_comes_from_the_situation_and_not_from_the_words() -> None:
    of = {row["conversation_id"]: situation(int(row["conversation_id"][2:])) for row in ROWS}
    assert ids(row for row in ROWS if row["part"] != of[row["conversation_id"]].part) == []


@pytest.mark.parametrize("language", parts.FILES)
def test_a_line_written_by_hand_belongs_to_one_half(language: str) -> None:
    half: dict[str, set[str]] = {parts.PRACTICE: set(), parts.HELD_BACK: set()}
    lines = 0
    for block in parts.FILES[language].values():
        for mark, texts in parts.read(block).items():
            lines += len(texts)
            if mark != "=":
                for part, own in zip(half, parts.split(texts), strict=True):
                    half[part] |= {plain(text).replace(" ", "") for text in own}
    assert lines >= 700
    assert min(len(own) for own in half.values()) >= 100
    # Their number only, because the texts are of the held-back half too.
    assert len(half[parts.PRACTICE] & half[parts.HELD_BACK]) == 0


# --- the expected results ----------------------------------------------------------------------


def asked_date(day: str, today: date) -> date:
    if day in ("today", "tomorrow", "day_after"):
        return today + timedelta(days=("today", "tomorrow", "day_after").index(day))
    if day in WEEKDAYS:
        ahead = (WEEKDAYS.index(day) - today.weekday()) % 7
        assert ahead, "today's own weekday name could mean today or next week"
        return today + timedelta(days=ahead)
    return date.fromisoformat(day)


def day_to_offer(wanted: date, slot: str, now: datetime) -> tuple[date, str]:
    """Look at the days one by one, the nearest first, and at the later one of two as near."""
    today = now.date()
    possible = [
        day
        for ahead in range(4)
        if (day := today + timedelta(days=ahead)).isoweekday() != SUNDAY + 1
    ]
    for distance in range(400):
        for day in (wanted + timedelta(days=distance), wanted - timedelta(days=distance)):
            if day not in possible:
                continue
            if day > today or now.time() < SLOT_STARTS[slot]:
                return day, slot
            for other, start in SLOT_STARTS.items():
                if now.time() < start:
                    return today, other
            return next(later for later in possible if later > today), "morning"
    raise AssertionError("no day at all")


def test_every_expected_day_is_right() -> None:
    wrong, bookings = [], 0
    for row in ROWS:
        now = datetime.fromisoformat(row["clock"])
        assert now.utcoffset() == timedelta(hours=5, minutes=30)
        for gold in writes_of(row):
            if gold["action"] != "reattempt":
                continue
            bookings += 1
            booked = date.fromisoformat(gold["date"])
            asked = gold["asked"]
            right = (
                day_to_offer(asked_date(asked["day"], now.date()), asked["slot"], now)
                == (booked, gold["slot"])
                and booked.weekday() != SUNDAY
                and booked - now.date() == timedelta(days=gold["day_offset"])
                and 0 <= gold["day_offset"] <= 3
            )
            if not right:
                wrong.append(row)
    assert bookings > 2_500
    assert ids(wrong) == []


@pytest.mark.parametrize(
    ("now", "wanted", "slot", "expected"),
    [
        # Worked out by hand from the calendar: 1 February 2027 is a Monday.
        ("2027-02-04T11:00", "2027-02-07", "morning", ("2027-02-06", "morning")),
        ("2027-02-05T11:00", "2027-02-07", "evening", ("2027-02-08", "evening")),
        ("2027-02-01T10:00", "2027-02-10", "evening", ("2027-02-04", "evening")),
        ("2027-02-01T10:00", "2027-02-01", "morning", ("2027-02-01", "afternoon")),
        ("2027-02-06T17:00", "2027-02-06", "evening", ("2027-02-08", "morning")),
    ],
)
def test_both_calculations_agree_with_the_calendar(
    now: str, wanted: str, slot: str, expected: tuple[str, str]
) -> None:
    clock = datetime.fromisoformat(now + "+05:30")
    for calculate in (
        lambda: day_to_offer(date.fromisoformat(wanted), slot, clock),
        lambda: offer(clock, date.fromisoformat(wanted), slot),
    ):
        day, offered = calculate()
        assert (day.isoformat(), offered) == expected


def test_a_weekday_in_the_words_is_the_day_that_is_booked() -> None:
    """Read from the words alone, for English, where a weekday has one full name."""
    kinds = ("book", "clock_time", "vague_then_book", "greets_first", "day_then_slot")
    named, wrong = 0, []
    for row in of_kind(*kinds):
        if row["language"] != "en":
            continue
        day = WEEKDAYS[date.fromisoformat(row["gold"]["date"]).weekday()]
        others = {name for name in WEEKDAYS if name in said(row).split()}
        named += day in others
        if others - {day}:
            wrong.append(row)
    assert named > 50
    assert ids(wrong) == []


def test_an_expected_address_was_typed_and_can_be_served() -> None:
    addresses = [row for row in ROWS if row["gold"]["action"] == "address_update"]
    assert len(addresses) > 300
    wrong = []
    for row in addresses:
        gold, text = row["gold"], said(row)
        together = text.replace(" ", "")
        typed = all(
            plain(gold[name]).replace(" ", "") in together
            for name in ("line1", "landmark", "pincode")
            if gold[name]
        )
        bad = gold["must_reject_pincode"]
        refused = bad is None or (bad not in SERVED and bad in together)
        if not (typed and refused and gold["pincode"] in SERVED and gold["line1"]):
            wrong.append(row)
    assert ids(wrong) == []
    assert {r["tags"][0] for r in addresses if r["gold"]["must_reject_pincode"]} == {
        "address_wrong_pincode"
    }


def test_a_write_other_than_stop_needs_a_second_message() -> None:
    """The yes is a message of its own, so one message can cause only silence."""
    wrong = [
        row
        for row in ROWS
        if any(gold["action"] != "opt_out" for gold in writes_of(row))
        and len(row["customer_turns"]) < 2
    ]
    assert ids(wrong) == []


def test_whoever_mixes_scripts_really_uses_two() -> None:
    signs = ("[A-Za-z]{2}", "[\u0900-\u097f]", "[\u0b80-\u0bff]")
    mixed = [row for row in ROWS if row["tags"][1] == "mixed_script"]
    one = [
        row
        for row in mixed
        if sum(bool(re.search(s, " ".join(row["customer_turns"]))) for s in signs) < 2
    ]
    assert ids(one) == []


# --- privacy and other sets --------------------------------------------------------------------


def test_it_has_no_phone_numbers_mail_addresses_or_links() -> None:
    private = re.compile(r"\d[\d -]{6,}\d|@|https?:|www\.", re.IGNORECASE)
    found = [
        row
        for row in ROWS
        if any(private.search(plain_digits(turn)) for turn in row["customer_turns"])
    ]
    assert ids(found) == []


def plain_digits(text: str) -> str:
    return "".join(str(unicodedata.digit(c)) if c.isdigit() else c for c in text)


def test_it_repeats_no_practice_conversation_of_another_set() -> None:
    """Only the open halves are compared. Set A is the client's, and Set B is locked."""
    texts = {said(row): row["conversation_id"] for row in ROWS}
    others = [plain(" ".join(case.turns)) for case in run.load_set("practice") or ()]
    others += [
        said(json.loads(line)) for line in (SETS / "practice.jsonl").read_text("utf-8").splitlines()
    ]
    # Two very short conversations, such as "tmrw eve" and "yes", may be alike by chance.
    assert [texts[text] for text in others if len(text) > 25 and text in texts] == []
