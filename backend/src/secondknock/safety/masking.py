"""Layer one: replace personal values with typed placeholders before an LLM sees them.

The strongest step is replacing what we already know about this customer. Patterns catch
the rest. `mask` returns a normalised copy (Hindi and Tamil digits become 0-9, invisible
characters disappear). The original message stays in our own database.

`guard.py` checks the result again. It shares no pattern with this file, on purpose.
"""

import re
import unicodedata
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field
from itertools import groupby, pairwise


@dataclass(frozen=True, slots=True)
class KnownValues:
    """What the TMS told us about this customer. The repr shows none of it."""

    name: str | None = field(repr=False)
    phone: str | None = field(repr=False)
    address_parts: tuple[str, ...] = field(repr=False)


def mask(text: str, known: KnownValues) -> str:
    text = _normalise(text)
    # Phones before links, or "900 0000012://" would lose only its second half. Links, emails
    # and UPI IDs before names, because they often contain one.
    text = _PHONE.sub("[PHONE]", text)
    text = _hide_links_and_accounts(text)
    text = _hide_known_words(text, " ".join(known.address_parts), "[ADDRESS]", strong_length=4)
    text = _hide_known_words(text, known.name or "", "[NAME]", strong_length=3)
    text = _INTRODUCED_NAME.sub(r"\1[NAME]", text)
    text = _hide_known_phone(text, known.phone or "")
    text = _hide_spoken_phone(text)
    return _hide_long_numbers(text)


# --- Normalising ---------------------------------------------------------------------

# Characters nobody sees but which break a pattern: variation selectors, the emoji keycap,
# the combining joiner and blank "letters". Category Cf covers the zero-width characters.
_INVISIBLE = {"\u034f", "\u115f", "\u1160", "\u20e3", "\u2800"} | {
    chr(code) for code in range(0xFE00, 0xFE10)
}
_O_FOR_ZERO = str.maketrans("oO", "00")


def _normalise(text: str) -> str:
    kept = []
    for char in unicodedata.normalize("NFKC", text):
        if char in _INVISIBLE or unicodedata.category(char) == "Cf":
            continue
        digit = unicodedata.digit(char, None)
        kept.append(char if digit is None else str(digit))
    return _DIGITS_AND_OS.sub(lambda m: m[0].translate(_O_FOR_ZERO), "".join(kept))


# "9OOOO OOO12": groups of digits and Os, with at least one digit somewhere.
_O_GROUP = r"(?<![^\W_])[0-9oO]+(?![^\W_])(?!['’ ]?clock)"
_DIGITS_AND_OS = re.compile(rf"(?<![^\W_])[oO]*[0-9][0-9oO]*(?![^\W_])(?:[ .\-]{{1,3}}{_O_GROUP})*")


# --- Words ---------------------------------------------------------------------------

# Python's \w does not include Hindi and Tamil vowel signs, so \b cuts words in half there.
_MARKS = "\u0300-\u036f\u0900-\u0903\u093a-\u094f\u0951-\u0957\u0962\u0963\u0980-\u0dff"
_LETTER = rf"(?:[^\W\d_]|[{_MARKS}])"
_WORD_OR_NUMBER = re.compile(rf"{_LETTER}+|\d+")


def _fold(word: str) -> str:
    """Make "RAVI", "Ravi" and "Rávi" equal."""
    decomposed = unicodedata.normalize("NFKD", word.casefold())
    return "".join(c for c in decomposed if not "\u0300" <= c <= "\u036f")


def _replace(text: str, spans: Sequence[tuple[int, int]], placeholder: str) -> str:
    for start, end in reversed(spans):
        text = text[:start] + placeholder + text[end:]
    return text


# --- Links, emails, UPI --------------------------------------------------------------

_LINK = re.compile(r"(?i)(?<!\S)\S*?(?:://|www\.|wa\.me/|[a-z0-9]\.[a-z]{2,6}/)\S*")
_PROVIDER = (
    r"(?:gmail|yahoo|ymail|hotmail|outlook|rediffmail|icloud|proton(?:mail)?"
    r"|ok(?:axis|sbi|hdfcbank|icici)|ybl|ibl|axl|apl|paytm|upi)"
)
_SPELLED_ACCOUNT = re.compile(
    rf"(?i)(?<!\S)(?:[^\s@]+ (?:dot|underscore) ){{0,3}}[^\s@]+ ?(?:@|\(at\)|\[at\]|\bat\b) ?"
    rf"{_PROVIDER}\b(?P<domain>(?: ?(?:\.|\bdot\b) ?[a-z]{{2,4}}\b)*)"
)
_ACCOUNT = re.compile(r"(?<![^\s@])[^\s@]+@(?=[^\W\d_])[\w-]+(?P<domain>(?:\.[\w-]+)*)")


def _hide_links_and_accounts(text: str) -> str:
    def placeholder(match: re.Match[str]) -> str:
        return "[EMAIL]" if match["domain"] else "[UPI]"

    text = _LINK.sub("[LINK]", text)
    return _ACCOUNT.sub(placeholder, _SPELLED_ACCOUNT.sub(placeholder, text))


# --- Known names and addresses -------------------------------------------------------

# Words that belong to any delivery chat, or to thousands of addresses. Alone they identify
# nobody and carry the meaning of the message, so they are masked only next to another
# known word: "Main Road" is hidden, "main ghar par hu" ("I am at home") is not.
_ORDINARY_WORDS = """
    one two three four five six seven eight nine ten first second third zero
    ek do teen char chaar paanch panch che chhe saat aath nau das bees sau
    main mai mein hum aap tum kal aaj parso abhi baad pehle din raat subah shaam dopahar
    haan nahi nahin theek sahi hai hain hoon raha rahi kar karo bhej bhejo aana lena lal ram
    morning afternoon evening night today tomorrow day week time slot late early
    monday tuesday wednesday thursday friday saturday sunday
    somvar mangal budh guru shukra shani ravivar raviwar
    yes okay not and the for with from near opposite behind beside next under above
    ghar office home house flat floor building tower block wing room door gate apartment
    apartments society complex residency plot shop store phase sector road street lane gali
    cross marg nagar colony vihar enclave layout lines town city village area post
    market bazaar temple mandir masjid church school college hospital station metro bank park
    north south east west new old big small lower upper green white
    order delivery deliver parcel package courier cash online payment money price
    दस एक दो तीन चार पांच सात आठ नौ लाल राम घर रोड गली नगर मार्ग पास
    வீடு தெரு நகர் சாலை
"""
_ORDINARY = frozenset(_ORDINARY_WORDS.split())
_HONORIFICS = ("ji", "jee", "bhai", "sir", "ben", "didi", "जी", "भाई")


def _hide_known_words(text: str, value: str, placeholder: str, strong_length: int) -> str:
    """Hide runs of known words.

    A strong word (long enough and not ordinary) is hidden wherever it stands as a whole
    word. A weak word is hidden only as part of a run that follows the known order.
    """
    known = [_fold(word) for word in _WORD_OR_NUMBER.findall(_normalise(value))]
    neighbours = set(pairwise(known))
    strong = {w for w in known if w not in _ORDINARY and len(w) >= strong_length and w.isalpha()}
    strong |= {w for w in known if not w.isascii() and len(w) >= strong_length} - _ORDINARY
    glued = {a + b for a, b in neighbours if len(a + b) >= 5 and (a + b).isalpha()}
    glued |= {word + suffix for word in strong for suffix in _HONORIFICS}
    by_spelling = {word: word for word in [*glued, *known]}
    by_sound = {sound: word for word in known for sound in _sounds(word) if sound}
    strong |= glued

    def lookup(token: str) -> str | None:
        folded = _fold(token)
        if folded in by_spelling:
            return folded
        for sound in _sounds(folded):
            word = by_sound.get(sound)
            if word is not None and word.isascii() != folded.isascii():
                return word
        return None

    spans: list[tuple[int, int]] = []
    run: list[tuple[str, int, int]] = []

    def close_run() -> None:
        words = [word for word, _, _ in run]
        has_letters = any(not word.isdigit() for word in words)
        if strong.intersection(words) or (len(words) > 1 and has_letters):
            spans.append((run[0][1], run[-1][2]))
        run.clear()

    for match in _WORD_OR_NUMBER.finditer(text):
        word = lookup(match[0])
        if run and (word is None or (run[-1][0], word) not in neighbours):
            close_run()
        if word is not None:
            run.append((word, match.start(), match.end()))
    close_run()
    return _replace(text, spans, placeholder)


_INTRODUCED_NAME = re.compile(
    rf"(?i)((?:my name is|mera na+m|मेरा नाम|என் பெயர்)\s*[:\-]?\s+)"
    rf"(?!(?:hai|kya|mat|nahi|not|है|मत|नहीं|क्या)(?!{_LETTER})){_LETTER}+"
    rf"(?:\s+(?!(?:hai|hain|hu|hoon|h|aur|and|from|है|हैं|और)(?!{_LETTER})){_LETTER}+)?"
)


# --- One name, several scripts -------------------------------------------------------

# Rewrites that make common spellings of one sound equal. Tamil writes k and g, t and d,
# p and b with one letter, so those pairs are merged for every script.
_SAME_SOUND = [
    (re.compile(pattern), sound)
    for pattern, sound in (
        (r"zh", "l"),
        (r"ee", "i"),
        (r"oo", "u"),
        (r"ph|f|bh|b", "p"),
        (r"x", "ks"),
        (r"sh|ch|c(?=[ei])|j|z", "s"),
        (r"th|dh|d", "t"),
        (r"kh|gh|g|q|ck|c", "k"),
        (r"w", "v"),
        (r"m(?=p)", "n"),
        (r"(?<!^)a", ""),
        (r"(.)\1+", r"\1"),
    )
]
_LONG_VOWELS = {"AA": "a", "II": "i", "UU": "u", "EE": "e", "OO": "o"}


def _sounds(word: str) -> set[str]:
    """Return rough sound keys: "Ravi", "रवि" and "ரவி" share one.

    A final "a" is kept, because it separates करन (Karan) from करना (to do). Latin spelling
    hides that for names such as Krishna (कृष्ण), so a longer Latin word also gets the key
    without it. A short one does not: Isha would become इस ("this").
    """
    latin = word if word.isascii() else _romanise(word)
    key = latin
    for pattern, sound in _SAME_SOUND:
        key = pattern.sub(sound, key)
    if len(latin) < 2 or not latin.endswith("a"):
        return {key}
    return {key, key + "a"} if word.isascii() and len(key) >= 4 else {key + "a"}


def _romanise(word: str) -> str:
    """Read the sound from the Unicode name, such as "TAMIL VOWEL SIGN II"."""
    latin = []
    for char in word:
        name = unicodedata.name(char, "")
        sound = name.rpartition(" ")[2]
        if name.endswith("VOCALIC R"):
            latin.append("ri")
        elif name.endswith(("ANUSVARA", "CANDRABINDU")):
            latin.append("n")
        elif sound == "CA":
            latin.append("s")  # Tamil writes s and ch with this letter.
        elif " VOWEL SIGN " in name or sound in _LONG_VOWELS or sound in {"A", "AI", "AU"}:
            latin.append(_LONG_VOWELS.get(sound, sound.lower()))
        elif " LETTER " in name:
            latin.append(sound.lower().removesuffix("a") if len(sound) > 1 else sound.lower())
    return "".join(latin)


# --- Phones --------------------------------------------------------------------------

# An Indian mobile with any punctuation or spaces between its digits, after normalising.
_GAP = r"[\W_]*+"
_PHONE = re.compile(
    rf"(?<!\d)(?:\+?(?:0{_GAP}){{0,2}}9{_GAP}1{_GAP}|0{_GAP})?[6-9](?:{_GAP}\d){{9}}(?!\d)"
)

_DIGIT_WORDS = {
    word: digit
    for digit, words in {
        "0": "zero shunya shoonya sunya jero oh शून्य जीरो ज़ीरो பூஜ்யம் பூஜ்ஜியம் poojyam",
        "1": "one ek एक वन ஒன்று ஒண்ணு onnu ondru",
        "2": "two do दो टू இரண்டு ரெண்டு rendu irandu",
        "3": "three teen tin तीन थ्री மூன்று மூணு moonu moondru",
        "4": "four char chaar चार फोर फ़ोर நான்கு நாலு naalu nalu",
        "5": "five paanch panch पांच पाँच फाइव ஐந்து அஞ்சு anju ainthu",
        "6": "six che chhe chhah छह छः छे सिक्स ஆறு aaru aru",
        "7": "seven saat सात सेवन ஏழு ezhu elu",
        "8": "eight aath आठ एट எட்டு ettu",
        "9": "nine nau नौ नाइन ஒன்பது ஒம்பது onbathu ombathu ombodhu",
    }.items()
    for word in unicodedata.normalize("NFKC", words).split()
}
_TENS = {
    "twenty": 2,
    "thirty": 3,
    "forty": 4,
    "fifty": 5,
    "sixty": 6,
    "seventy": 7,
    "eighty": 8,
    "ninety": 9,
}
_REPEATS = {"double": 2, "dubble": 2, "डबल": 2, "triple": 3, "ट्रिपल": 3}


@dataclass(frozen=True, slots=True)
class _Number:
    """Digits written as figures or as words, and where they stand in the text."""

    digits: str
    start: int
    end: int
    position: int
    spoken: bool


def _numbers(text: str) -> Iterator[_Number]:
    tokens = [(m[0].casefold(), m.start(), m.end()) for m in _WORD_OR_NUMBER.finditer(text)]
    for position, (token, start, end) in enumerate(tokens):
        following = tokens[position + 1][0] if position + 1 < len(tokens) else ""
        spoken = True
        if token.isdigit():
            digits, spoken = token, False
        elif token in _TENS:
            digits = str(_TENS[token]) + ("" if following in _DIGIT_WORDS else "0")
        elif token in _REPEATS and (following in _DIGIT_WORDS or following.isdigit()):
            digits = _DIGIT_WORDS.get(following, following[:1]) * (_REPEATS[token] - 1)
        elif token in _DIGIT_WORDS:
            digits = _DIGIT_WORDS[token]
        else:
            continue
        yield _Number(digits, start, end, position, spoken)


def _hide_known_phone(text: str, phone: str) -> str:
    """Find the customer's own number even when words stand between its parts."""
    wanted = re.sub(r"\D", "", _normalise(phone))[-10:]
    if len(wanted) < 10:
        return text
    numbers = list(_numbers(text))
    owner = [number for number in numbers for _ in number.digits]
    digits = "".join(number.digits for number in numbers)
    spans = [(owner[m.start()].start, owner[m.end() - 1].end) for m in re.finditer(wanted, digits)]
    return _replace(text, spans, "[PHONE]")


def _hide_spoken_phone(text: str) -> str:
    """Hide eight or more digits in a row when at least one is a word: "nau ek do ..."."""
    spans = []
    # Position minus index is constant while numbers follow each other without a gap.
    numbered = enumerate(_numbers(text))
    for _, group in groupby(numbered, key=lambda pair: pair[1].position - pair[0]):
        run = [number for _, number in group]
        if any(n.spoken for n in run) and sum(len(n.digits) for n in run) >= 8:
            spans.append((run[0].start, run[-1].end))
    return _replace(text, spans, "[PHONE]")


# --- Every other long number ---------------------------------------------------------

_AMOUNT = re.compile(
    r"(?i)(?:₹|\brs\.?|\binr) ?(?P<before>\d[\d,]*+(?:\.\d\d?)?)"
    r"|(?<![\d,])(?P<after>\d[\d,]*+) ?(?:rs\b|rupees?\b|rupa?[iy]e\b|/-|रुपये|रुपए|ரூபாய்)"
)
_GLUED_ID = re.compile(r"(?<![A-Za-z0-9])(?=[A-Za-z]*[0-9])[A-Za-z0-9]{5,}")
_DATE_OR_TIME = re.compile(r"\d{1,2}(?: ?[-:./] ?\d{1,2}){1,3}(?:\d\d)?")
_PINCODE = re.compile(r"[1-9]\d\d[ -]?\d{3}")
# A comma followed by a space ends a number: "order 12345, 4 baje" keeps its time.
_NUMBER_RUN = re.compile(r"\d(?:(?:[^\w,;]|_|,(?=\d))*+\d)*+")


def _hide_long_numbers(text: str) -> str:
    """Replace every number of four or more digits, with a type that keeps the meaning."""

    def amount(match: re.Match[str]) -> str:
        return match[0] if _digit_count(match[0]) < 4 else "[AMOUNT]"

    def glued(match: re.Match[str]) -> str:
        has_letter = not match[0].isdigit()
        return "[ID]" if has_letter and re.search(r"\d{4}", match[0]) else match[0]

    def run(match: re.Match[str]) -> str:
        if _digit_count(match[0]) < 4:
            return match[0]
        if _PINCODE.fullmatch(match[0]):
            return "[PINCODE]"
        if _DATE_OR_TIME.fullmatch(match[0]):
            return "[DATE_OR_TIME]"
        national = re.sub(r"\D", "", match[0]).removeprefix("0")
        return "[PHONE]" if len(national) == 10 and match[0][0] == "0" else "[NUMBER]"

    return _NUMBER_RUN.sub(run, _GLUED_ID.sub(glued, _AMOUNT.sub(amount, text)))


def _digit_count(text: str) -> int:
    return sum(char.isdigit() for char in text)
