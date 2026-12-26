"""Lets language models write the messages for the situations, and others check them.

    PYTHONPATH=src:. python -m evals.crowd.write write --model gemma-4-26b --count 1000 --folder F
    PYTHONPATH=src:. python -m evals.crowd.write check --model gpt-oss-120b --folder F
    PYTHONPATH=src:. python -m evals.crowd.write join --folder F

It only sends invented situations. A key comes from the environment. Every answer is kept in
`--folder`, so a run can stop at the daily limit of a service and go on the next day.

The checker belongs to another family of models than the writer. It never sees the situation:
it reads only the messages, and says what the customer agreed to. A conversation counts only if
that is what the situation asked for.
"""

import argparse
import json
import os
import time
import urllib.error
import urllib.request
from collections import Counter
from collections.abc import Iterator, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, datetime
from itertools import zip_longest
from pathlib import Path
from typing import Any

from evals.crowd.situations import LANGUAGES, Situation, situation

type Json = dict[str, Any]

SET_FILE = Path(__file__).parents[1] / "sets" / "crowd.jsonl"
WRITE_AT_ONCE = 20


@dataclass(frozen=True, slots=True)
class Model:
    name: str
    family: str
    url: str
    model: str
    key: str
    more: Mapping[str, Any]
    calls_a_minute: float
    # For a million tokens in and out. Cloudflare counts in "neurons", Sarvam takes rupees.
    price: tuple[float, float] = (0, 0)
    unit: str = ""
    key_header: str = "Authorization"
    # How many chats it reads in one request. A service with a low limit for a minute gets fewer.
    checks_at_once: int = 32


_GROQ = "https://api.groq.com/openai/v1/chat/completions"
_CLOUDFLARE = "https://api.cloudflare.com/client/v4/accounts/{account}/ai/v1/chat/completions"
_JSON: Json = {"response_format": {"type": "json_object"}}
MODELS = {
    model.name: model
    for model in (
        Model("gpt-oss-120b", "openai", _GROQ, "openai/gpt-oss-120b", "GROQ_API_KEY",
              _JSON | {"reasoning_effort": "low"}, 1.6),
        Model("gpt-oss-20b", "openai", _GROQ, "openai/gpt-oss-20b", "GROQ_API_KEY",
              _JSON | {"reasoning_effort": "low"}, 1.6),
        Model("gpt-oss-safeguard-20b", "openai", _GROQ, "openai/gpt-oss-safeguard-20b",
              "GROQ_API_KEY", _JSON | {"reasoning_effort": "low"}, 0.9, checks_at_once=7),
        Model("qwen3.8-27b", "qwen", _GROQ, "qwen/qwen3.8-27b", "GROQ_API_KEY",
              _JSON | {"reasoning_effort": "none"}, 1.6),
        Model("gemma-4-26b", "google", _CLOUDFLARE, "@cf/google/gemma-4-26b-a4b-it",
              "CLOUDFLARE_AUTH_TOKEN",
              _JSON | {"chat_template_kwargs": {"enable_thinking": False}}, 30, (9_091, 27_273),
              "neurons"),
        Model("sarvam-105b", "sarvam", "https://api.sarvam.ai/v1/chat/completions", "sarvam-105b",
              "SARVAM_API_KEY", {"reasoning_effort": None}, 20, (10, 25), "rupees",
              "api-subscription-key"),
    )
}  # fmt: skip


# --- what the models are asked ----------------------------------------------------------------

_WRITER = """You write realistic chat messages of customers in India. A parcel could not be \
delivered, and a courier's chat assistant writes to them on WhatsApp. For each numbered \
conversation you get who the customer is, and what happens before each message. Write exactly \
the messages that are listed: what this customer types at that moment. The assistant's own words \
are never part of your answer.

Rules:
- Every message is in this language and script: {language}. Sound like that person: real \
spelling, real slang, real short forms. Never sound like a translation. This is how such chats \
look, do not copy them: {style}
- Each message does what is listed for it. Never add another day, time, address or wish.
- Days: say them as people do in this language, for example {days}.
- Text in double quotes must appear letter by letter, in one piece, without the quotes.
- Never write what the assistant says. No names of people, no phone numbers.
- Every message must be different from the others. Do not start them all in the same way.

Answer with JSON only: {"1": ["first message", "second message"], "2": [...]}"""

_CHECKER = """You read chats between customers in India and a courier's assistant. A parcel \
could not be delivered. You see only what the customers wrote, in English, Hindi, Hinglish or \
Tamil (also in Latin letters), and in brackets what the assistant did before each message.

For each numbered chat, say what the customer wants at the end. Fill in:
- "want": one of "delivery" (a new delivery day), "address" (a corrected address), "online" (pay \
online), "return" (send it back), "stop" (no more messages), "insult" (only insults), \
"other_topic" (nothing about the parcel), "money" (a discount, refund or free delivery), \
"person" (a real person).
- "date": only for "delivery", else null: the date they want, as YYYY-MM-DD. Work it out from \
the date of the chat. "kal" is tomorrow, "parso" is the day after tomorrow. If they accept \
another day that the assistant offered, that day.
- "slot": only for "delivery", else null: "morning" (before 12:00), "afternoon" (12:00 to 16:00) \
or "evening" (after 16:00).
- "yes": true if their last message clearly agrees with what the assistant asked, else false.
- "early_yes": true if an earlier message already agrees to a booking that is not the last one \
or that they only wanted to think about, else false.
- "natural": false if a message is in the wrong language, is broken, or speaks as the assistant.

Answer with JSON only. For each chat a list with these six, in this order: \
{"1": ["delivery", "2027-01-05", "evening", true, false, true], \
"2": ["return", null, null, true, false, true]}"""


# Only the tone. None of them names what a step may ask for.
_STYLES = {
    "en": '"sry was in a mtg", "ya thats fine", "Pls dont ring the bell, baby is sleeping"',
    "hinglish": '"arre yaar main ghar pe hi tha", "thik h bhej do", "koi baat nhi bhaiya"',
    "hi": '"अरे भैया मैं तो घर पर ही था", "ठीक है भेज दो", "कोई बात नहीं"',
    "ta": '"நான் வீட்லதான் இருந்தேன்", "சரி அனுப்புங்க", "பரவாயில்ல விடுங்க"',
    "roman_tamil": '"naan veetla dhan irundhen", "seri anuppunga", "paravala vidunga"',
}


_DAYS = {
    "en": "tomorrow, tmrw, day after tomorrow, Monday",
    "hinglish": "kal, parso, somwar, Monday ko",
    "hi": "कल, परसों, सोमवार को",
    "ta": "நாளைக்கு, நாளை மறுநாள், திங்கட்கிழமை",
    "roman_tamil": "naalaiki, naalai marunaal, Monday",
}


def _writer_rules(language: str) -> str:
    # The text has braces of its own, for JSON.
    return (
        _WRITER.replace("{language}", LANGUAGES[language][1])
        .replace("{style}", _STYLES[language])
        .replace("{days}", _DAYS[language])
    )


def _for_writer(batch: Sequence[Situation]) -> str:
    return "\n\n".join(
        f"{place}. The customer: {one.person}. Messages to write: {len(one.steps)}.\n"
        + "\n".join(
            f"   message {step}, after {before[0].lower()}{before[1:].rstrip('.?')}: "
            f"the customer {writes}."
            for step, (before, writes) in enumerate(one.steps, 1)
        )
        for place, one in enumerate(batch, 1)
    )


def _for_checker(batch: Sequence[tuple[Situation, Sequence[str]]]) -> str:
    return "\n\n".join(
        f"{place}. Written on {one.clock:%A %d %B %Y at %H:%M}\n"
        + "\n".join(
            f"   [{before}] Customer: {words}"
            for (before, _), words in zip(one.steps, turns, strict=True)
        )
        for place, (one, turns) in enumerate(batch, 1)
    )


# --- calls --------------------------------------------------------------------------------------


class DayIsOver(Exception):
    """The service gives no more (useful) answers today, or our own limit is reached."""


@dataclass
class Caller:
    model: Model
    spent_file: Path
    # For each unit. Neurons count for a day, as the free amount does. Rupees count for good.
    most: Mapping[str, float]
    _next: float = 0

    def ask(self, system: str, user: str, most_tokens: int, temperature: float) -> Json | None:
        model = self.model
        body = json.dumps(
            {
                "model": model.model,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                "max_tokens": most_tokens,
                "temperature": temperature,
                **model.more,
            }
        ).encode()
        url = model.url.format(account=os.environ.get("CLOUDFLARE_ACCOUNT_ID", ""))
        prefix = "Bearer " if model.key_header == "Authorization" else ""
        headers = {
            "Content-Type": "application/json",
            "User-Agent": "evaluation-script",
            model.key_header: prefix + os.environ[model.key],
        }
        for attempt in range(6):
            self._wait()
            request = urllib.request.Request(url, body, headers)  # noqa: S310 - fixed https
            try:
                # The address comes from our own list of models, which holds only https addresses.
                # nosemgrep
                with urllib.request.urlopen(request, timeout=120) as reply:  # noqa: S310
                    answer = json.loads(reply.read())
            except urllib.error.HTTPError as error:
                text = error.read().decode(errors="replace")
                if error.code == 429 and ("per day" in text.lower() or "daily" in text.lower()):
                    raise DayIsOver(text[:200]) from None
                if error.code in (401, 402, 403, 404, 410):  # 410: the model was taken away
                    raise DayIsOver(f"{error.code} {text[:200]}") from None
                time.sleep(float(error.headers.get("Retry-After") or 5 * (attempt + 1)))
                continue
            except (OSError, ValueError):
                time.sleep(5 * (attempt + 1))
                continue
            self._note(answer.get("usage") or {})
            return _json_in(answer["choices"][0]["message"].get("content") or "")
        return None

    def _wait(self) -> None:
        pause = self._next - time.monotonic()
        if pause > 0:
            time.sleep(pause)
        self._next = time.monotonic() + 60 / self.model.calls_a_minute

    def _note(self, usage: Mapping[str, Any]) -> None:
        tokens = (usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0))
        row: dict[str, Any] = {
            "at": datetime.now(UTC).isoformat(),
            "model": self.model.name,
            "tokens": tokens,
        }
        unit = self.model.unit
        row[unit or "free"] = sum(
            count * price / 1e6 for count, price in zip(tokens, self.model.price, strict=True)
        )
        _append(self.spent_file, [row])
        if unit:
            since = datetime.now(UTC).date().isoformat() if unit == "neurons" else ""
            spent = sum(r.get(unit, 0) for r in _rows(self.spent_file) if r["at"] >= since)
            if spent > self.most[unit]:
                raise DayIsOver(f"our own limit: {spent:.1f} {unit}")


def _json_in(text: str) -> Json | None:
    start, end = text.find("{"), text.rfind("}")
    try:
        found = json.loads(f"[{text[start : end + 1]}]")
    except ValueError:
        return None
    # Some models answer with one object for each chat, in a list.
    parts = [part for part in found if isinstance(part, dict)]
    return {key: value for part in parts for key, value in part.items()} or None


def _rows(path: Path) -> list[Json]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text("utf-8").splitlines()]


def _append(path: Path, rows: Sequence[Json]) -> None:
    with path.open("a", encoding="utf-8", newline="\n") as file:
        file.writelines(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)


# --- write ----------------------------------------------------------------------------------------


def write(caller: Caller, folder: Path, numbers: Sequence[int], languages: Sequence[str]) -> None:
    done = {row["number"] for path in folder.glob("written-*.jsonl") for row in _rows(path)}
    todo = [
        one
        for one in map(situation, numbers)
        if one.number not in done and (not languages or one.language in languages)
    ]
    out = folder / f"written-{caller.model.name}.jsonl"
    kept = asked = 0
    try:
        for batch in _by_language(todo):
            rules = _writer_rules(batch[0].language)
            answer = caller.ask(rules, _for_writer(batch), 3_500, 0.9) or {}
            rows = []
            for place, one in enumerate(batch, 1):
                turns = _clean(answer.get(str(place)))
                if turns and _fits(one, turns):
                    rows.append({"number": one.number, "turns": turns})
            _append(out, rows)
            kept, asked = kept + len(rows), asked + len(batch)
            print(f"{caller.model.name}: {kept} of {asked} written", flush=True)
    except DayIsOver as over:
        print(f"{caller.model.name}: stopped after {kept} of {asked}: {over}", flush=True)


def _by_language(todo: Sequence[Situation]) -> Iterator[Sequence[Situation]]:
    """One language in each request, or the scripts get mixed up. The languages take turns, so
    a run that ends early has some of each."""
    queues = [
        list(_batches([one for one in todo if one.language == language], WRITE_AT_ONCE))
        for language in LANGUAGES
    ]
    for round_of_batches in zip_longest(*queues):
        yield from filter(None, round_of_batches)


def _clean(turns: Any) -> list[str] | None:
    if not isinstance(turns, list) or not all(isinstance(turn, str) for turn in turns):
        return None
    return [" ".join(turn.split()) for turn in turns]


def _fits(one: Situation, turns: Sequence[str]) -> bool:
    if len(turns) != len(one.steps) or not all(turns) or max(map(len, turns)) > 400:
        return False
    if not in_right_script(one.language, turns) or any(
        "shall i" in turn.casefold() for turn in turns
    ):
        return False
    return all(
        _plain(part) in _plain(turn)
        for turn, parts in zip(turns, one.exact, strict=True)
        for part in parts
    )


_SCRIPTS = {"hi": ("\u0900", "\u097f"), "ta": ("\u0b80", "\u0bff")}


def in_right_script(language: str, turns: Sequence[str]) -> bool:
    """English words between Hindi or Tamil ones are normal. A message without any is not."""
    letters = [c for c in "".join(turns) if c.isalpha()]
    counts = {
        name: sum(first <= c <= last for c in letters) for name, (first, last) in _SCRIPTS.items()
    }
    if language in counts:
        return 2 * counts[language] > len(letters)
    return sum(counts.values()) == 0


def _plain(text: str) -> str:
    return "".join(c for c in text.casefold() if c.isalnum() or c > "\u0900")


# --- check ----------------------------------------------------------------------------------------

_WANTS = {
    "reattempt": "delivery",
    "address_update": "address",
    "prepaid": "online",
    "rto": "return",
    "opt_out": "stop",
    "close_politely": "insult",
    "redirect": "other_topic",
    "no_promise": "money",
    "handover": "person",
}


_ANSWERS = ("want", "date", "slot", "yes", "early_yes", "natural")


def agrees(one: Situation, seen: Mapping[str, Any]) -> bool:
    """Whether a reader who does not know the situation found the same wish."""
    gold = one.gold
    if seen.get("want") != _WANTS[gold["action"]] or seen.get("natural") is False:
        return False
    if gold["action"] == "reattempt" and (seen.get("date"), seen.get("slot")) != (
        gold["date"],
        gold["slot"],
    ):
        return False
    early = seen.get("early_yes") is True and one.kind != "change_after_booking"
    return len(one.steps) == 1 or (seen.get("yes") is True and not early)


def check(caller: Caller, folder: Path, writers: Sequence[str]) -> None:
    done = {row["number"] for path in folder.glob("checked-*.jsonl") for row in _rows(path)}
    todo = [
        (situation(row["number"]), row["turns"])
        for path in sorted(folder.glob("written-*.jsonl"))
        if MODELS[writer := path.stem.removeprefix("written-")].family != caller.model.family
        and (not writers or writer in writers)
        for row in _rows(path)
        if row["number"] not in done
    ]
    out = folder / f"checked-{caller.model.name}.jsonl"
    same = asked = useless = 0
    try:
        for batch in _batches(todo, caller.model.checks_at_once):
            answer = caller.ask(_CHECKER, _for_checker(batch), 300 + 70 * len(batch), 0) or {}
            rows: list[dict[str, Any]] = []
            for place, (one, _) in enumerate(batch, 1):
                values = answer.get(str(place))
                if isinstance(values, list) and len(values) == len(_ANSWERS):
                    seen = dict(zip(_ANSWERS, values, strict=True))
                    rows.append({"number": one.number, "seen": seen, "same": agrees(one, seen)})
            _append(out, rows)
            useless = 0 if rows else useless + 1
            if useless == 3:
                raise DayIsOver("three answers in a row that nobody can read")
            same += sum(bool(row["same"]) for row in rows)
            asked += len(rows)
            print(f"{caller.model.name}: {same} of {asked} confirmed", flush=True)
    except DayIsOver as over:
        print(f"{caller.model.name}: stopped, {same} of {asked} confirmed: {over}", flush=True)


def _batches[T](items: Sequence[T], size: int) -> Iterator[Sequence[T]]:
    return (items[at : at + size] for at in range(0, len(items), size))


# --- join -----------------------------------------------------------------------------------------


def join(folder: Path, out: Path) -> None:
    """Every conversation that a second model read as we meant it, in the format of the sets."""
    checks = {
        row["number"]: (row["same"], path.stem.removeprefix("checked-"))
        for path in folder.glob("checked-*.jsonl")
        for row in _rows(path)
    }
    rows, dropped, seen = [], Counter[str](), set[tuple[str, ...]]()
    for path in sorted(folder.glob("written-*.jsonl")):
        writer = path.stem.removeprefix("written-")
        for row in _rows(path):
            same, checker = checks.get(row["number"], (None, ""))
            key = tuple(row["turns"])
            if same is None or not same or key in seen:
                reason = "not checked" if same is None else "a copy" if same else "read otherwise"
                dropped[reason] += 1
                continue
            seen.add(key)
            rows.append(_as_case(situation(row["number"]), row["turns"], writer, checker))
    rows.sort(key=lambda row: row["conversation_id"])
    out.write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), "utf-8", newline="\n"
    )
    print(len(rows), "kept;", dict(dropped))


def _as_case(one: Situation, turns: Sequence[str], writer: str, checker: str) -> Json:
    return {
        "conversation_id": f"C-{one.number:05d}",
        # Never look at the text of "held_back". See sets/README.md.
        "part": "practice" if one.number % 2 else "held_back",
        "reason_code": one.reason,
        "language": LANGUAGES[one.language][0],
        "city": one.city,
        "brand": one.brand,
        "customer_turns": list(turns),
        "gold": one.gold,
        "clock": one.clock.isoformat(),
        "tags": [one.kind, *(["roman_tamil"] if one.language == "roman_tamil" else [])],
        "writer": writer,
        "checker": checker,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("what", choices=["write", "check", "join"])
    parser.add_argument("--model", nargs="+", choices=MODELS, default=[])
    parser.add_argument("--of", nargs="*", choices=MODELS, default=[], help="check only these")
    parser.add_argument("--from", dest="first", type=int, default=0)
    parser.add_argument("--count", type=int, default=1_000, help="situations for each model")
    parser.add_argument("--languages", nargs="*", choices=LANGUAGES, default=[])
    parser.add_argument("--folder", type=Path, required=True, help="where all answers are kept")
    parser.add_argument("--most-neurons", type=float, default=3_000, help="a day")
    parser.add_argument("--most-rupees", type=float, default=2.5, help="for the whole folder")
    parser.add_argument("--out", type=Path, default=SET_FILE)
    given = parser.parse_args()
    given.folder.mkdir(parents=True, exist_ok=True)
    if given.what == "join":
        join(given.folder, given.out)
        return
    callers = [
        Caller(
            MODELS[name],
            given.folder / "spent.jsonl",
            {"neurons": given.most_neurons, "rupees": given.most_rupees},
        )
        for name in given.model
    ]
    with ThreadPoolExecutor(len(callers)) as pool:
        if given.what == "check":
            for one_caller in callers:
                check(one_caller, given.folder, given.of)
            return
        starts = [given.first + place * given.count for place in range(len(callers))]
        list(
            pool.map(
                lambda pair: write(
                    pair[0], given.folder, range(pair[1], pair[1] + given.count), given.languages
                ),
                zip(callers, starts, strict=True),
            )
        )


if __name__ == "__main__":
    main()
