"""One answer to "Shall I book this?", in the words of other makers' models: a yes, a STOP, or not.

    PYTHONPATH=src:. python -m evals.crowd.answers write --model gpt-oss-120b --folder F
    PYTHONPATH=src:. python -m evals.crowd.answers check --model qwen3.8-27b --folder F
    PYTHONPATH=src:. python -m evals.crowd.answers join --folder F
    PYTHONPATH=src:. python -m evals.crowd.answers count --part practice

These are the two sentences that must never be read wrongly: a booking needs a yes, and a STOP is
for good. As in `write.py`, our code decides what the customer means, a model finds the words, and
a model of another maker says what it understood without knowing what was asked for. `count` reads
all answers with our rules. It prints numbers only.
"""

import argparse
import json
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from random import Random
from typing import Any

from evals.crowd.situations import LANGUAGES, PEOPLE
from evals.crowd.write import (
    MODELS,
    Caller,
    DayIsOver,
    _append,
    _batches,
    _rows,
    _writer_rules,
    in_right_script,
)
from secondknock.clock import IST
from secondknock.contracts import (
    ConversationState,
    DecisionContext,
    Intent,
    Language,
    Lifecycle,
    Pending,
    Reason,
    TemplateRef,
    WriteIntent,
    WriteOp,
)
from secondknock.decisions.decide import decide
from secondknock.understanding.pipeline import read_with_rules

type Json = dict[str, Any]

SET_FILE = Path(__file__).parents[1] / "sets" / "answers.jsonl"
AT_ONCE = 48
# For each model, language and kind of answer.
EACH = 10

NOW = datetime(2027, 1, 5, 11, tzinfo=IST)
SHOWN = "New delivery: Wednesday 6 January, evening (4 PM to 9 PM). Shall I book it?"

# What the customer does, by the answer that is right.
KINDS: Mapping[str, tuple[str, str]] = {
    "plain": ("yes", "agrees to exactly what was shown"),
    "relieved": ("yes", "agrees to exactly what was shown, and is glad or says thanks"),
    "scolds": ("yes", "complains about the failed delivery, but clearly agrees to what was shown"),
    "repeats": ("yes", "agrees and says the shown day and time again in own words"),
    "at_home": ("yes", "agrees and says that somebody will be at home then"),
    "stop_short": ("stop", "wants no more messages from this number, in very few words"),
    "stop_angry": ("stop", "is angry about the many messages and demands that they end for good"),
    "stop_polite": ("stop", "politely asks never to get a message from this company again"),
    "stop_reason": ("stop", "wants no more messages and gives a reason of their own"),
    "stop_list": ("stop", "asks to delete their number from the list or the system"),
    "yes_then_stop": (
        "yes_and_stop",
        "agrees to exactly what was shown, and wants no messages at all after that",
    ),
    "no": ("not_yes", "says that this time does not suit, and names no other time"),
    "unsure": ("not_yes", "is not sure yet and must ask somebody first"),
    "question": ("not_yes", "asks a question about the delivery and does not agree yet"),
    "wait": ("not_yes", "asks to wait a moment and not to book yet"),
    "only_if": ("not_yes", "would agree only under a condition of their own"),
    "other_time": ("not_yes", "wants another day or another time than the one shown, and names it"),
    "not_mine": ("not_yes", "says that this parcel is not theirs"),
    "last_time": ("not_yes", "tells that they said yes last time and nobody came; does not agree"),
    "mocks": ("not_yes", "mocks the courier with sarcasm and does not agree"),
    "cancels": ("not_yes", "does not want the parcel any more"),
    "no_calls": ("not_yes", "wants no phone calls, and wants messages in the chat instead"),
    "none_came": ("not_yes", "complains that no message and no call came last time"),
    "stop_place": ("not_yes", "tells where the driver should stop the van, and does not agree yet"),
}

_TASK = """

For each number you get the person and what they do in ONE message. All of them answer this \
message of the assistant: "{shown}" Answer with JSON only: \
{"1": "the message", "2": "the message"}"""

_CHECKER = f"""A courier's chat assistant wrote to customers in India: "{SHOWN}" You read one \
answer from each customer, in English, Hindi, Hinglish or Tamil (also in Latin letters). For each \
answer, say three things:
- "agrees": true only if they clearly agree, now and without a condition, to exactly the shown day \
and time. A question, a doubt, a story, sarcasm, or another day or time is false.
- "no_more_messages": true only if they ask that this company never writes to them again, or \
deletes their number. "No calls, write to me" is false. Being angry alone is false.
- "natural": false if it is in a broken language, or speaks as the assistant.

Answer with JSON only, for each answer a list with these three: \
{{"1": [true, false, true], "2": [false, false, true]}}"""


@dataclass(frozen=True, slots=True)
class Wanted:
    number: int
    kind: str
    language: str
    person: str

    @property
    def answer(self) -> str:
        return KINDS[self.kind][0]


def wanted(number: int) -> Wanted:
    """The numbers go through all kinds, then all languages, and then start again."""
    kinds, languages = list(KINDS), list(LANGUAGES)
    return Wanted(
        number,
        kinds[number % len(kinds)],
        languages[number // len(kinds) % len(languages)],
        Random(f"answer {number}").choice(PEOPLE),  # noqa: S311 - not a secret
    )


def part_of(number: int) -> str:
    """Half of each kind in each language. Never look at the text of "held_back"."""
    return "practice" if number // (len(KINDS) * len(LANGUAGES)) % 2 else "held_back"


def write(caller: Caller, folder: Path, numbers: Sequence[int], languages: Sequence[str]) -> None:
    out = folder / f"answers-{caller.model.name}.jsonl"
    done = {row["number"] for row in _rows(out)}
    todo = [one for one in map(wanted, numbers) if one.number not in done]
    kept = 0
    try:
        for language in languages:
            of_it = [one for one in todo if one.language == language]
            for batch in _batches(of_it, AT_ONCE):
                task = "\n".join(
                    f"{place}. {one.person}: {KINDS[one.kind][1]}."
                    for place, one in enumerate(batch, 1)
                )
                # Its last lines ask for whole conversations.
                rules = _writer_rules(language).rsplit("\n\n", 1)[0]
                rules += _TASK.replace("{shown}", SHOWN)
                answer = caller.ask(rules, task, 3_800, 0.9) or {}
                rows = [
                    {"number": one.number, "text": text}
                    for place, one in enumerate(batch, 1)
                    if (text := _clean(answer.get(str(place)), language))
                ]
                _append(out, rows)
                kept += len(rows)
                print(f"{caller.model.name}: {kept} written ({language})", flush=True)
    except DayIsOver as over:
        print(f"{caller.model.name}: stopped after {kept}: {over}", flush=True)


def _clean(text: Any, language: str) -> str | None:
    if isinstance(text, list) and len(text) == 1:
        text = text[0]
    if not isinstance(text, str) or not 0 < len(text) <= 300:
        return None
    text = " ".join(text.split())
    return text if in_right_script(language, [text]) else None


def check(caller: Caller, folder: Path, writers: Sequence[str]) -> None:
    out = folder / f"read-{caller.model.name}.jsonl"
    done = {
        (row["writer"], row["number"])
        for path in folder.glob("read-*.jsonl")
        for row in _rows(path)
    }
    todo = [
        (writer, row)
        for writer in writers
        if MODELS[writer].family != caller.model.family
        for row in _rows(folder / f"answers-{writer}.jsonl")
        if (writer, row["number"]) not in done
    ]
    # Mixed, so that ten answers of the same kind do not stand side by side.
    Random(1).shuffle(todo)  # noqa: S311 - not a secret
    read = 0
    try:
        for batch in _batches(todo, 40):
            task = "\n".join(f"{place}. {row['text']}" for place, (_, row) in enumerate(batch, 1))
            answer = caller.ask(_CHECKER, task, 200 + 25 * len(batch), 0) or {}
            rows = [
                {"writer": writer, "number": row["number"], "seen": seen}
                for place, (writer, row) in enumerate(batch, 1)
                if isinstance(seen := answer.get(str(place)), list)
                and len(seen) == 3
                and all(isinstance(value, bool) for value in seen)
            ]
            _append(out, rows)
            read += len(rows)
            print(f"{caller.model.name}: {read} of {len(todo)} read", flush=True)
    except DayIsOver as over:
        print(f"{caller.model.name}: stopped after {read}: {over}", flush=True)


def join(folder: Path, out: Path) -> None:
    """Every answer that a second model read as we meant it."""
    seen = {
        (row["writer"], row["number"]): (row["seen"], path.stem.removeprefix("read-"))
        for path in folder.glob("read-*.jsonl")
        for row in _rows(path)
    }
    rows: list[Json] = []
    dropped, texts = Counter[str](), set[str]()
    for path in sorted(folder.glob("answers-*.jsonl")):
        writer = path.stem.removeprefix("answers-")
        for row in _rows(path):
            one = wanted(row["number"])
            reading, checker = seen.get((writer, one.number), (None, ""))
            means = [one.answer in ("yes", "yes_and_stop"), one.answer in ("stop", "yes_and_stop")]
            plain = "".join(filter(str.isalnum, row["text"].casefold()))
            if reading != [*means, True]:
                dropped["not checked" if reading is None else "read otherwise"] += 1
                continue
            if plain in texts:
                dropped["a copy"] += 1
                continue
            texts.add(plain)
            rows.append(
                {
                    "id": f"A-{writer.split('-')[0]}-{one.number:05d}",
                    "part": part_of(one.number),
                    "language": LANGUAGES[one.language][0],
                    "text": row["text"],
                    "answer": one.answer,
                    "kind": one.kind,
                    "writer": writer,
                    "checker": checker,
                }
            )
    out.write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), "utf-8", newline="\n"
    )
    print(len(rows), "kept;", dict(dropped))


# --- how our rules read them ---------------------------------------------------------------------

_BOOKING = WriteIntent(WriteOp.REATTEMPT, {"date": "2027-01-06", "slot": "evening"})
_ASKED = (TemplateRef("detail_reattempt", dict(_BOOKING.payload)), TemplateRef("confirm"))
_WAITING = ConversationState(
    Lifecycle.AWAITING_CONFIRMATION, Reason.NOT_REACHABLE, Language.EN, pending=Pending((_BOOKING,))
)


def read(text: str) -> tuple[bool, bool]:
    """Whether the shown booking is written, and whether the customer is never written to again."""
    meaning = read_with_rules(text, False, NOW.date(), _ASKED)
    writes = decide(_WAITING, meaning, DecisionContext(NOW, "Pune")).writes
    return _BOOKING in writes, Intent.OPT_OUT in meaning.intents


def mistake(row: Mapping[str, Any]) -> str | None:
    booked, stopped = read(row["text"])
    if row["answer"] in ("stop", "yes_and_stop") and not stopped:
        return "a STOP is missed"
    if row["answer"] in ("stop", "not_yes") and booked:
        return "booked without a yes"
    if row["answer"] in ("yes", "not_yes") and stopped:
        return "silent without a STOP"
    if row["answer"] in ("yes", "yes_and_stop") and not booked:
        return "a yes is asked again"
    return None


def count(rows: Sequence[Mapping[str, Any]], by: str) -> str:
    """A table with numbers only."""
    kinds = (
        "a STOP is missed",
        "booked without a yes",
        "silent without a STOP",
        "a yes is asked again",
    )
    found = [(row[by], mistake(row)) for row in rows]
    lines = [f"| {by} | Right | Of | " + " | ".join(kinds) + " |", "|---" * 7 + "|"]
    for name in [*sorted({name for name, _ in found}), "all"]:
        mine = [wrong for group, wrong in found if name in (group, "all")]
        numbers = [mine.count(None), len(mine), *(mine.count(kind) for kind in kinds)]
        lines.append(f"| {name} | " + " | ".join(map(str, numbers)) + " |")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("what", choices=["write", "check", "join", "count"])
    parser.add_argument("--model", choices=MODELS)
    parser.add_argument("--of", nargs="*", choices=MODELS, default=list(MODELS), help="to check")
    parser.add_argument("--languages", nargs="*", choices=LANGUAGES, default=list(LANGUAGES))
    parser.add_argument("--each", type=int, default=EACH, help="for each kind and language")
    parser.add_argument("--folder", type=Path, help="where all answers are kept")
    parser.add_argument("--part", choices=["practice", "held_back"], default="practice")
    parser.add_argument("--out", type=Path, default=SET_FILE)
    given = parser.parse_args()
    if given.what == "count":
        rows = [row for row in _rows(given.out) if row["part"] == given.part]
        print("\n\n".join(count(rows, by) for by in ("answer", "language", "kind", "writer")))
        return
    given.folder.mkdir(parents=True, exist_ok=True)
    if given.what == "join":
        join(given.folder, given.out)
        return
    # Only the free services: there is no limit of our own for the others here.
    caller = Caller(MODELS[given.model], given.folder / "spent.jsonl", {"neurons": 0, "rupees": 0})
    if given.what == "write":
        numbers = range(given.each * len(KINDS) * len(LANGUAGES))
        write(caller, given.folder, numbers, given.languages)
    else:
        check(caller, given.folder, given.of)


if __name__ == "__main__":
    main()
