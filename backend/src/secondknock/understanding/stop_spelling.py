"""Typing mistakes in the few words that a STOP is made of.

Angry people type fast: "remvoe my nuber", "bnd kro msg", "மேசேஜ் அனுப்பாதீங்க". Only the look for
a STOP reads the corrected words. For a day or an address nothing changes.

Only words that name our messages, the customer's number or the wish to delete it are guessed.
Never a word that says yes or no: "anupidunga" (send it) and "anupadhinga" (do not send it) are too
close to each other.
"""

import re
from functools import lru_cache

from secondknock.understanding.words import edits, meaning_of, word_set

_IN_SHORT = {
    "bnd": "band",
    "kro": "karo",
    "krdo": "kardo",
    "krna": "karna",
    "krne": "karne",
    "kr": "kar",
    "kijie": "kijiye",
    "bhjo": "bhejo",
    "bhjna": "bhejna",
    "bhejn": "bhejna",
    "yr": "yaar",
    "dlt": "delete",
    "rmv": "remove",
    "nmbr": "number",
    "nbr": "number",
}
_TARGETS = word_set(
    """message messages messaging sending texting spamming contact contacting number remove delete
    unsubscribe notifications bhejna nikaal eduthudunga neekkunga"""
)
_SHORTEST = 5
# One letter away, and words of their own. "Number eduthukunga" means "note my number down".
_NOT_A_MISTAKE = word_set(
    """notification spending seeding testing contract contacts contacted numbers remote removed removes
    deleted deletes messenger bhejta bhejte bhejti bhejne bhejni nikal nikala nikale nikali nikaah
    eduthukunga eduthutunga"""
)
_SAME_WORD = (
    (re.compile(r"mes+[aei]*[jg]+(?:e|i|u)?"), "message"),
    (re.compile(r"mes+[aei]*[jg]+e?s"), "messages"),
    (re.compile(r"म[ेैॅ]?स्?स?[ेैॅ]?ज"), "मैसेज"),
    (re.compile(r"नं?म?्?बर"), "नंबर"),
    (re.compile(r"(?:बन्द|बंध|बँद|बंन्द)"), "बंद"),
)
_TAMIL_MESSAGE = re.compile(r"ம[ெே]?(?:[சஸ]்)?[சஸ][ெே]?ஜ")


@lru_cache(maxsize=4096)
def _corrected(word: str) -> str:
    if word in _TARGETS:
        return word
    if word in _IN_SHORT:
        return _IN_SHORT[word]
    for pattern, right in _SAME_WORD:
        if pattern.fullmatch(word):
            return right
    if tamil := _TAMIL_MESSAGE.match(word):
        return "மெசேஜ" + word[tamil.end() :]
    if word.startswith("நிருத்த"):
        return "நிறுத்த" + word[len("நிருத்த") :]
    if not (_SHORTEST <= len(word) <= 14 and word.isascii() and word.isalpha()):
        return word
    if word in _NOT_A_MISTAKE or meaning_of(word) is not None:
        return word
    if len(word) > 7 and edits(word, "unsubscribe", 2) <= 2:
        # Nothing else looks like it, so two mistakes are allowed.
        return "unsubscribe"
    near = [right for right in _TARGETS if right[0] == word[0] and edits(word, right, 1) <= 1]
    # "Messags" is one letter from both "message" and "messages", and they mean the same here.
    return min(near) if near else word


def corrected(words: tuple[str, ...]) -> tuple[str, ...]:
    """As many words as before, so a place in the sentence stays the same place."""
    return tuple(map(_corrected, words))
