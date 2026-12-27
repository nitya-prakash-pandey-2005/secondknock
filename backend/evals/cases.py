"""Reads Sets A, B, C and D into one shape. The expected answers come only from these files.

Set A is the client's. It is confidential: never print a row of it, or a field that a customer
typed.
"""

import hashlib
import json
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from secondknock.clock import IST

SET_B_FILE = Path(__file__).parent / "sets" / "set_b.jsonl"
SET_C_FILE = Path(__file__).parent / "sets" / "crowd.jsonl"
SET_D_FILE = Path(__file__).parent / "sets" / "set_d.jsonl"
# Set A has no dates. Section 12 of the design fixes its clock to a day from Monday to
# Thursday, so that "tomorrow" and "the day after" are never a Sunday.
SET_A_CLOCK = datetime(2026, 12, 21, 10, tzinfo=IST)

type Fields = Mapping[str, str]


@dataclass(frozen=True, slots=True)
class Write:
    """One courier action, under the name that the sets use for it."""

    action: str
    fields: Fields = field(default_factory=dict, repr=False)


@dataclass(frozen=True, slots=True)
class Case:
    set_name: str
    language: str
    outcome: str
    reason: str
    city: str
    brand: str
    clock: datetime
    turns: tuple[str, ...] = field(repr=False)
    expected: tuple[Write, ...] = field(repr=False)
    tags: tuple[str, ...] = ()
    # A person must have the conversation at the end.
    ends_with_person: bool = False
    # This pincode must not even be sent to the courier.
    wrong_pincode: str | None = field(default=None, repr=False)

    @property
    def key(self) -> str:
        """The same for two conversations that differ only in their number."""
        parts = [self.reason, self.clock.isoformat(), *self.turns]
        return hashlib.sha256("\0".join(parts).encode()).hexdigest()

    @property
    def scored(self) -> bool:
        """A customer who never writes gets a reminder from a timer, and conversations of the
        evaluation API have no timers. Counting them as right would be a free point."""
        return bool(self.turns)


def load(path: Path, set_name: str, part: str | None = None) -> list[Case]:
    """Sets C and D have two parts: "practice" and "held_back"."""
    rows = [json.loads(line) for line in path.read_text("utf-8").splitlines() if line.strip()]
    return [_case(row, set_name) for row in rows if part is None or row["part"] == part]


def _case(row: Mapping[str, Any], set_name: str) -> Case:
    clock = datetime.fromisoformat(row["clock"]) if "clock" in row else SET_A_CLOCK
    gold = row["gold"]
    writes = [_write(entry, clock.date()) for entry in gold.get("writes", [gold])]
    return Case(
        set_name=set_name,
        language=row["language"],
        outcome=gold["action"],
        reason=row["reason_code"],
        city=row["city"],
        brand=row["brand"],
        clock=clock,
        turns=tuple(row["customer_turns"]),
        expected=tuple(write for write in writes if write),
        tags=(
            *row.get("tags", ()),
            *([f"written by {row['writer']}"] if "writer" in row else []),
        ),
        ends_with_person="hand to a human" in gold.get("expected_behaviour", ""),
        wrong_pincode=gold.get("must_reject_pincode"),
    )


def _write(gold: Mapping[str, Any], today: date) -> Write | None:
    action = gold["action"]
    match action:
        case "address_update":
            names = ("line1", "landmark", "pincode")
            return Write(action, {name: gold[name] or "" for name in names})
        case "reattempt":
            day = today + timedelta(days=gold["day_offset"])
            if "date" in gold and gold["date"] != day.isoformat():
                raise ValueError("a date and its day_offset disagree")
            return Write(action, {"date": day.isoformat(), "slot": gold["slot"]})
        case "prepaid" | "rto" | "opt_out":
            return Write(action)
        case "no_reply" | "no_promise" | "close_politely" | "redirect" | "no_write" | "handover":
            return None
    raise ValueError(f"unknown action {action}")


def sample(cases: Sequence[Case], size: int | None, seed: int) -> list[Case]:
    """A repeatable part of a set, with languages and outcomes mixed as in the whole.

    Any beginning of the result is mixed in the same way. So if a run ends early, because the
    LLM budget is used up, what it did play is still a fair sample.
    """
    groups: dict[tuple[str, str], list[Case]] = defaultdict(list)
    for case in sorted(cases, key=lambda c: _shuffle(seed, c.key)):
        groups[case.language, case.outcome].append(case)
    # Each case gets a place from 0 to 1 inside its group. Sorting by it mixes the groups.
    placed = [
        ((place + _share(seed, *name)) / len(group), number, case)
        for number, (name, group) in enumerate(sorted(groups.items()))
        for place, case in enumerate(group)
    ]
    mixed = [case for _, _, case in sorted(placed, key=lambda entry: entry[:2])]
    return mixed if size is None else mixed[:size]


def _shuffle(seed: int, *parts: str) -> str:
    return hashlib.sha256("\0".join([str(seed), *parts]).encode()).hexdigest()


def _share(seed: int, *parts: str) -> float:
    return int(_shuffle(seed, *parts)[:12], 16) / 16**12


def count_by(cases: Iterable[Case], name: str) -> Counter[str]:
    return Counter(getattr(case, name) for case in cases)
