"""What the voice says in a call: approved sentences, in the pieces that have an audio file each.

A sentence with a date is said in pieces: "Your delivery is booked for", "Friday", "25",
"December", "evening". So a few hundred files say every date. `every_part` is the whole list,
and the web app finds a file by exactly this text. A sentence that has changed can therefore
never be said in its old words.

A sentence with any other value, such as an address or an amount, has no pieces: nothing
personal is ever turned into a file. The web app shows it, and only a voice inside the
customer's own device may read it aloud.

Hinglish is Hindi in Latin letters. Voices read those badly (Sarvam's documentation says so too),
so the Hindi version of the same sentence is spoken, and the Hinglish one is shown.
"""

import re
import tomllib
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from functools import cache
from importlib.resources import files
from string import Formatter

from secondknock.contracts import AddressPart, Language, Slot, TemplateRef
from secondknock.replies.render import catalogue, placeholders, render


class CallLine(StrEnum):
    """The sentences of `calls/`."""

    GREETING = "greeting"
    SAY_AGAIN = "say_again"
    STILL_THERE = "still_there"
    MOMENT = "moment"
    TROUBLE = "trouble"
    ADDRESS_IN_CHAT = "address_in_chat"
    PERSON = "person"
    GOODBYE = "goodbye"


# An address is never asked for, and never read out, in a call.
ABOUT_ADDRESS = frozenset(
    {"open_address", "ask_address", "ask_house", "ask_street", "ask_pincode", "detail_address"}
    | {f"{asks}_{part}" for asks in ("open_address", "ask_only") for part in AddressPart}
    | {"detail_address_part", "done_address_part"}
    | {"done_address", "pincode_bad_format", "pincode_not_served"}
)
# A call comes after the first message and the reminder, and nobody can say 500 letters.
_ONLY_WRITTEN = ABOUT_ADDRESS | {
    *("title_brand", "title_brand_cash"),
    *("reminder", "reminder_slot", "message_too_long"),
}
# This has no file yet. A voice of the customer's own device says it.
_NOT_RECORDED = frozenset({"answer_contents"})
_SAYABLE = frozenset({"date", "slot"})
_HAS_A_WORD = re.compile(r"\w")
_DAYS = range(1, 32)


@dataclass(frozen=True, slots=True)
class Spoken:
    # On the screen.
    text: str
    # For the voice, and the language that it has to speak.
    aloud: str
    voice: Language
    # In this order. Empty: there is no file for this sentence.
    parts: tuple[str, ...]
    # It holds a value of this customer, so it must not leave the device.
    is_private: bool = False


@cache
def _lines(language: Language) -> dict[str, str]:
    path = files("secondknock.replies") / "calls" / f"{language.value}.toml"
    return tomllib.loads(path.read_text(encoding="utf-8"))


def voice_of(language: Language) -> Language:
    return Language.HI if language is Language.HINGLISH else language


def say_line(line: CallLine, language: Language) -> Spoken:
    voice = voice_of(language)
    aloud = _lines(voice)[line]
    return Spoken(_lines(language)[line], aloud, voice, (aloud,))


def say_reply(ref: TemplateRef, language: Language) -> Spoken:
    """Raises RenderError, like `render`."""
    voice = voice_of(language)
    text, aloud = render(ref, language), render(ref, voice)
    if not ref.params.keys() <= _SAYABLE:
        return Spoken(text, aloud, voice, (), is_private=True)
    pieces = () if ref.key in _NOT_RECORDED else tuple(_pieces(ref, voice))
    return Spoken(text, aloud, voice, pieces)


def say_private(text: str, language: Language) -> Spoken:
    """For a message whose values we do not have any more, only its finished text."""
    return Spoken(text, text, language, (), is_private=True)


def is_said_in_calls(key: str) -> bool:
    return key not in _ONLY_WRITTEN and not key.startswith("open_")


def has_a_file(key: str) -> bool:
    return is_said_in_calls(key) and key not in _NOT_RECORDED


def every_part(voice: Language) -> tuple[str, ...]:
    """Everything that needs an audio file, each once, always in the same order."""
    words = catalogue(voice)
    parts: list[str] = [*_lines(voice).values()]
    for key, template in words.replies.items():
        if has_a_file(key) and placeholders(template) <= _SAYABLE:
            parts += (piece for piece, field in _split(template) if field is None)
    parts += (piece for piece, field in _split(words.date_format) if field is None)
    parts += [*words.weekdays, *map(str, _DAYS), *words.months, *words.slots.values()]
    return tuple(dict.fromkeys(parts))


def _pieces(ref: TemplateRef, voice: Language) -> Iterator[str]:
    words = catalogue(voice)
    for piece, field in _split(words.replies[ref.key]):
        if field == "date":
            day = date.fromisoformat(ref.params["date"])
            values = {
                "weekday": words.weekdays[day.weekday()],
                "day": str(day.day),
                "month": words.months[day.month - 1],
            }
            for part, name in _split(words.date_format):
                yield values[name] if name else part
        elif field == "slot":
            yield words.slots[Slot(ref.params["slot"])]
        else:
            yield piece


def _split(template: str) -> Iterator[tuple[str, str | None]]:
    """The fixed pieces, and the names of the fields between them. A lone comma is no piece."""
    for literal, field, _, _ in Formatter().parse(template):
        piece = literal.strip().lstrip(",.:; ")
        if _HAS_A_WORD.search(piece):
            yield piece, None
        if field:
            yield "", field
