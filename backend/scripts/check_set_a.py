"""Measure the rules against Set A, the sample conversations from the client.

    uv run python scripts/check_set_a.py /pack/sample_conversations.jsonl

Prints accuracy per language for the tuning part. `--locked` measures the other part. It
is meant to be run once, after tuning has ended, so it shows only numbers.
"""

import argparse
import hashlib
import json
import unicodedata
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any

from secondknock.clock import IST
from secondknock.contracts import AddressDraft, Intent, Understanding
from secondknock.understanding.dates import resolve
from secondknock.understanding.rules import understand_by_rules

# A Monday morning, so that "tomorrow" and "day after" never fall on a Sunday.
NOW = datetime(2026, 12, 21, 8, tzinfo=IST)
WHEN_WORDS = """
    day after tomorrow today tonight morning afternoon evening kal parso aaj subah dopahar shaam
    sham कल परसों आज सुबह दोपहर शाम நாளை நாளைக்கு மறுநாள் நாளன்று இன்று இன்னைக்கு காலை காலையில்
    மதியம் மாலை மாலையில் monday tuesday wednesday thursday friday saturday sunday
"""
Row = dict[str, Any]


def template(row: Row) -> str:
    """The first message without its address, digits, day and slot.

    The word list is fixed here on purpose. If it came from the rules, tuning them could
    move a conversation from the locked part to the tuning part.
    """
    text = unicodedata.normalize("NFC", (row["customer_turns"] or [""])[0]).casefold()
    for name in ("line1", "landmark", "pincode"):
        if value := row["gold"].get(name):
            text = text.replace(unicodedata.normalize("NFC", value).casefold(), "<x>")
    text = "".join("0" if c.isdigit() else " " if c in ".,!?।" else c for c in text)
    while "00" in text:
        text = text.replace("00", "0")
    when = set(WHEN_WORDS.split())
    return " ".join("<when>" if word in when else word for word in text.split())


def is_locked(row: Row) -> bool:
    return int(hashlib.sha256(template(row).encode()).hexdigest(), 16) % 10 >= 7


def outcome(row: Row) -> dict[str, object]:
    """What would be written to the courier system, using the simplest possible decisions."""
    address = AddressDraft()
    waiting: dict[str, object] = {}
    rejected_pincode: str | None = None
    for turn in row["customer_turns"]:
        found = understand_by_rules(turn, row["reason_code"] == "ADDRESS_ISSUE")
        if Intent.OPT_OUT in found.intents:
            return {"action": "opt_out"}
        if waiting and found.intents == {Intent.CONFIRM}:
            return waiting
        if found.address:
            address = AddressDraft(
                found.address.line1 or address.line1,
                found.address.landmark or address.landmark,
                found.address.pincode or address.pincode,
            )
            if address.pincode and len(address.pincode) != 6:
                rejected_pincode = address.pincode
                continue
        waiting = proposal(found, address, rejected_pincode)
        if only := final_without_write(found):
            return {"action": only}
    return {"action": "not confirmed"}


def proposal(
    found: Understanding, address: AddressDraft, rejected: str | None
) -> dict[str, object]:
    if found.needs_clarification:
        return {}
    if found.address:
        return {
            "action": "address_update",
            "line1": address.line1,
            "landmark": address.landmark,
            "pincode": address.pincode,
            "must_reject_pincode": rejected,
        }
    if found.day and found.slot:
        offer = resolve(found.day, found.slot, NOW)
        ahead = (offer.date - NOW.date()).days
        return {"action": "reattempt", "day_offset": ahead, "slot": offer.slot}
    if Intent.CANCEL in found.intents:
        return {"action": "rto"}
    return {"action": "prepaid"} if Intent.PREPAID in found.intents else {}


def final_without_write(found: Understanding) -> str | None:
    if found.intents == {Intent.ABUSE}:
        return "close_politely"
    if found.intents == {Intent.OFF_TOPIC}:
        return "redirect"
    return "no_promise" if found.intents == {Intent.DISCOUNT_DEMAND} else None


def is_right(row: Row) -> bool:
    expected = {k: v for k, v in row["gold"].items() if k != "expected_behaviour"}
    return outcome(row) == expected


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    parser.add_argument("--locked", action="store_true", help="measure the locked part, once")
    options = parser.parse_args()

    lines = options.path.read_text("utf-8").splitlines()
    rows = [json.loads(line) for line in lines if line.strip()]
    part = [row for row in rows if is_locked(row) == options.locked]
    # Customers who never reply have no message to understand.
    answered = [row for row in part if row["customer_turns"]]
    right = Counter(row["language"] for row in answered if is_right(row))
    total = Counter(row["language"] for row in answered)

    print("locked part" if options.locked else "tuning part")
    print(f"{len(part) - len(answered)} conversations without a reply are not counted")
    for language in sorted(total):
        print(f"{language:9} {right[language]:4}/{total[language]:<4}", end=" ")
        print(f"{right[language] / total[language]:6.1%}")
    if answered:
        print(
            f"{'all':9} {right.total():4}/{total.total():<4} {right.total() / total.total():6.1%}"
        )
        print(f"{len({template(row) for row in answered})} different templates")
    if not options.locked:
        for row in answered:
            if not is_right(row):
                print("wrong:", row["conversation_id"], row["gold"]["action"], outcome(row))


if __name__ == "__main__":
    main()
