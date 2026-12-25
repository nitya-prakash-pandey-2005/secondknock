"""The shop's name as the courier gives it, for our messages. It comes from outside, so a name that
could be read as something else is left out, and the message then says nothing about the shop."""

import re
import unicodedata

from secondknock.safety.promises import find_promises

MOST_LETTERS = 40
# Letters of every script, with their vowel signs. No quotes, brackets or slashes.
_SIGNS = frozenset(" &'’.+-!")
# "shop.example" would become a link in the chat, and a long number could be a telephone.
_LINK_OR_NUMBER = re.compile(r"\.\w|\d{5}")


def shown_brand(name: str | None) -> str | None:
    text = " ".join(unicodedata.normalize("NFKC", name or "").split())
    if not 0 < len(text) <= MOST_LETTERS or not any(map(str.isalpha, text)):
        return None
    if not all(char in _SIGNS or unicodedata.category(char)[0] in "LMN" for char in text):
        return None
    if _LINK_OR_NUMBER.search(text) or find_promises(text):
        return None
    return text
