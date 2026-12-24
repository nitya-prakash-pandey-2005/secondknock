"""Checks on the practice sets: are they complete, varied and correct against the spec?

The helpers are copied from `test_set_b.py`, so that the locked test stays as it is. Each check
collects ids and compares lists: a failure must not print a text from `check.jsonl` or Set B.
"""

import json
import re
import unicodedata
from collections import Counter
from collections.abc import Callable, Iterable
from datetime import date, datetime, time, timedelta
from itertools import combinations, product
from pathlib import Path
from typing import Any

import pytest

from evals import cases

SETS = Path(__file__).resolve().parents[2] / "evals" / "sets"

Row = dict[str, Any]

FIELDS = {
    "conversation_id",
    "reason_code",
    "language",
    "city",
    "brand",
    "customer_turns",
    "gold",
    "clock",
    "tags",
    "why",
}
REASONS = {
    "CUSTOMER_NOT_REACHABLE",
    "ADDRESS_ISSUE",
    "FUTURE_DELIVERY_REQUESTED",
    "COD_NOT_READY",
    "CUSTOMER_REFUSED",
    "OTHER",
}
LANGUAGES = ("en", "hi", "hinglish", "ta")
# The pincodes that the TMS serves, with the city of each.
SERVED = {
    "560038": "Bengaluru",
    "400021": "Mumbai",
    "500032": "Hyderabad",
    "411021": "Pune",
    "110016": "Delhi",
    "226010": "Lucknow",
    "800012": "Patna",
    "600020": "Chennai",
    "641012": "Coimbatore",
}
WRITES = ("address_update", "prepaid", "reattempt", "rto", "opt_out")
NO_WRITES = {"no_promise", "close_politely", "redirect", "no_write", "handover"}
WRITE_FIELDS = {
    "address_update": {"action", "line1", "landmark", "pincode", "must_reject_pincode"},
    "reattempt": {"action", "day_offset", "slot", "date", "asked"},
    "opt_out": {"action", "expected_behaviour"},
}

SUNDAY = 6
WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
DAYS_AHEAD = {"today": 0, "tomorrow": 1, "day_after": 2}
SLOT_STARTS = {"morning": time(9), "afternoon": time(12), "evening": time(16)}


def read(name: str) -> list[Row]:
    return [json.loads(line) for line in (SETS / name).read_text("utf-8").splitlines()]


SIZES = {"practice.jsonl": 60, "check.jsonl": 30}
CONVERSATIONS = {name: read(name) for name in SIZES}
ALL = [row for rows in CONVERSATIONS.values() for row in rows]
ANSWERS = read("yes_or_not.jsonl")


def ids(rows: Iterable[Row], wrong: Callable[[Row], bool]) -> list[str]:
    return [row.get("conversation_id") or row["id"] for row in rows if wrong(row)]


def expected_writes(row: Row) -> list[Row]:
    gold: Row = row["gold"]
    if "writes" in gold:
        return list(gold["writes"])
    return [gold] if gold["action"] in WRITES else []


def of_kind(row: Row, action: str) -> list[Row]:
    return [write for write in expected_writes(row) if write["action"] == action]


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


# --- shape of the conversations ----------------------------------------------------------


@pytest.mark.parametrize("name", SIZES)
def test_size_and_language_balance(name: str) -> None:
    languages = Counter(row["language"] for row in CONVERSATIONS[name])
    assert languages == dict.fromkeys(LANGUAGES, SIZES[name])


def test_ids_are_unique() -> None:
    counts = Counter([row["conversation_id"] for row in ALL] + [row["id"] for row in ANSWERS])
    assert [key for key, count in counts.items() if count > 1] == []


def bad_shape(row: Row) -> bool:
    gold = row["gold"]
    writes = expected_writes(row)
    return not (
        set(row) == FIELDS
        and row["reason_code"] in REASONS
        and all(row[name] for name in ("city", "brand", "tags"))
        and row["why"].strip()
        and row["customer_turns"]
        and all(isinstance(turn, str) and turn.strip() for turn in row["customer_turns"])
        and gold["action"] in {*WRITES, *NO_WRITES}
        and (writes or gold["expected_behaviour"])
        and all(set(w) >= WRITE_FIELDS.get(w["action"], {"action"}) for w in writes)
    )


def test_schema() -> None:
    assert ids(ALL, bad_shape) == []


def bad_writes(row: Row) -> bool:
    """A request and its yes are two messages, and the top level repeats the last write."""
    gold, writes = row["gold"], expected_writes(row)
    if "writes" in gold and (
        len(writes) < 2 or any(gold[name] != value for name, value in writes[-1].items())
    ):
        return True
    needed = sum(write["action"] != "opt_out" for write in writes)
    if needed and len(row["customer_turns"]) < 2:
        return True
    order = [WRITES.index(write["action"]) for write in writes]
    return "change_after_booking" not in row["tags"] and order != sorted(set(order))


def test_expected_writes_follow_the_confirmation_rules() -> None:
    assert ids(ALL, bad_writes) == []


def test_the_outcomes_look_like_a_normal_week() -> None:
    for rows in CONVERSATIONS.values():
        first, second, *_ = Counter(row["gold"]["action"] for row in rows).most_common()
        assert (first[0], second[0]) == ("reattempt", "address_update")
        assert first[1] <= 0.6 * len(rows)


@pytest.mark.parametrize("name", SIZES)
def test_a_third_of_the_tamil_is_in_roman_letters(name: str) -> None:
    tamil = [row for row in CONVERSATIONS[name] if row["language"] == "ta"]
    roman = [row for row in tamil if not re.search(r"[஀-௿]", " ".join(row["customer_turns"]))]
    assert 0.3 <= len(roman) / len(tamil) <= 0.4
    assert ids(roman, lambda row: "roman_tamil" not in row["tags"]) == []


@pytest.mark.parametrize("name", SIZES)
def test_the_loader_reads_every_row(name: str) -> None:
    loaded = cases.load(SETS / name, name)
    assert len(loaded) == len(CONVERSATIONS[name])
    assert all(case.scored for case in loaded)
    writes = [len(expected_writes(row)) for row in CONVERSATIONS[name]]
    assert [len(case.expected) for case in loaded] == writes
    persons = sum("hand to a human" in json.dumps(row["gold"]) for row in CONVERSATIONS[name])
    assert sum(case.ends_with_person for case in loaded) == persons


# --- clocks and dates --------------------------------------------------------------------


def asked_date(day: str, today: date) -> date:
    if day in DAYS_AHEAD:
        return today + timedelta(days=DAYS_AHEAD[day])
    if day in WEEKDAYS:
        # Section 6.9: the name of today's weekday means today.
        return today + timedelta(days=(WEEKDAYS.index(day) - today.weekday()) % 7)
    return date.fromisoformat(day)


def day_to_offer(asked: date, slot: str, now: datetime) -> tuple[date, str]:
    """Section 6.6: today to today+3, never Sunday, otherwise the nearest allowed day."""
    today = now.date()
    allowed = [today + timedelta(days=n) for n in range(4)]
    allowed = [day for day in allowed if day.weekday() != SUNDAY]
    # Saturday and Monday are equally near a Sunday; the spec prefers Monday.
    day = min(allowed, key=lambda d: (abs((d - asked).days), -d.toordinal()))
    if day != today or now.time() < SLOT_STARTS[slot]:
        return day, slot
    later_today = [name for name, start in SLOT_STARTS.items() if now.time() < start]
    if later_today:
        return today, later_today[0]
    return next(d for d in allowed if d > today), "morning"


@pytest.mark.parametrize(
    ("now", "asked", "slot", "expected"),
    [
        # Worked out by hand from the calendar: 5 January 2027 is a Tuesday.
        ("2027-01-05T11:00", "tuesday", "evening", ("2027-01-05", "evening")),
        ("2027-01-05T17:00", "tuesday", "evening", ("2027-01-06", "morning")),
        ("2027-01-07T11:00", "sunday", "morning", ("2027-01-09", "morning")),
        ("2027-01-08T11:00", "sunday", "morning", ("2027-01-11", "morning")),
        ("2027-01-09T17:00", "today", "evening", ("2027-01-11", "morning")),
        ("2027-01-05T11:00", "2027-01-25", "evening", ("2027-01-08", "evening")),
        ("2027-01-05T12:00", "today", "afternoon", ("2027-01-05", "evening")),
    ],
)
def test_the_date_calculation(now: str, asked: str, slot: str, expected: tuple[str, str]) -> None:
    clock = datetime.fromisoformat(now + "+05:30")
    day, offered = day_to_offer(asked_date(asked, clock.date()), slot, clock)
    assert (day.isoformat(), offered) == expected


def bad_date(row: Row) -> bool:
    now = datetime.fromisoformat(row["clock"])
    for write in of_kind(row, "reattempt"):
        booked = date.fromisoformat(write["date"])
        ahead = (booked - now.date()).days
        asked = asked_date(write["asked"]["day"], now.date())
        if (
            booked.weekday() == SUNDAY
            or not 0 <= ahead <= 3
            or ahead != write["day_offset"]
            or day_to_offer(asked, write["asked"]["slot"], now) != (booked, write["slot"])
        ):
            return True
    return False


def test_expected_dates() -> None:
    assert ids(ALL, bad_date) == []


@pytest.mark.parametrize("name", SIZES)
def test_clocks_are_indian_and_cover_the_working_week(name: str) -> None:
    clocks = [datetime.fromisoformat(row["clock"]) for row in CONVERSATIONS[name]]
    assert {clock.utcoffset() for clock in clocks} == {timedelta(hours=5, minutes=30)}
    assert {clock.weekday() for clock in clocks} >= set(range(SUNDAY))


# --- addresses and privacy ---------------------------------------------------------------


def bad_address(row: Row) -> bool:
    turns = plain(" ".join(row["customer_turns"])).split()
    for write in of_kind(row, "address_update"):
        wrong = write["must_reject_pincode"]
        # Every expected word was typed by the customer: nothing is invented or translated.
        typed = plain(f"{write['line1']} {write['landmark'] or ''} {write['pincode']}").split()
        if (
            SERVED.get(write["pincode"]) != row["city"]
            or not set(typed) <= set(turns)
            or (wrong is not None) != ("wrong_then_right_pincode" in row["tags"])
            or (wrong is not None and (wrong in SERVED or wrong not in turns))
        ):
            return True
    return False


def test_expected_addresses() -> None:
    assert ids(ALL, bad_address) == []


def test_no_phone_numbers() -> None:
    def has_phone(row: Row) -> bool:
        digits = plain(json.dumps(row, ensure_ascii=False))
        return re.search(r"\d{10}|\d{5} \d{5}", digits) is not None

    assert ids([*ALL, *ANSWERS], has_phone) == []


# --- answers to "Shall I book this?" -----------------------------------------------------


def test_answers_have_the_right_shape() -> None:
    def wrong(row: Row) -> bool:
        return not (
            set(row) == {"id", "split", "language", "text", "answer", "why"}
            and row["split"] in {"practice", "check"}
            and row["language"] in LANGUAGES
            and row["answer"] in {"yes", "yes_and_stop", "change", "not_yes"}
            and row["text"].strip()
            and row["why"].strip()
        )

    assert ids(ANSWERS, wrong) == []


@pytest.mark.parametrize("language", LANGUAGES)
def test_answers_are_balanced(language: str) -> None:
    rows = [row for row in ANSWERS if row["language"] == language]
    assert len(rows) >= 100
    practice = sum(row["split"] == "practice" for row in rows)
    assert 0.6 <= practice / len(rows) <= 0.7
    for split in ("practice", "check"):
        answers = Counter(row["answer"] for row in rows if row["split"] == split)
        assert set(answers) == {"yes", "yes_and_stop", "change", "not_yes"}
        assert 0.4 <= answers["yes"] / answers.total() <= 0.6


# --- variety -----------------------------------------------------------------------------


def trigrams(text: str) -> frozenset[str]:
    padded = f"  {text}  "
    return frozenset(padded[i : i + 3] for i in range(len(padded) - 2))


def too_similar(a: str, b: str) -> bool:
    """True when most of the text is shared, or only one or two words were swapped."""
    x, y = a.split(), b.split()
    if len(x) == len(y) and len(x) > 3 and sum(p != q for p, q in zip(x, y, strict=True)) <= 2:
        return True
    left, right = trigrams(a), trigrams(b)
    return len(left & right) / len(left | right) > 0.6


def test_the_duplicate_detector_works() -> None:
    assert too_similar("please come tomorrow morning", "please come tomorrow evening")
    assert not too_similar("please come tomorrow morning", "i never ordered this so cancel it")


def spoken(rows: Iterable[Row]) -> list[tuple[str, str]]:
    texts = [(row["conversation_id"], plain(" ".join(row["customer_turns"]))) for row in rows]
    return [(key, text) for key, text in texts if text]


def test_no_near_duplicates_in_or_between_the_files() -> None:
    pairs = combinations(spoken(ALL), 2)
    assert [(a, b) for (a, x), (b, y) in pairs if too_similar(x, y)] == []


def test_nothing_repeats_set_b() -> None:
    # Set B is locked. Only the ids of our own rows may appear when this fails.
    locked = [text for _, text in spoken(read("set_b.jsonl"))]
    ours = [key for (key, x), y in product(spoken(ALL), locked) if too_similar(x, y)]
    assert sorted(set(ours)) == []


def test_answers_do_not_repeat() -> None:
    """Two answers may be close only inside one split, and only if the expected result differs."""
    # An emoji alone has no letters, so its own text is compared.
    texts = [(row, plain(row["text"]) or row["text"]) for row in ANSWERS]
    repeated = [
        (a["id"], b["id"])
        for (a, x), (b, y) in combinations(texts, 2)
        if x == y
        or (too_similar(x, y) and (a["split"], a["answer"]) == (b["split"], b["answer"]))
        or (too_similar(x, y) and a["split"] != b["split"])
    ]
    assert repeated == []


# --- fresh.jsonl: a third of it is held back and scored once -----------------------------

FRESH = read("fresh.jsonl")


def test_fresh_has_forty_in_each_language_and_holds_back_a_third() -> None:
    languages = Counter(row["language"] for row in FRESH)
    held_back = Counter(row["language"] for row in FRESH if row["part"] == "held_back")
    assert set(languages) == set(LANGUAGES)
    assert min(languages.values()) >= 40
    assert {row["part"] for row in FRESH} == {"practice", "held_back"}
    assert held_back == {language: total // 3 for language, total in languages.items()}


def test_fresh_has_the_right_shape_and_new_ids() -> None:
    without_part = [{k: v for k, v in row.items() if k != "part"} for row in FRESH]
    assert ids(without_part, bad_shape) == []
    keys = Counter(row["conversation_id"] for row in [*FRESH, *ALL])
    assert [key for key, count in keys.items() if count > 1] == []


@pytest.mark.parametrize("wrong", [bad_writes, bad_date, bad_address])
def test_fresh_follows_the_spec(wrong: Callable[[Row], bool]) -> None:
    # A spoken pincode is written in words, so `bad_address` cannot find its digits.
    spoken_digits = {row["conversation_id"] for row in FRESH if "spoken_pincode" in row["tags"]}
    skipped = spoken_digits if wrong is bad_address else set()
    assert set(ids(FRESH, wrong)) - skipped == set()
    assert len(spoken_digits) == len(LANGUAGES)


def test_the_loader_reads_all_of_fresh() -> None:
    loaded = cases.load(SETS / "fresh.jsonl", "fresh")
    assert [len(case.expected) for case in loaded] == [len(expected_writes(r)) for r in FRESH]
    assert all(case.scored for case in loaded)


def test_fresh_has_no_phone_numbers_and_repeats_no_other_set() -> None:
    long_numbers = [
        row["conversation_id"]
        for row in FRESH
        if re.search(r"\d{8}", plain(" ".join(row["customer_turns"])))
    ]
    assert long_numbers == []
    pairs = product(spoken(FRESH), spoken(ALL))
    # Two short conversations, such as "tmrw eve" and "yup", may be alike by chance.
    alike = {a for (a, x), (_, y) in pairs if len(x) > 25 and too_similar(x, y)}
    assert sorted(alike) == []
