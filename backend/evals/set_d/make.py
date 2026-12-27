"""Makes Set D: python -m evals.set_d.make

The seed is fixed, so it always writes the same file. It uses no model and no network.
"""

import json
from collections import Counter
from pathlib import Path
from typing import Any

from evals.set_d.parts import PRACTICE
from evals.set_d.say import talk
from evals.set_d.situations import Situation, situation

SET_FILE = Path(__file__).parents[1] / "sets" / "set_d.jsonl"
SIZE = 4_400


def row(one: Situation) -> dict[str, Any]:
    turns, gold = talk(one)
    is_roman = one.language == "roman_tamil"
    return {
        "conversation_id": f"D-{one.number:05d}",
        # Nobody reads the text of "held_back". See sets/README.md.
        "part": one.part,
        "reason_code": one.reason,
        "language": "ta" if is_roman else one.language,
        "city": one.city,
        "brand": one.brand,
        "customer_turns": turns,
        "gold": gold,
        "clock": one.clock.isoformat(),
        "tags": [one.kind, one.manner, *(["roman_tamil"] if is_roman else [])],
    }


def rows(size: int = SIZE) -> list[dict[str, Any]]:
    """Conversations with new words only. One that repeats another is left out."""
    made: list[dict[str, Any]] = []
    seen: set[tuple[str, ...]] = set()
    number = 0
    while len(made) < size:
        number += 1
        new = row(situation(number))
        words = tuple(" ".join(turn.casefold().split()) for turn in new["customer_turns"])
        if words not in seen:
            seen.add(words)
            made.append(new)
    return made


def main() -> None:
    made = rows()
    text = "".join(json.dumps(one, ensure_ascii=False) + "\n" for one in made)
    SET_FILE.write_text(text, "utf-8", newline="\n")
    parts = Counter(one["part"] for one in made)
    print(
        f"{len(made)} conversations, {parts[PRACTICE]} for practice, {len(text.encode()):,} bytes"
    )


if __name__ == "__main__":
    main()
