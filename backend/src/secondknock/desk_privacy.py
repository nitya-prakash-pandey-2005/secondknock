"""What a reader of the desk may see of a conversation.

Nobody sees a phone number or a conversation ID: whoever has the ID can write as the customer.

A viewer, and so every guest, also sees no address, pincode or full name. For text that people
typed, removing what we know is not enough: a new address is not known yet. So it works the
other way round. A message that may be about an address is hidden, and in any other message a
viewer sees only words that we use ourselves: those that our rules know, and those of our own
messages. That hides some harmless words too.
"""

import re
from collections.abc import Mapping
from itertools import groupby
from string import Formatter
from typing import Any

from secondknock.contracts import AddressPart, Language
from secondknock.db.models import DELETED_TEXT, Author, Role
from secondknock.ingest.intake import MADE_UP_NAMES
from secondknock.replies.render import catalogue
from secondknock.safety.masking import KnownValues, mask
from secondknock.understanding.address import must_stay_local
from secondknock.understanding.words import (
    ENGLISH,
    HINDI,
    TAMIL,
    fold,
    is_word_char,
    split_words,
)

HIDDEN = "•••"

_NOTHING_KNOWN = KnownValues(None, None, ())
# Only these exact words. The rules also accept a word that begins like one of them, but then
# "varadh" (Tamil for "will not come") would show the name Varadharajan.
_RULE_WORDS = frozenset(word.removesuffix("*") for word in (*ENGLISH, *HINDI, *TAMIL))
# Values of an approved reply, and of a courier action, that say nothing about the person.
# The amount is shown to everybody beside the conversation too.
_PUBLIC_PARAMS = frozenset({"date", "slot", "amount", "brand"})
_PUBLIC_WISHES = frozenset({"date", "slot", "mode", "reason"})
# After one of these, the customer's next words may be a part of the address.
_ABOUT_ADDRESS = frozenset(
    {"open_address", "ask_address", "ask_house", "ask_street", "ask_pincode", "detail_address"}
    | {f"{asks}_{part}" for asks in ("open_address", "ask_only") for part in AddressPart}
    | {"detail_address_part"}
    | {"pincode_bad_format", "pincode_not_served", "address_unchanged", "ask_what_to_change"}
)


def _words_of_our_messages() -> frozenset[str]:
    """Not of those about an address: a "temple" in an answer is a piece of one."""
    texts = (
        "".join(f"{literal} " for literal, *_ in Formatter().parse(template))
        for language in Language
        for key, template in catalogue(language).replies.items()
        if key not in _ABOUT_ADDRESS
    )
    return frozenset(word for text in texts for word in split_words(fold(text)))


_VOCABULARY = _RULE_WORDS | _words_of_our_messages()
# The checks for an address get slow for very long texts.
_LONGEST_READ = 500

_CONVERSATION_ID = re.compile(r"[A-Za-z0-9_-]{43,}")
# \d also matches Hindi and Tamil digits.
_PHONE = re.compile(
    r"(?<!\d)(?:\+?(?:0[\W_]?){0,2}9[\W_]?1[\W_]{0,3}|0[\W_]?)?"
    r"[6-9६-९௬-௯](?:[\W_]{0,3}\d){9}(?!\d)"
)
_PLACEHOLDER = re.compile(r"\[[A-Z_]+\]")
_CLOCK_TIME = re.compile(r"\d{1,2}(?:am|pm|baje|bje)?")
_HIDDEN_RUN = re.compile(rf"{HIDDEN}(?:[\s,.'’-]*{HIDDEN})+")
_APOSTROPHES = "'’‘`´"


class View:
    """The eyes of one reader. `known` is what we know about this customer."""

    def __init__(self, role: Role, known: KnownValues = _NOTHING_KNOWN) -> None:
        self._sees_all = role is not Role.VIEWER
        self._known = known

    def name(self, value: str | None) -> str | None:
        """The name of a person, or a login, which is often a name too."""
        if value is None or value in MADE_UP_NAMES:
            return value
        return without_secrets(value) if self._sees_all else value.strip()[:1] + HIDDEN

    def address(self, value: str | None) -> str | None:
        if not value:
            return value
        return without_secrets(value) if self._sees_all else HIDDEN

    def wanted(self, payload: Mapping[str, Any]) -> dict[str, str | None]:
        """The body of a courier action. A field that we do not know counts as an address."""
        return {
            name: str(value) if name in _PUBLIC_WISHES else self.address(str(value))
            for name, value in payload.items()
        }

    def message(
        self, author: str, template_key: str | None, text: str, *, may_be_address: bool
    ) -> str:
        """`may_be_address`: the message before it asked for one, or we do not know."""
        text = without_secrets(text)
        if self._sees_all or text == DELETED_TEXT:
            return text
        if author == Author.BOT:
            return _without_params(text, template_key)
        return masked_words(text, self._known, may_be_address=may_be_address)


def asks_for_address(author: str, template_key: str | None) -> bool:
    """True if the answer to this message of ours may be an address. A person may ask for one
    in any words."""
    keys = (template_key or "").split("+")
    return author == Author.HUMAN or not _ABOUT_ADDRESS.isdisjoint(keys)


def without_secrets(text: str) -> str:
    """Text for any reader, without phone numbers and conversation IDs."""
    shown = _PHONE.sub(HIDDEN, _CONVERSATION_ID.sub(HIDDEN, text))
    # The mask also finds a number written in words. Then its stricter copy is shown.
    masked = mask(shown, _NOTHING_KNOWN)
    return _PLACEHOLDER.sub(HIDDEN, masked) if "[PHONE]" in masked else shown


def masked_words(text: str, known: KnownValues, *, may_be_address: bool) -> str:
    """The words of a customer for a reader who may not know who that is."""
    if text == DELETED_TEXT:
        return text
    if len(text) > _LONGEST_READ or must_stay_local(text, expecting=False):
        return HIDDEN
    text = _PLACEHOLDER.sub(HIDDEN, mask(text, known))
    parts = groupby(text, key=lambda char: is_word_char(char) or char in _APOSTROPHES)
    shown = "".join(
        _if_ordinary("".join(chars)) if is_word else "".join(chars) for is_word, chars in parts
    )
    if may_be_address and HIDDEN in shown:
        return HIDDEN
    return _HIDDEN_RUN.sub(HIDDEN, shown)


def _if_ordinary(word: str) -> str:
    folded = split_words(fold(word))
    ordinary = all(_CLOCK_TIME.fullmatch(w) or w in _VOCABULARY for w in folded)
    return word if ordinary else HIDDEN


def _without_params(text: str, template_key: str | None) -> str:
    """Our own sentences without what the customer told us. One reply is one line."""
    keys, lines = (template_key or "").split("+"), text.split("\n")
    if len(keys) != len(lines):
        return HIDDEN
    return "\n".join(map(_without_param, keys, lines))


def _without_param(key: str, line: str) -> str:
    for language in Language:
        template = catalogue(language).replies.get(key)
        if template is None:
            return HIDDEN
        parts = [(literal, name) for literal, name, _, _ in Formatter().parse(template)]
        if all(name is None or name in _PUBLIC_PARAMS for _, name in parts):
            return line
        pattern = "".join(re.escape(literal) + (".*" if name else "") for literal, name in parts)
        if re.fullmatch(pattern, line):
            # Hides the public ones too: we cannot be sure where one value ends.
            return "".join(literal + (HIDDEN if name else "") for literal, name in parts)
    # The sentence has been reworded since, so we cannot tell which part is private.
    return HIDDEN
