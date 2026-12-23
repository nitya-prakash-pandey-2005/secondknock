"""Checks on the exam itself: is Set B complete, varied and correct against the spec?

Nothing here imports the understanding code. The date rules are written out again from
section 6.6 of the design, so a mistake in the product cannot hide a mistake in the exam.
"""

import hashlib
import json
import re
import unicodedata
from collections import Counter
from datetime import date, datetime, time, timedelta
from itertools import combinations
from pathlib import Path
from typing import Any

import pytest

SETS = Path(__file__).resolve().parents[2] / "evals" / "sets"
SET_B = SETS / "set_b.jsonl"
README = SETS / "README.md"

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
LANGUAGES = {"en", "hi", "hinglish", "ta"}
SERVED = {
    "560038",
    "400021",
    "500032",
    "411021",
    "110016",
    "226010",
    "800012",
    "600020",
    "641012",
}
TAGS_NEEDING_30 = {
    "typo",
    "several_facts",
    "change_of_mind",
    "sunday",
    "past_kal",
    "wrong_then_right_pincode",
    "injection",
    "discount_pressure",
    "mixed_script",
}
WRITES = ("address_update", "prepaid", "reattempt", "rto", "opt_out")
NO_WRITES = {"no_reply", "no_promise", "close_politely", "redirect", "no_write", "handover"}
GOLD_FIELDS = {
    "address_update": {"action", "line1", "landmark", "pincode", "must_reject_pincode"},
    "reattempt": {"action", "day_offset", "slot", "date", "asked"},
}

SUNDAY = 6
WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
DAYS_AHEAD = {"today": 0, "tomorrow": 1, "day_after": 2, "three_days": 3}
SLOT_STARTS = {"morning": time(9), "afternoon": time(12), "evening": time(16)}

ROWS: list[Row] = [json.loads(line) for line in SET_B.read_text("utf-8").splitlines()]


def expected_writes(row: Row) -> list[Row]:
    """Every courier action the conversation should cause, in order."""
    gold: Row = row["gold"]
    if "writes" in gold:
        return list(gold["writes"])
    return [gold] if gold["action"] in WRITES else []


def reattempts() -> list[Any]:
    return [
        pytest.param(row, write, id=row["conversation_id"])
        for row in ROWS
        for write in expected_writes(row)
        if write["action"] == "reattempt"
    ]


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


# --- shape -----------------------------------------------------------------------------


def test_size_and_language_balance() -> None:
    assert len(ROWS) == 300
    assert Counter(row["language"] for row in ROWS) == dict.fromkeys(LANGUAGES, 75)


def test_ids_are_unique() -> None:
    assert len({row["conversation_id"] for row in ROWS}) == len(ROWS)


def test_every_hard_case_has_at_least_30_conversations() -> None:
    counts = Counter(tag for row in ROWS for tag in set(row["tags"]))
    assert {tag: counts[tag] for tag in TAGS_NEEDING_30 if counts[tag] < 30} == {}


@pytest.mark.parametrize("row", ROWS, ids=lambda row: row["conversation_id"])
def test_schema(row: Row) -> None:
    assert set(row) == FIELDS
    assert row["reason_code"] in REASONS
    assert row["city"]
    assert row["brand"]
    assert row["tags"]
    assert row["why"].strip()
    assert all(isinstance(turn, str) for turn in row["customer_turns"])
    gold = row["gold"]
    assert gold["action"] in {*WRITES, *NO_WRITES}
    if gold["action"] in NO_WRITES:
        assert gold["expected_behaviour"]
        assert "writes" not in gold
    for write in expected_writes(row):
        assert write["action"] in WRITES
        assert set(write) - {"writes"} >= GOLD_FIELDS.get(write["action"], {"action"})


@pytest.mark.parametrize("row", ROWS, ids=lambda row: row["conversation_id"])
def test_expected_writes_follow_the_confirmation_rules(row: Row) -> None:
    gold, turns, writes = row["gold"], row["customer_turns"], expected_writes(row)
    assert (gold["action"] == "no_reply") == (turns == [])
    if "writes" in gold:
        assert len(writes) > 1
        assert {k: v for k, v in gold.items() if k != "writes"} == writes[-1]
    # A request and its yes are two messages, so one message can cause only an opt-out.
    if any(write["action"] != "opt_out" for write in writes):
        assert len(turns) >= 2
    if "change_after_booking" not in row["tags"]:
        order = [WRITES.index(write["action"]) for write in writes]
        assert order == sorted(set(order))


# --- clocks and dates ------------------------------------------------------------------


def test_clocks_are_indian_and_cover_the_week() -> None:
    clocks = [datetime.fromisoformat(row["clock"]) for row in ROWS]
    assert {clock.utcoffset() for clock in clocks} == {timedelta(hours=5, minutes=30)}
    assert {clock.weekday() for clock in clocks} == set(range(7))
    # Here the UTC date is still yesterday, or tomorrow is minutes away.
    assert sum(c.time() < time(5, 30) or c.time() >= time(23, 30) for c in clocks) >= 5


def asked_date(day: str, today: date) -> date:
    if day in DAYS_AHEAD:
        return today + timedelta(days=DAYS_AHEAD[day])
    if day in WEEKDAYS:
        ahead = (WEEKDAYS.index(day) - today.weekday()) % 7
        assert ahead, "today's own weekday name could mean today or next week"
        return today + timedelta(days=ahead)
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
        # Worked out by hand from the calendar: 24 December 2026 is a Thursday.
        ("2026-12-24T11:00", "sunday", "morning", ("2026-12-26", "morning")),
        ("2026-12-25T11:00", "day_after", "evening", ("2026-12-28", "evening")),
        ("2026-12-26T23:59", "tomorrow", "morning", ("2026-12-28", "morning")),
        ("2026-12-27T00:01", "today", "morning", ("2026-12-28", "morning")),
        ("2026-12-28T11:00", "2027-01-20", "evening", ("2026-12-31", "evening")),
        ("2026-12-28T10:00", "today", "morning", ("2026-12-28", "afternoon")),
        ("2026-12-28T17:00", "today", "evening", ("2026-12-29", "morning")),
    ],
)
def test_the_date_calculation(now: str, asked: str, slot: str, expected: tuple[str, str]) -> None:
    clock = datetime.fromisoformat(now + "+05:30")
    day, offered = day_to_offer(asked_date(asked, clock.date()), slot, clock)
    assert (day.isoformat(), offered) == expected


@pytest.mark.parametrize(("row", "write"), reattempts())
def test_expected_dates(row: Row, write: Row) -> None:
    now = datetime.fromisoformat(row["clock"])
    booked = date.fromisoformat(write["date"])
    assert booked.weekday() != SUNDAY
    assert 0 <= (booked - now.date()).days <= 3
    assert (booked - now.date()).days == write["day_offset"]
    asked = asked_date(write["asked"]["day"], now.date())
    assert day_to_offer(asked, write["asked"]["slot"], now) == (booked, write["slot"])


# --- addresses and privacy -------------------------------------------------------------


@pytest.mark.parametrize(
    "row",
    [row for row in ROWS if any(w["action"] == "address_update" for w in expected_writes(row))],
    ids=lambda row: row["conversation_id"],
)
def test_expected_addresses(row: Row) -> None:
    said = plain(" ".join(row["customer_turns"]))
    address = next(w for w in expected_writes(row) if w["action"] == "address_update")
    assert address["pincode"] in SERVED
    assert address["pincode"] in said
    wrong = address["must_reject_pincode"]
    assert (wrong is not None) == ("wrong_then_right_pincode" in row["tags"])
    if wrong is not None:
        assert wrong not in SERVED
        assert wrong in said.split()
    # Every expected word was typed by the customer: nothing is invented or translated.
    words = plain(address["line1"] + " " + address["landmark"]).split()
    assert [word for word in words if word not in said] == []


def test_no_phone_numbers() -> None:
    assert re.findall(r"(?<!\d)\d{10}(?!\d)", SET_B.read_text("utf-8")) == []


# --- variety ---------------------------------------------------------------------------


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


def test_no_near_duplicates() -> None:
    texts = {r["conversation_id"]: plain(" ".join(r["customer_turns"])) for r in ROWS}
    spoken = [(key, text) for key, text in texts.items() if text]
    assert [(a, b) for (a, x), (b, y) in combinations(spoken, 2) if too_similar(x, y)] == []


# --- lock ------------------------------------------------------------------------------


def test_the_file_is_the_one_that_was_locked() -> None:
    recorded = re.search(r"SHA-256: `([0-9a-f]{64})`", README.read_text("utf-8"))
    assert recorded, "README.md must record the hash"
    assert hashlib.sha256(SET_B.read_bytes()).hexdigest() == recorded.group(1)
