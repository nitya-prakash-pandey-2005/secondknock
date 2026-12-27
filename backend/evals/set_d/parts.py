"""Reads the hand-written lines, and gives each half of the set its own.

A file in `words/` holds one block of lines for each thing that a customer can say. One line is
one way to say it:

    {when} bhej do          anybody writes this
    p: Kripya {when} ...    only a polite writer. The letters are in MANNERS
    = haan                  too common to belong to one half, so both may use it

All other lines belong either to the practice half or to the held-back half, never to both.
"""

import hashlib
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from functools import cache

from evals.set_d.words import en, hi, hinglish, roman_tamil, ta

PRACTICE, HELD_BACK = "practice", "held_back"

# How somebody writes, and the letter of the lines that only they use.
MANNERS: Mapping[str, str] = {
    "plain": "",
    "short": "s",
    "polite": "p",
    "angry": "a",
    "elderly": "e",
    "voice_typing": "v",
    "typos": "",
    "mixed_script": "",
    "regional": "r",
}
FILES: Mapping[str, Mapping[str, str]] = {
    "en": en.PARTS,
    "hinglish": hinglish.PARTS,
    "hi": hi.PARTS,
    "ta": ta.PARTS,
    "roman_tamil": roman_tamil.PARTS,
}
_LINE = re.compile(r"(?:(?P<shared>=)|(?P<letter>[spaerv]):)? ?(?P<text>.+)")


@dataclass(frozen=True, slots=True)
class Lines:
    """The lines of one block that one half may use."""

    anybody: tuple[str, ...]
    shared: tuple[str, ...]
    by_letter: Mapping[str, tuple[str, ...]] = field(default_factory=dict)


def split(texts: Sequence[str]) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """About a quarter for practice. A hash decides, so nobody chose which."""
    ranked = sorted(texts, key=lambda text: hashlib.sha256(text.encode()).hexdigest())
    count = (len(texts) + 1) // 4
    return tuple(ranked[:count]), tuple(ranked[count:])


def read(block: str) -> dict[str, list[str]]:
    """The texts of a block by their mark: "=" for shared, "" for anybody, or a letter."""
    found: dict[str, list[str]] = {"=": [], "": []}
    for line in block.strip().splitlines():
        match = _LINE.fullmatch(line)
        if match is None:
            raise ValueError(f"cannot read {line!r}")
        mark = match["shared"] or match["letter"] or ""
        found.setdefault(mark, []).append(match["text"])
    return found


@cache
def lines(language: str, name: str, part: str) -> Lines:
    found = read(FILES[language][name])
    half = 0 if part == PRACTICE else 1
    return Lines(
        anybody=split(found.pop(""))[half],
        shared=tuple(found.pop("=")),
        by_letter={letter: split(texts)[half] for letter, texts in found.items()},
    )


def own(texts: Sequence[str], part: str) -> tuple[str, ...]:
    """The same for a plain list, where "= " also marks what both halves may use."""
    shared = tuple(text.removeprefix("= ") for text in texts if text.startswith("= "))
    rest = [text for text in texts if not text.startswith("= ")]
    return shared + split(rest)[0 if part == PRACTICE else 1]
