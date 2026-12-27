"""Turn a raw message into words the rules can compare.

Customers type the same thing with different scripts, digits, spacing, hidden characters
and spellings. All of that is removed here, so no other module has to think about it.
"""

import re
import unicodedata
from collections.abc import Collection
from dataclasses import dataclass, field
from itertools import pairwise

from secondknock.understanding import vocabulary
from secondknock.understanding.indic_forms import joined_verbs, plain_request
from secondknock.understanding.indic_times import usual_times
from secondknock.understanding.phrasing import plainer
from secondknock.understanding.spoken import dates_in_digits, hours_in_digits
from secondknock.understanding.times import (
    MONTHS,
    dates_as_words,
    days_in_words,
    hours_as_slots,
    is_calendar,
    without_hours,
)

FILLER = "_"

_VARIATION_MARKS = {"\u034f", *(chr(c) for c in range(0xFE00, 0xFE10))}
_NUKTA = "\u093c"
_CHANDRABINDU, _ANUSVARA = "\u0901", "\u0902"
# Some keyboards write "हाँ" with the vowel of "ऑ": "हाॅं" and "हॉं".
_OPEN_A = re.compile("(?:\u093e\u0945|\u0945\u093e|\u0949)(?=\u0902)")
# NFKC writes these two Arabic signs out as whole phrases, so 500 of them become 9,000
# letters. No supported language uses them.
_PHRASE_SIGNS = str.maketrans("\ufdfa\ufdfb", "  ")
_APOSTROPHES = str.maketrans("", "", "'’‘`´")
# "He'll be home": without the apostrophe this would be "hell".
_WILL = re.compile(r"(?<=[a-z])['’`´]ll(?![a-z])")
# The Hindi word for a discount also means "left out": "ek ank chhoot gaya".
_LEFT_OUT = re.compile(r"(?:ch+h*oo?t+|ch+hut+|छूट)(?= (?:ga?ya|ga[iy]i|गया|गई|गयी)(?!\w))")
_THREE_OR_MORE = re.compile(r"([a-z])\1{2,}")
_SPACED_STOP = re.compile(r"(?<!\w)s[\W_]{1,3}t[\W_]{1,3}o[\W_]{1,3}p(?!\w)")
_SENTENCE_MARKS = frozenset('.,!?;:|।॥\n…–—()[]"“”')
_EMOJI_WORDS = frozenset("👍👌✅🆗👎❌")


def word_set(text: str) -> frozenset[str]:
    """Let long word lists be written as plain text."""
    return frozenset(text.split())


def clean(text: str) -> str:
    """Remove what the customer cannot see and use ASCII digits. Keeps case and script."""
    kept: list[str] = []
    for char in unicodedata.normalize("NFKC", text.translate(_PHRASE_SIGNS)):
        category = unicodedata.category(char)
        if category in ("Cf", "Cs") or char in _VARIATION_MARKS:
            continue
        if category == "Nd":
            kept.append(str(unicodedata.decimal(char)))
        elif char in "\n\r\u2028\u2029":
            kept.append("\n")
        elif category in ("Cc", "Zs"):
            kept.append(" ")
        else:
            kept.append(char)
    # Removing hidden characters can bring a letter and its mark together again.
    joined = unicodedata.normalize("NFKC", "".join(kept))
    return re.sub(r" *\n[ \n]*", "\n", re.sub(r" +", " ", joined)).strip()


def fold(text: str) -> str:
    """Return `clean` text without case, optional Hindi dots, or stretched letters."""
    folded = _WILL.sub(" will", clean(clean(text).casefold())).translate(_APOSTROPHES)
    folded = unicodedata.normalize("NFD", folded).replace(_NUKTA, "")
    folded = unicodedata.normalize("NFC", folded).replace(_CHANDRABINDU, _ANUSVARA)
    folded = _OPEN_A.sub("\u093e", folded)
    return _SPACED_STOP.sub(" stop ", _THREE_OR_MORE.sub(r"\1", folded))


def is_word_char(char: str) -> bool:
    # Hindi and Tamil vowel signs are marks, which `\w` does not match.
    return unicodedata.category(char)[0] in "LMN"


def folded_set(text: str) -> frozenset[str]:
    """Like `word_set`, for words that are compared with what a customer typed."""
    return word_set(fold(text))


def split_words(folded: str) -> list[str]:
    spaced = "".join(
        f" {c} "
        if c in _EMOJI_WORDS
        else c
        if is_word_char(c)
        else " percent "
        if c == "%"
        else " "
        for c in folded
    )
    return spaced.split()


def _table(source: str) -> dict[str, str]:
    table: dict[str, str] = {}
    for line in source.strip().splitlines():
        meaning, _, spellings = line.partition(":")
        for spelling in fold(spellings).split():
            table.setdefault(spelling, meaning)
    return table


ENGLISH = _table(vocabulary.ENGLISH)
HINDI = _table(vocabulary.HINDI)
TAMIL = _table(vocabulary.TAMIL)
# A month without a readable day is "far": a time that the rules cannot settle.
_ALL = {**dict.fromkeys(MONTHS, "far"), **TAMIL, **HINDI, **ENGLISH}
_EXACT = {word: meaning for word, meaning in _ALL.items() if not word.endswith("*")}
# A Tamil word that ends in a bare consonant loses the dot when an ending is added.
_STEMS = {
    word[:-1].removesuffix("\u0bcd"): meaning
    for word, meaning in _ALL.items()
    if word.endswith("*")
}
_MEANINGS = frozenset(_ALL.values())
_LONGEST_STEM = max(map(len, _STEMS))

# Long words that are worth recognising with a typing mistake in them.
_TYPO_TARGETS = word_set(
    """tomorrow morning afternoon evening monday tuesday wednesday thursday friday saturday
    sunday yesterday cancel deliver delivery discount payment address parcel dopahar"""
)
_TYPO_LENGTH = 5


def edits(a: str, b: str, limit: int) -> int:
    """Edit distance where swapping two neighbouring letters counts as one mistake."""
    if abs(len(a) - len(b)) > limit:
        return limit + 1
    before: list[int] = []
    previous = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        row = [i]
        for j, y in enumerate(b, 1):
            cost = min(previous[j] + 1, row[j - 1] + 1, previous[j - 1] + (x != y))
            if i > 1 and j > 1 and x == b[j - 2] and a[i - 2] == y:
                cost = min(cost, before[j - 2] + 1)
            row.append(cost)
        before, previous = previous, row
    return previous[-1]


def _without_typo(word: str) -> str | None:
    """Find the one word this is a typing mistake of. A tie means we do not know."""
    if not _TYPO_LENGTH <= len(word) <= 12 or not (word.isascii() and word.isalpha()):
        return None
    limit = 2 if len(word) >= 8 else 1
    best, found = limit + 1, set[str]()
    for target in _TYPO_TARGETS:
        # Names such as Sundar and Mondal are one letter from a weekday.
        if target[0] != word[0] or (target.endswith("day") and not word.endswith("ay")):
            continue
        distance = edits(word, target, limit)
        if distance < best:
            best, found = distance, {target}
        elif distance == best and distance <= limit:
            found.add(target)
    return found.pop() if len(found) == 1 else None


def meaning_of(word: str) -> str | None:
    """Return the meaning of one folded word, or None if the rules do not know it."""
    if word in _EXACT:
        return _EXACT[word]
    for length in range(min(len(word), _LONGEST_STEM), 1, -1):
        if word[:length] in _STEMS:
            return _STEMS[word[:length]]
    fixed = _without_typo(word)
    return _EXACT[fixed] if fixed else None


def spellings_of(wanted: Collection[str]) -> dict[str, str]:
    """Every spelling of these meanings. Of a word with many endings, the part they share."""
    return {word: meaning for word, meaning in (_STEMS | _EXACT).items() if meaning in wanted}


def is_unknown(token: str) -> bool:
    return token.startswith("?")


def _token(word: str) -> tuple[str, bool]:
    """Return the token and whether it is filler. Unknown words are marked with `?`."""
    if is_calendar(word):
        return word, False
    meaning = meaning_of(word)
    if meaning is None:
        return f"?{word}", False
    if meaning == FILLER:
        return word, True
    return meaning, False


def _phrase_token(word: str) -> tuple[str, bool]:
    """Like `_token`, but phrases may also use the name of a meaning, such as "sendback"."""
    if meaning_of(word) is None and word in _MEANINGS:
        return word, False
    return _token(word)


def _phrase_table() -> tuple[dict[tuple[str, ...], str], dict[tuple[str, ...], str]]:
    every: dict[tuple[str, ...], str] = {}
    without_filler: dict[tuple[str, ...], str] = {}
    for line in vocabulary.PHRASES.strip().splitlines():
        meaning, _, phrases = line.partition(":")
        for phrase in phrases.split("|"):
            tokens = [_phrase_token(word) for word in split_words(fold(phrase))]
            key = tuple(token for token, _ in tokens)
            every.setdefault(key, meaning)
            if not any(filler for _, filler in tokens):
                without_filler.setdefault(key, meaning)
    return every, without_filler


_PHRASES, _PLAIN_PHRASES = _phrase_table()
_LONGEST_PHRASE = max(map(len, _PHRASES))


def _merge(tokens: list[tuple[str, bool]], table: dict[tuple[str, ...], str]) -> list[str]:
    """Replace known phrases by their meaning, longest first, and drop filler."""
    merged: list[str] = []
    i = 0
    while i < len(tokens):
        for size in range(min(_LONGEST_PHRASE, len(tokens) - i), 1, -1):
            meaning = table.get(tuple(token for token, _ in tokens[i : i + size]))
            if meaning is not None:
                if meaning != FILLER:
                    merged.append(meaning)
                i += size
                break
        else:
            token, filler = tokens[i]
            if not filler:
                merged.append(token)
            i += 1
    return merged


def meanings(words: list[str]) -> list[str]:
    once = _merge([_token(word) for word in words], _PHRASES)
    # "bhej bhi do" becomes a known phrase only after the filler in it is gone.
    return _merge([(token, False) for token in once], _PLAIN_PHRASES)


# A Hindi or Tamil sentence ends with its verb, and people often type no full stop.
_VERB_ENDINGS = word_set(
    """hai tha did came kiya will karo dena aana jao send sendback nocome nocall nodo nosend
    notdo nocomeplease maaten venam nocash noproblem neverordered"""
)
_AFTER_VERB = _VERB_ENDINGS | word_set("nahi mat venam illa kya do fine correct tell")
_CONJUNCTIONS = word_set("but and so else")
_ENGLISH_REQUESTS = word_set("come bring")
_ENGLISH_NEGATIONS = word_set("no not dont didnt cant")
_FINISHED = word_set("unavailable nocash came was didnt dont cant not yesterday")
TIME_WORDS = word_set(
    """today tomorrow kal parso day_after three_days monday tuesday wednesday thursday friday night
    saturday sunday morning afternoon evening tonight hour_morning hour_afternoon
    hour_evening"""
)


def is_time_word(word: str) -> bool:
    """True for a meaning that names a day or a part of the day, and for a calendar date."""
    return word in TIME_WORDS or is_calendar(word)


def _spells_a_time(word: str) -> bool:
    return is_calendar(word) or meaning_of(word) in TIME_WORDS


@dataclass(frozen=True, slots=True)
class Clause:
    """A few words that belong together."""

    words: tuple[str, ...]
    question: bool = False
    # True when nothing separates it from the clause before: the break is our guess.
    guessed: bool = False


@dataclass(frozen=True, slots=True)
class Sentence:
    """Words between two punctuation marks or conjunctions."""

    words: tuple[str, ...]
    clauses: tuple[Clause, ...]
    question: bool = False


def _cut_points(words: list[str]) -> list[int]:
    cuts = []
    start = 0
    for i in range(1, len(words)):
        last, word = words[i - 1], words[i]
        verb_ended = last in _VERB_ENDINGS or (
            last in _AFTER_VERB and i - 1 > start and words[i - 2] in _VERB_ENDINGS
        )
        new_request = (
            word in _ENGLISH_REQUESTS
            and last not in _ENGLISH_NEGATIONS
            and not _FINISHED.isdisjoint(words[start:i])
        )
        # "cash ready hai | aa jao" is two sentences, "bhejna hai" is one.
        fresh_verb = last in ("hai", "tha") and word in ("aana", "send", "dena")
        if verb_ended and last in ("nahi", "mat") and word in ("want", "take"):
            # "Order nahi kiya, mujhe nahi chahiye": this "nahi" opens the second half.
            cuts.append(i - 1)
            start = i - 1
        elif (verb_ended and (fresh_verb or word not in _AFTER_VERB)) or new_request:
            cuts.append(i)
            start = i
    return cuts


def _sentence(words: list[str], question: bool) -> Sentence:
    asks = question or "kya" in words
    bounds = [0, *_cut_points(words), len(words)]
    clauses = tuple(
        Clause(tuple(w for w in words[a:b] if w not in ("hai", "do")), asks, a > 0)
        for a, b in pairwise(bounds)
    )
    return Sentence(
        tuple(w for w in words if w not in ("hai", "do")),
        tuple(clause for clause in clauses if clause.words),
        asks,
    )


def _split_at_conjunctions(words: list[str]) -> list[list[str]]:
    parts: list[list[str]] = [[]]
    for word in words:
        if word not in _CONJUNCTIONS:
            parts[-1].append(word)
            continue
        if word == "else" and parts[-1] and is_time_word(parts[-1][-1]):
            # "aaj nahi to kal": the "nahi" belongs to the day before it.
            parts[-1].append("nahi")
        parts.append([word] if word == "else" else [])
    return [part for part in parts if part]


# "Sat" and "sun" are other words too, so they need a part of the day beside them.
_SHORT_WEEKEND = re.compile(r"(?<!\w)(on |this |coming )?(sat|sun)(?!\w)(?= ?,? ?(\w+)?)")


def _weekend(match: re.Match[str]) -> str:
    before, day, after = match.groups()
    if before or (after and _spells_a_time(after)):
        return f"{before or ''}{'saturday' if day == 'sat' else 'sunday'}"
    return match[0]


# "மான்" is "Mon" in Tamil letters, and also a deer. Before a part of the day it is Monday.
_TAMIL_MON = re.compile(r"(?<!\S)(?:மான்|மன்)(?= (?:\d|காலை|மதிய|சாய|மாலை|ஈவ்னிங்|மார்னிங்))")

# In "budh ko" and "बुध शाम" the "var" is left out. Alone they are a name or a part of a street.
_SHORT_WEEKDAY = re.compile(
    r"(?<![\w\u0900-\u097f])(budh|mangal|shukra|shani|guru|som|बुध|मंगल|शुक्र|शनि)"
    r"(?= (?:ko|ki|के|को|की|subah|dopahar|shaam|sham|सुबह|दोपहर|शाम)(?![\w\u0900-\u097f]))"
)
_WEEKDAYS_IN_SHORT = {
    "budh": "wednesday",
    "mangal": "tuesday",
    "shukra": "friday",
    "shani": "saturday",
    "guru": "thursday",
    "som": "monday",
    "बुध": "wednesday",
    "मंगल": "tuesday",
    "शुक्र": "friday",
    "शनि": "saturday",
}


# "Ab aur message nahi" has no verb and means "send no more". Its "aur" would cut it in two. In "na
# call aaya aur koi message nahi" the same words tell what did not come.
_HINDI_LETTER = r"\w\u0900-\u097f"
_NO_MORE_IN_HINDI = re.compile(
    rf"(?<![{_HINDI_LETTER}])(?:(?:ab|अब|aage se|आगे से|bas|बस) (?:(?:aur|और) )?|(?:aur|और) )"
    r"(?:(?:koi|कोई|bhi|भी) )*(?:messages?|msgs?|sms|मैसेज|मेसेज|मैसेजेस|संदेश|एसएमएस)"
    r" (?:nahi|nahin|nhi|नहीं|नही)"
    rf"(?= *(?:$|[,.!;।\n]|(?:please|pls|plz|ji|thanks|जी|प्लीज)(?![{_HINDI_LETTER}])))"
)
_SOMETHING_CAME = re.compile(
    rf"(?<![{_HINDI_LETTER}])(?:aaya|aya|aayi|ayi|aaye|mila|mili|kiya|kia|tha|thi|call|phone"
    rf"|आया|आयी|आई|आए|मिला|मिली|किया|था|थी|कॉल|फोन)(?![{_HINDI_LETTER}])"
)


# "Guard ke paas chor do" asks to leave it there. The same letters are a thief: "tum chor ho".
_LEAVE = re.compile(
    rf"(?<![{_HINDI_LETTER}])(?:(?:chhor|chhorr|chorr)(?= )|cho+r(?= (?:do|dena|dene|dijiye"
    r"|dijiyega|dijie|dijiega|de|dein|den|diya|diye|dete|doge|denge|dunga|sakte|ke ja|kar ja"
    rf"|jana|jaana|jao|jaiye)(?![{_HINDI_LETTER}])))"
)
_LEAVE_IT = re.compile(rf"(?<![{_HINDI_LETTER}])ch+oro(?![{_HINDI_LETTER}])")


def _with_a_verb(folded: str) -> str:
    if _SOMETHING_CAME.search(folded):
        return folded
    return _NO_MORE_IN_HINDI.sub(" message mat bhejna ", folded)


def _pieces(text: str, *, for_a_wish: bool = False) -> list[tuple[str, bool]]:
    """Cut at punctuation marks. The second value is True for a question."""
    folded = _with_a_verb(_LEFT_OUT.sub("missed", fold(text)))
    folded = usual_times(joined_verbs(_LEAVE_IT.sub("chhodo", _LEAVE.sub("chhod", folded))))
    if for_a_wish:
        folded = plainer(plain_request(folded))
    folded = hours_in_digits(dates_in_digits(folded))
    folded = _SHORT_WEEKEND.sub(_weekend, folded)
    folded = _TAMIL_MON.sub("monday", folded)
    folded = _SHORT_WEEKDAY.sub(lambda match: _WEEKDAYS_IN_SHORT[match[1]], folded)
    folded = dates_as_words(days_in_words(folded), _spells_a_time)
    folded = hours_as_slots(folded, _spells_a_time)
    pieces: list[tuple[str, bool]] = []
    start = 0
    for i, char in enumerate(folded):
        if char in _SENTENCE_MARKS:
            pieces.append((folded[start:i], char == "?"))
            start = i + 1
    pieces.append((folded[start:], False))
    return pieces


def sentences(text: str) -> tuple[Sentence, ...]:
    """Split a message into sentences and clauses made of meanings, not spellings."""
    result: list[Sentence] = []
    for piece, question in _pieces(text, for_a_wish=True):
        for words in _split_at_conjunctions(meanings(split_words(piece))):
            sentence = _sentence(words, question)
            if sentence.words:
                result.append(sentence)
    return tuple(result)


@dataclass(frozen=True, slots=True)
class Typed:
    """The words of one sentence as they were typed, only folded.

    A `Sentence` leaves out filler. That is right for finding a wish, but "yes, I already got
    it" is filler after the yes, so checks that must be sure look at every word.
    """

    words: tuple[str, ...]
    question: bool = False
    # The sentence before it in the same message.
    previous: "Typed | None" = field(default=None, compare=False, repr=False)

    @property
    def meanings(self) -> tuple[str, ...]:
        return tuple(w for w in meanings(list(self.words)) if w not in ("hai", "do"))


def typed_sentences(text: str) -> tuple[Typed, ...]:
    result: list[Typed] = []
    for piece, question in _pieces(text):
        parts: list[list[str]] = [[]]
        for word in split_words(piece):
            if meaning_of(word) in _CONJUNCTIONS:
                parts.append([])
            else:
                parts[-1].append(word)
        for part in filter(None, parts):
            result.append(Typed(tuple(part), question, result[-1] if result else None))
    return tuple(result)


_YES_WORDS = frozenset({"yes", "fine", "correct", "sure"})


def follows_a_yes(part: Typed) -> bool:
    """A sentence before it holds a yes. Whether it is one to our question, others decide."""
    before = part.previous
    while before is not None:
        if not before.question and any(meaning_of(word) in _YES_WORDS for word in before.words):
            return True
        before = before.previous
    return False


def without_times(folded: str) -> str:
    """Remove clock times, so the digits left over can be checked for addresses."""
    return without_hours(folded, _spells_a_time)
