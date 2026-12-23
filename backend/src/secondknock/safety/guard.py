"""Layer two: refuse to send text that still looks personal.

`mask` will miss something one day, so this check works in a different way and shares no
pattern with it. `mask` looks for known shapes, such as a phone number. This file counts:
four digits close together are too many, whatever they are. It may block a harmless
message. That costs one clarifying question, while a miss breaks the client's legal rule.

Call it on every customer-written text, immediately before the HTTP request. If a customer
splits a number over messages, only a check over the joined recent messages can see it.
"""

import re
import unicodedata
from enum import StrEnum
from itertools import pairwise

from secondknock.safety.masking import KnownValues


class BlockRule(StrEnum):
    """Why a text was blocked. Safe to log and count, because it holds no customer data."""

    DIGITS = "digits"
    SPOKEN_DIGITS = "spoken_digits"
    ACCOUNT_OR_LINK = "account_or_link"
    KNOWN_VALUE = "known_value"
    ADDRESS_OR_NAME_CUE = "address_or_name_cue"
    INTERNAL_ERROR = "internal_error"


class UnsafeOutbound(Exception):
    """The text must not be sent. Says which rule fired, never what it found."""

    def __init__(self, rule: BlockRule) -> None:
        super().__init__(f"outbound text blocked by rule: {rule.value}")
        self.rule = rule


def assert_safe(text: str, known: KnownValues) -> None:
    try:
        rule = _find_problem(text, known)
    except Exception:
        # Fail closed. Raised below, outside this block, so that the original error and any
        # value in its message are not attached to the new one.
        rule = BlockRule.INTERNAL_ERROR
    if rule is not None:
        raise UnsafeOutbound(rule)


def _find_problem(text: str, known: KnownValues) -> BlockRule | None:
    plain = _plain(_OUR_PLACEHOLDERS.sub(f" {_PLACEHOLDER} ", text))
    pieces = _pieces(plain)
    if _too_many_digits(pieces):
        return BlockRule.DIGITS
    if _too_many_spoken_digits(pieces):
        return BlockRule.SPOKEN_DIGITS
    if _ACCOUNT_OR_LINK.search(plain):
        return BlockRule.ACCOUNT_OR_LINK
    address = _plain(" ".join(known.address_parts))
    if (
        _has_known_name(pieces, _pieces(_plain(known.name or "")))
        or _has_known_address(pieces, _pieces(address))
        or _has_known_house_number(plain, address)
    ):
        return BlockRule.KNOWN_VALUE
    if "[PINCODE]" in text or _HOUSE_CODE.search(plain) or _CUE.search(" ".join(pieces)):
        return BlockRule.ADDRESS_OR_NAME_CUE
    return None


# --- Reading the text ----------------------------------------------------------------

# Listed one by one: a customer who types "[RAVI]" must not get past the guard.
_OUR_PLACEHOLDERS = re.compile(
    r"\[(?:PHONE|NAME|ADDRESS|PINCODE|EMAIL|UPI|LINK|ID|AMOUNT|DATE_OR_TIME|NUMBER)\]"
)
_PLACEHOLDER = "xplaceholderx"
_NUKTA = "\u093c"


def _plain(text: str) -> str:
    """Lower case, no accents, no invisible characters, every digit as 0-9."""
    plain = []
    for char in unicodedata.normalize("NFKD", text.casefold()):
        value = unicodedata.numeric(char, None)
        if value is not None:
            # Signs above nine, such as the Tamil sign for ten, still count as a digit.
            plain.append(str(int(value)) if value in range(10) else "9")
        elif not (
            unicodedata.category(char) == "Cf" or char == _NUKTA or "\u0300" <= char < "\u0370"
        ):
            plain.append(char)
    return _O_FOR_ZERO.sub(lambda m: "0" * len(m[0]), "".join(plain))


_O_FOR_ZERO = re.compile(r"(?<=\d)o+(?![a-z])|(?<![a-z])o+(?![a-z])|(?<![a-z])o+(?=\d)")


def _pieces(plain: str) -> list[str]:
    """Split into words and single digits. Everything else only separates."""
    pieces: list[str] = []
    in_word = False
    for char in plain:
        kind = unicodedata.category(char)[0]
        if char.isdigit() or (kind == "L" and not in_word):
            pieces.append(char)
        elif in_word and kind in "LM":
            pieces[-1] += char
        in_word = kind == "L" or (in_word and kind == "M")
    return _join_spelled_out(pieces)


def _join_spelled_out(pieces: list[str]) -> list[str]:
    """Turn "r a v i" into "ravi"."""
    joined: list[str] = []
    after_letter = False
    for piece in pieces:
        letter = len(piece) == 1 and piece.isalpha()
        if letter and after_letter:
            joined[-1] += piece
        else:
            joined.append(piece)
        after_letter = letter
    return joined


# --- Digits --------------------------------------------------------------------------


def _too_many_digits(pieces: list[str]) -> bool:
    """Four in a row, or eight anywhere (a number cut up by words)."""
    run = 0
    for piece in pieces:
        run = run + 1 if piece.isdigit() else 0
        if run == 4:
            return True
    return sum(piece.isdigit() for piece in pieces) >= 8


# Loose spellings, because people type sounds. Two-digit Hindi numbers are matched by ending.
_SPOKEN = re.compile(
    unicodedata.normalize(
        "NFKD",
        r"""
        z[ei]+ro+|je+ro+|sh?[ou]+n+ya?|oh+|o+
        |one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|hundred
        |(?:thir|four|fif|six|seven|eigh|nine)teen
        |(?:twen|thir|for|fif|six|seven|eigh|nine)ty|dou?b+le|trip+le
        |e+k+|d+o+|t[ei]+n|cha+r|pa+n?ch|chh?[aeiy]+h?|sa+th?|a+th|na+u+|no+u|da+s
        |bi+s|be+s|ti+s|te+s|pach?a+s|sat+ar|as+i|nab+e|sau|\w{2,}(?:alis|hattar|an[vw]e)
        |शून्य|जीरो|एक|दो|तीन|चार|पा[ंँ]?च|छ[हःे]?|सात|आठ|नौ|दस|बीस|पचास|सत्तर|अस्सी|नब्बे|सौ
        |वन|टू|थ्री|फोर|फाइव|सिक्स|सेवन|एट|नाइन|डबल|ट्रिपल
        |\S+(?:रह|ीस|वन|पन|सठ|हत्तर|ासी|नवे)
        |பூ\S*யம்|ஒன்று|ஒண்ணு|இரண்டு|ரெண்டு|மூன்று|மூணு|நான்கு|நாலு
        |ஐந்து|அஞ்சு|ஆறு|ஏழு|எட்டு|ஒன்பது|ஒம்பது|பத்து
        |po+[jy]+i?yam|onn?[ur]u?|ondru|rend[ua]|irandu|mo+n[dr]*u|na+l[ua]|na+n?gu
        |anju|ai?nth?u|a+ru|e[zl]h?u|et+u|o[nm]b[ao][dt]h?u|path?thu
        """,
    ),
    re.VERBOSE,
)


def _too_many_spoken_digits(pieces: list[str]) -> bool:
    """Four in a row with two or more as words, five in a row, or ten anywhere.

    One number word after three digits is allowed: "₹500 do" ("give 500").
    """
    digits = words = total = 0
    for piece in pieces:
        if piece.isdigit():
            digits += 1
        elif _SPOKEN.fullmatch(piece):
            words += 1
        else:
            digits = words = 0
            continue
        total += 1
        if words and (digits + words >= 5 or (digits + words == 4 and words >= 2)):
            return True
    return total >= 10


# --- Accounts, links, cues -----------------------------------------------------------

_ACCOUNT_OR_LINK = re.compile(
    r"@\s*[^\W\d_]|://|\bwww\b|\bwa\.me\b|\bdot\s+(?:com|in|co|org|net)\b"
    r"|[a-z0-9]\.(?:com|in|co|org|net|me|app|gl)\b"
    r"|\b(?:gmail|yahoo|hotmail|outlook|rediffmail|icloud|okaxis|oksbi|okicici|okhdfcbank|ybl)\b"
)
# "flat 12", "house no 7", "near the temple": an address we did not know about. The engine
# should have kept such a message local already, and so should one that held a pincode.
_CUE = re.compile(
    r"(?:^| )(?:"
    r"(?:h|flat|house|makan|plot|sector|block|gali|street|floor|room|shop|tower|door|wing|gate"
    r"|मकान|फ्लैट|प्लॉट|सेक्टर|गली|கதவு|வீடு)(?: (?:no|num|number|nambar|नंबर|न|எண்))? \d"
    r"|\d (?:st|nd|rd|th) (?:floor|cross|main|street)(?: |$)"
    r"|(?:near|opposite|behind|landmark|அருகில்|பக்கத்தில்|எதிரில்|பின்னால்|arugil|pakkathil)(?: |$)"
    r"|ke (?:paas|pas|samne|saamne|piche|peeche|bagal)(?: |$)"
    r"|के (?:पास|सामने|पीछे|बगल)(?: |$)"
    rf"|(?:my name is|mera na+m|मेरा नाम|என் பெயர்) (?!{_PLACEHOLDER})"
    r"(?!(?:mat|nahi|kya|not|मत|नहीं|क्या)(?: |$))"
    r")"
)
# "C-9" or "b17".
_HOUSE_CODE = re.compile(r"(?<![^\W_])[a-z][-/]?\d{1,3}(?![^\W_])")


# --- Known values --------------------------------------------------------------------

# Too general to identify anybody alone. Shorter than the list in masking.py on purpose:
# a word that is wrongly treated as ordinary there is still stopped here.
_GENERIC_ADDRESS_TEXT = """
    main road street lane nagar colony sector block flat house floor near ghar gate city
    market office mein रोड घर गली नगर
"""
_GENERIC_ADDRESS_WORDS = frozenset(_GENERIC_ADDRESS_TEXT.split())
_HONORIFICS = ("ji", "jee", "bhai", "sir", "ben", "didi")


def _has_known_name(pieces: list[str], name: list[str]) -> bool:
    return any(_contains_word(pieces, word) for word in name if len(word) >= 2)


def _has_known_address(pieces: list[str], address: list[str]) -> bool:
    distinctive = [w for w in address if len(w) >= 4 and w not in _GENERIC_ADDRESS_WORDS]
    if any(_contains_word(pieces, word) for word in distinctive):
        return True
    known_pairs = {(a, b) for a, b in pairwise(address) if not (a.isdigit() and b.isdigit())}
    glued = {a + b for a, b in known_pairs if len(a + b) >= 5}
    return not known_pairs.isdisjoint(pairwise(pieces)) or not glued.isdisjoint(pieces)


def _has_known_house_number(plain: str, address: str) -> bool:
    """One or two digits are left out: "4" is also a time, and says nothing alone."""
    numbers = re.findall(r"\d{3,}", address)
    return not set(numbers).isdisjoint(re.findall(r"\d+", plain))


def _contains_word(pieces: list[str], word: str) -> bool:
    """Whole word, with an honorific, inside a longer word, or by sound."""
    if word in pieces or any(word + suffix in pieces for suffix in _HONORIFICS):
        return True
    if len(word) >= 5 and any(word in piece for piece in pieces):
        return True
    sound = _sound(word)
    for piece in pieces:
        # Within one script only long words are compared by sound: Lakshmi and Laxmi.
        if piece.isdigit() or (piece.isascii() == word.isascii() and len(sound) < 4):
            continue
        other = _sound(piece)
        # Tamil adds endings to a name: ரவி becomes ரவிக்கு ("to Ravi").
        tamil = "\u0b80" <= piece[0] <= "\u0bff"
        if sound == other or (tamil and len(sound) >= 3 and other.startswith(sound)):
            return True
    return False


# Unicode lays out all Indian scripts in the same order, so one table reads them all.
_CONSONANTS = dict(enumerate("kkkknssssnttttnttttnnppppmyrrlllvsssh", 0x15))
_VOWELS = dict(enumerate("aaiiuurleeeeoooo", 0x05))
_VOWEL_SIGNS = dict(enumerate("aiiuurreeeeoooo", 0x3E))
_NASAL_SIGNS = {0x01: "n", 0x02: "n"}
_INDIAN_SOUNDS = _CONSONANTS | _VOWELS | _VOWEL_SIGNS | _NASAL_SIGNS | {0x43: "ri"}
_LATIN_SOUNDS = str.maketrans("bcdfgjqwz", "pktpkskvs")


def _sound(word: str) -> str:
    """Rough sound of a word, the same for "ravi", "रवि" and "ரவி"."""
    if word.isascii():
        latin = re.sub(r"zh", "l", word)
        latin = re.sub(r"ch|sh", "s", latin).replace("x", "ks")
        latin = re.sub(r"(?<=[bcdgjkpt])h", "", latin)
        latin = latin.replace("ee", "i").replace("oo", "u").replace("ai", "e").replace("au", "o")
        sound = latin.translate(_LATIN_SOUNDS)
    else:
        sound = "".join(_INDIAN_SOUNDS.get(ord(char) & 0x7F, "") for char in word)
    # Hindi and Tamil do not write a short "a", so it is ignored after the first letter.
    # In a short word a final long "a" stays, or करना ("to do") would count as Karan.
    ending = "a" if sound.endswith("a") else ""
    sound = re.sub(r"(.)\1+", r"\1", sound[:1] + sound[1:].replace("a", ""))
    return sound if len(sound) >= 4 else sound + ending
