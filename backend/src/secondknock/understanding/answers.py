"""Does a message say yes to what we have just shown?

A yes starts a courier action, so every word of the message must be known here, and must be
harmless beside this question. That is a small world: people agree, repeat what we showed, say
who will be at home, or say thank you. `everyday.py` holds those words, and `sounds.py` finds them
in any spelling.

One unknown word is enough to say "not sure". Then `agreement.py` and the LLM get their turn, or
we ask again, which costs one message.
"""

import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, timedelta

from secondknock.contracts import Slot, TemplateRef, WriteOp
from secondknock.understanding import everyday, everyday_latin, indic_forms
from secondknock.understanding.complaints import without_grumbling
from secondknock.understanding.dates import nearest_date
from secondknock.understanding.indic_forms import agrees_politely, expects_a_visit, says_yes_but
from secondknock.understanding.optout import asks_to_stop, without_stop
from secondknock.understanding.sounds import hindi_key, is_shortened, tamil_key
from secondknock.understanding.times import calendar_parts, is_calendar
from secondknock.understanding.words import (
    TIME_WORDS,
    Typed,
    edits,
    fold,
    meaning_of,
    split_words,
    typed_sentences,
)
from secondknock.understanding.yes import has_doubtful_sign, only_if

# --- what we showed --------------------------------------------------------------------

_OPS = {
    "detail_address": WriteOp.ADDRESS,
    "detail_address_part": WriteOp.ADDRESS,
    "detail_prepaid": WriteOp.PREPAID,
    "detail_reattempt": WriteOp.REATTEMPT,
    "detail_return": WriteOp.RTO,
}


@dataclass(frozen=True, slots=True)
class Shown:
    """The actions in our question "Shall I do this?"."""

    ops: frozenset[WriteOp]
    day: date | None = None
    slot: Slot | None = None
    # The words of the new address, so that "yes, 46-A is right" repeats and adds nothing.
    address: frozenset[str] = frozenset()


def what_we_showed(question: Sequence[TemplateRef]) -> Shown | None:
    """None if our last message did not ask for a yes."""
    refs = {ref.key: ref.params for ref in question}
    ops = frozenset(op for key, op in _OPS.items() if key in refs)
    if "confirm" not in refs or not ops:
        return None
    booking = refs.get("detail_reattempt")
    whole = refs.get("detail_address", {})
    address = refs.get("detail_address_part", whole).get("address", "")
    return Shown(
        ops,
        day=date.fromisoformat(booking["date"]) if booking else None,
        slot=Slot(booking["slot"]) if booking else None,
        address=frozenset(split_words(fold(address))),
    )


# --- the words -------------------------------------------------------------------------


def _table(source: str) -> dict[str, str]:
    table: dict[str, str] = {}
    for line in source.strip().splitlines():
        tag, _, words = line.partition(":")
        for word in fold(words).split():
            table.setdefault(word, tag)
    return table


def _by_key(table: Mapping[str, str], key: Callable[[str], str]) -> dict[str, str]:
    """Without the keys of two words that do different things, such as "aama" and "amma"."""
    tags: dict[str, set[str]] = {}
    for word, tag in table.items():
        tags.setdefault(key(word), set()).add(tag)
    for found in tags.values():
        if "small" in found:
            # Both are small talk, and the older list comes first.
            found.discard("talk")
    return {said: tag for said, (tag, *others) in tags.items() if not others}


_ENGLISH = _table(everyday.ENGLISH + everyday_latin.ENGLISH)
_HINDI = _table(everyday.HINDI + everyday_latin.HINDI + indic_forms.HINDI)
_TAMIL = _table(everyday.TAMIL + indic_forms.TAMIL)
_HINDI_KEYS = _by_key(_HINDI, hindi_key)
_TAMIL_KEYS = _by_key(_TAMIL, tamil_key)
# Only for these it is worth guessing which vowels were left out: "krdo", "thk", "bhjdo".
_WORTH_GUESSING = frozenset({"yes", "fine", "go", "bring", "thanks"})
_SHORTEST_TYPO = 5
_HAS_TAMIL = range(0x0B80, 0x0C00)


def speaks_tamil(words: Sequence[str]) -> bool:
    """Tamil rather than Hindi. Some spellings are in both, so all the other words decide."""
    if any(ord(char) in _HAS_TAMIL for word in words for char in word):
        return True
    others = [word for word in words if word not in _ENGLISH]
    hindi = sum(word in _HINDI or hindi_key(word) in _HINDI_KEYS for word in others)
    tamil = sum(
        word in _TAMIL or tamil_key(word) in _TAMIL_KEYS or agrees_politely(word) for word in others
    )
    return tamil > hindi


def everyday_tag(word: str, tamil: bool) -> str | None:
    """What a folded word does beside a yes, see `everyday.py`. None if we do not know it."""
    if tamil and word in _TAMIL:
        return _TAMIL[word]
    if agrees_politely(word):
        return "fine"
    if word in _ENGLISH:
        return _ENGLISH[word]
    hindi_way = (_HINDI, _HINDI_KEYS, hindi_key)
    tamil_way = (_TAMIL, _TAMIL_KEYS, tamil_key)
    ways = (tamil_way, hindi_way) if tamil else (hindi_way, tamil_way)
    for exact, _, _ in ways:
        if word in exact:
            return exact[word]
    for _, by_key, key in ways:
        if key(word) in by_key:
            return by_key[key(word)]
    if tamil and (tag := _without_ending(word)):
        return tag
    if meaning_of(word) is not None or not (word.isascii() and word.isalpha()):
        # The vocabulary knows it, and it is no friendly word.
        return None
    for _, by_key, key in ways:
        said = key(word)
        found = {tag for full, tag in by_key.items() if is_shortened(said, full)}
        if len(found) == 1 and found <= _WORTH_GUESSING:
            return found.pop()
    if len(word) < _SHORTEST_TYPO:
        return None
    near = {
        tag
        for full, tag in _ENGLISH.items()
        if len(full) >= _SHORTEST_TYPO and full[0] == word[0] and edits(word, full, 1) <= 1
    }
    return near.pop() if len(near) == 1 else None


# Tamil adds "please" and "also" to the end of a word: "seringa" and "ammaavum".
_POLITE_ENDING = ("nka",)
_ALSO = ("vum", "yum", "um")
_SHORTEST_STEM = 3
_TAKES_A_POLITE_ENDING = frozenset(
    ("yes", "fine", "be", "person", "you", "nahi", "unwanted", "small", "thanks")
)


def _without_ending(word: str) -> str | None:
    said = tamil_key(word)
    for endings, tags in (
        (_POLITE_ENDING, _TAKES_A_POLITE_ENDING),
        (_ALSO, {"person", "you", "small", "trouble"}),
    ):
        for ending in endings:
            stem = said.removesuffix(ending)
            if stem != said and len(stem) >= _SHORTEST_STEM and _TAMIL_KEYS.get(stem) in tags:
                return _TAMIL_KEYS[stem]
    for case in _CASES:
        if said.endswith(case) and tamil_key(said.removesuffix(case)) in _THINGS:
            return _TAMIL_KEYS.get(tamil_key(said.removesuffix(case)))
    return None


# "To the address" and "in the evening" are one word each. Only for things: "avarukku" gives the
# parcel to somebody else.
_CASES = ("ku", "uku", "la", "ila", "ai")
_NAMES_OF_THINGS = (
    "address mugavari parcel order time neram delivery number online upi gpay payment"
)
_THINGS = frozenset(map(tamil_key, _NAMES_OF_THINGS.split()))


_LONG_ENOUGH = 5


@dataclass(frozen=True, slots=True)
class _Word:
    text: str
    tag: str | None
    # In every spelling that sounds the same.
    sounds: frozenset[str]

    @classmethod
    def of(cls, text: str, tag: str | None = None, *, in_pattern: bool = False) -> "_Word":
        keys = {f"hi {hindi_key(text)}"}
        # A short word in Latin letters may be Hindi, and its Tamil key would fit too much.
        if in_pattern or len(text) >= _LONG_ENOUGH or not text.isascii():
            keys.add(f"ta {tamil_key(text)}")
        return cls(text, tag, frozenset(keys))


# --- words that mean something together ------------------------------------------------

# In a pattern, a word without a tag stands for itself, and an empty text for any with this tag.
type _Pattern = tuple[_Word, ...]
_ANY_SMALL = _Word("~", None, frozenset())
_STRANGE = _Word("?", None, frozenset())
_END = _Word("$", None, frozenset())
_SIGNS = {sign.text: sign for sign in (_ANY_SMALL, _STRANGE, _END)}


def _pattern(phrase: str) -> _Pattern:
    return tuple(
        _SIGNS[word]
        if word in _SIGNS
        else _Word("", word[1:-1], frozenset())
        if word[0] == "<"
        else _Word.of(word, in_pattern=True)
        for word in phrase.split()
    )


def _together() -> list[tuple[_Pattern, str]]:
    patterns = []
    together = (everyday.TOGETHER, everyday_latin.TOGETHER, indic_forms.TOGETHER)
    for line in "\n".join(lines.strip() for lines in together).splitlines():
        tag, _, phrases = line.partition(":")
        patterns += [(_pattern(phrase), tag) for phrase in phrases.split("|")]
    # The longest first, so that a short one does not cut it. "Enga amma" is harmless and "amma
    # veettukku" is not, so among equals what sends the parcel elsewhere goes first.
    return sorted(patterns, key=lambda entry: (len(entry[0]), entry[1] == "other"), reverse=True)


_TOGETHER = _together()
# What must be in a message for each of them. Most phrases are ruled out by this at once.
_NEEDED = [tuple(word.sounds for word in pattern if word.sounds) for pattern, _ in _TOGETHER]


def _match(words: Sequence[_Word], at: int, pattern: _Pattern) -> int | None:
    """Return where the pattern ends, or None."""
    if not pattern:
        return at
    first, rest = pattern[0], pattern[1:]
    if first is _ANY_SMALL:
        end = _match(words, at, rest)
        if end is not None or at >= len(words) or words[at].tag != "small":
            return end
        return _match(words, at + 1, pattern)
    if first is _END:
        return at if at == len(words) else None
    if at >= len(words):
        return None
    word = words[at]
    if first is _STRANGE:
        fits = _is_strange(word)
    elif first.text:
        fits = not word.sounds.isdisjoint(first.sounds)
    else:
        fits = word.tag == first.tag
    return _match(words, at + 1, rest) if fits else None


def _is_strange(word: _Word) -> bool:
    """True for a name. We know no meaning of it at all."""
    has_digit = any(char.isdigit() for char in word.text)
    # "ஊர்ல" is "in the village", and "ல" is no ending of a name.
    is_place = word.text.endswith("ல")
    return word.tag is None and not (has_digit or is_place) and meaning_of(word.text) is None


def _joined(words: list[_Word]) -> list[_Word]:
    """Replace words that belong together by one.

    The longest phrase goes first wherever it stands: in "enga akka veetla kudunga" the last three
    words send the parcel to the sister, although "enga akka" alone is harmless. Twice, because
    "problem illa" may stand inside something longer.
    """
    heard = frozenset(sound for word in words for sound in word.sounds)
    fitting = [
        entry
        for entry, needed in zip(_TOGETHER, _NEEDED, strict=True)
        if not any(sounds.isdisjoint(heard) for sounds in needed)
    ]
    for _ in range(2):
        for pattern, tag in fitting:
            words = _with_one_word_for(pattern, tag, words)
    return words


# "Haan chacha ji, bhej do" calls him by his name. In "haan chacha ji ke ghar bhej do" the name goes
# with the house, and the parcel to another one.
_CALLED = frozenset(map(hindi_key, ("ji", "kaka", "uncle", "aunty", "didi", "behenji")))
_OF = frozenset(map(hindi_key, ("ke", "ka", "ki", "ko", "se", "wala", "wale", "wali")))


def _names_an_owner(pattern: _Pattern, words: Sequence[_Word], end: int) -> bool:
    is_a_name = bool(pattern[-1].text) and hindi_key(pattern[-1].text) in _CALLED
    return is_a_name and end < len(words) and hindi_key(words[end].text) in _OF


def _with_one_word_for(pattern: _Pattern, tag: str, words: list[_Word]) -> list[_Word]:
    at = 0
    while at < len(words):
        end = _match(words, at, pattern)
        is_yes = tag in ("yes", "fine")
        if end is not None and end > at and not (is_yes and _names_an_owner(pattern, words, end)):
            text = " ".join(word.text for word in words[at:end])
            words = [*words[:at], _Word(text, tag, frozenset()), *words[end:]]
        at += 1
    return words


# --- one part of the message -----------------------------------------------------------


def _set(words: str) -> frozenset[str]:
    return frozenset(words.split())


_AT = frozenset({"par", "pr", "पर"})
_PLACES_TO_BE_AT = frozenset(
    map(
        hindi_key,
        (
            "ghar",
            "ghr",
            "phone",
            "time",
            "samay",
            "address",
            "pate",
            "payment",
            "online",
            "option",
        ),
    )
)
_NOT_BEFORE_CASH = frozenset(
    map(hindi_key, ("my", "mera", "mere", "hamara", "apna", "en", "ennoda"))
)
_ASKS = fold(
    "is are am can could will would shall should may do does did has have was were"
).split()
_ASKED_ABOUT = fold(
    "i you we he she they it this that the my his her your our there anyone someone u everything"
).split()
_FUTURE = frozenset({"will", "ill", "shall", "can", "going", "gonna", "would"})
_WE = frozenset({"i", "we", "maine", "मैंने", "hum", "naan", "நான்"})
_REALLY_READY = frozenset(map(hindi_key, ("ready", "taiyar", "redi"))) | {"thayaar", "தயார்"}
_REALLY_READY_IN_TAMIL = frozenset(map(tamil_key, _set("ready ரெடி ரெடியா தயார் தயாரா rediyaa")))
_WILL_DO_IT = frozenset(map(tamil_key, ("pannuren", "panren", "pannidren", "pannikaren")))
_THEN = ("to", "toh", "तो")
_ALWAYS = _set("yes fine isee go bring be take thanks oh small service aux you want kept")
_TIME = "time"
_WHO_CAN = _set("i we you u he she they it")
# "Saayangaalathukkulla" is one word for "before the evening", and "naalaila irundhu" for "from".
_NOT_THE_TIME_ITSELF = re.compile(
    r"(?:k?kull?a|k?kul|l?lerndhu|l?lirundhu|குள்ள|குள்|குள்ளே|லேர்ந்து|லிருந்து|லேந்து)$"
)


@dataclass(frozen=True, slots=True)
class _Part:
    words: tuple[_Word, ...]

    @property
    def tags(self) -> frozenset[str]:
        return frozenset(word.tag for word in self.words if word.tag)


def _read(part: Typed, tamil: bool, shown: Shown) -> _Part:
    words: list[_Word] = []
    for i, text in enumerate(part.words):
        tag = everyday_tag(text, tamil)
        before = words[i - 1].tag if i else None
        at_a_time = before == _TIME
        if _time_of(text) is not None:
            tag = None if _NOT_THE_TIME_ITSELF.search(text) else _TIME
        elif text == "k" and before not in (None, "yes", "fine"):
            # "Mummy k ghar" is "mummy ke ghar", and no "ok".
            text, tag = "ke", "small"
        elif text == "can" and (part.words[i - 1] in _WHO_CAN or before in ("person", "any")):
            tag = "small" if i else None
        elif text in shown.address and tag is None:
            tag = "small"
        elif shown.day and re.fullmatch(rf"{shown.day.day}(?:st|nd|rd|th)?", text) and at_a_time:
            # "Wednesday 6 evening": the date that we have shown, beside its weekday.
            tag = "small"
        elif text.isdigit():
            tag = "number"
        elif text in _AT:
            at_home = i > 0 and hindi_key(part.words[i - 1]) in _PLACES_TO_BE_AT
            tag = "small" if at_home else None
        elif text == "ya" and i > 0:
            # "Ya, book it" in English. Later in a sentence it is the Hindi "or".
            tag = None
        words.append(_Word.of(text, tag))
    return _Part(tuple(_joined(words)))


_WAITING = frozenset({"wait", "waiting", "intezaar"})


def _is_harmless(part: _Part, i: int, shown: Shown, message: frozenset[str]) -> bool:
    """Whether the word at `i` leaves a yes as it is. Some words need others beside them."""
    word, tags = part.words[i], part.tags
    texts = {w.text for w in part.words}
    returns = WriteOp.RTO in shown.ops
    if returns and not _keys(word.text).isdisjoint(_ABOUT_THE_PARCEL):
        # "Delivery karo" and "order confirm" beside "Shall I send it back?"
        return bool(message & {"turnback", "unwanted"})
    if returns and not _WAITING.isdisjoint(word.text.split()):
        # "Yes, I will wait" to "Shall I send it back?" waits for the parcel.
        return bool(message & {"turnback", "unwanted"})
    match word.tag:
        case "bring" | "want" | "kept" | "take" | "payer" if returns:
            return False
        case "be" if returns and " " in word.text:
            # Who waits for the doorbell wants the parcel, unless they say otherwise too. A single
            # word, as in "theek rahega", tells nothing about it.
            return bool(message & {"turnback", "unwanted", "drop"})
        case "reason" | "drop" | "soon" if returns:
            return True
        case "soon":
            # "Yes, book it now" agrees. "Yes, send it now" wants an earlier day than we showed.
            books = "go" in tags and "bring" not in message and bool(message & {"yes", "fine"})
            return WriteOp.PREPAID in shown.ops or books
        case "living" | "rightplace":
            # "Send it to the correct address" says that the one we have is wrong.
            return WriteOp.ADDRESS in shown.ops
        case "payer":
            return WriteOp.PREPAID not in shown.ops or "pay" in tags
        case "take" if word.text in _ENGLISH:
            # "Mom will take it" receives the parcel, and "take it" may send it back.
            return bool(texts & _FUTURE or tags & {"person", "any"})
        case "be" if word.text in ("free", "फ्री"):
            # "I am free" and "free delivery"
            return "delivery" not in texts and (len(tags & {"be", "small"}) == 2)
        case "person":
            return bool(tags & {"be", "take", "say"})
        case "any":
            return bool(tags & {"be", "take"})
        case "noted":
            # "OK, I understand" answers the message, and not yet the question in it.
            return bool(message & {"yes", "go", "bring", "be"})
        case "say":
            # "Mom said ok" and "I said book it". "Yes, you said that" is no answer.
            speaks = bool(tags & {"person", "you", "any"} or texts & _WE)
            return speaks and bool(message & {"fine", "go", "bring", "be", "turnback"})
        case "name":
            # "Main Priya bol rahi hu, bhej dijiye". A name is a word that we cannot check.
            return bool(message & {"go", "bring", "turnback"})
        case "meet":
            # "Yes, see you" and "see you in the evening"
            return _TIME in tags or (not returns and bool(message & {"yes", "fine"}))
        case "talk":
            # "Yes, it is a gift" and "yes, once more" want the parcel, not its return.
            return not returns or bool(message & {"turnback", "unwanted", "drop", "seller"})
        case "perhaps":
            # "See you tomorrow evening" agrees. "Naalaikku paakkalaam" may put it off.
            return sum(map(_is_time, part.words)) > 1 or bool(message & {"go", "bring"})
        case "seeyou":
            # "OK, paarppom tomorrow evening" agrees. Without the "OK" it may be "let us see".
            return sum(map(_is_time, part.words)) > 1 and bool(message & {"yes", "fine"})
        case "able":
            # "Aap bhej sakte hai" agrees, and "ho sakta hai" is only "maybe".
            return bool(tags & {"go", "bring", "take"})
        case "detail":
            # "Pincode is right too". "Write the landmark too" wants more than we showed.
            return "fine" in tags and not tags & {"go", "bring", "change"}
        case "as_it_is":
            # "No changes" keeps the booking. For a new address or payment it means no.
            return shown.ops == {WriteOp.REATTEMPT}
        case "nocash":
            return WriteOp.PREPAID in shown.ops
        case "fast":
            # "Yes, hurry" agrees. "Send it fast" alone may want an earlier day than we showed.
            does_it = "bring" not in tags and bool(tags & {"go", "change"} or "pay" in message)
            return bool(message & {"yes", "fine"}) or does_it
        case "keepit":
            # "Kal shaam ka rakh lo" sets the time, and "rakh lo" alone gives the parcel away.
            return _TIME in tags
        case "fixit":
            return WriteOp.ADDRESS in shown.ops
        case "cash":
            before = part.words[i - 1].text if i else ""
            if WriteOp.PREPAID in shown.ops or hindi_key(before) in _NOT_BEFORE_CASH:
                return False
            return bool(tags & {"ready", "payer"})
        case "ready" if WriteOp.PREPAID in shown.ops:
            # "Sari pannuren" is "OK, I will do it". "OK, I will give it" may be cash.
            does_it = tamil_key(word.text) in _WILL_DO_IT and bool(message & {"yes", "fine"})
            return "pay" in tags or does_it
        case "ready":
            is_ready = tamil_key(word.text) in _REALLY_READY_IN_TAMIL
            return (
                bool(tags & {"cash", "number"}) or hindi_key(word.text) in _REALLY_READY or is_ready
            )
        case "number":
            return bool(tags & {"cash", "ready"}) or word.text in shown.address
        case "just":
            # "Book it, that is all". "Haan bas" alone may mean "enough".
            about_address = WriteOp.ADDRESS in shown.ops and _points_at_the_address(part)
            return bool(message & {"fine", "go", "bring"}) or about_address
        case "hm":
            return bool(message & {"yes", "go"})
        case "now":
            agrees = bool(tags & {"fine", "go"}) and "bring" not in tags
            return returns or "living" in tags or agrees
        case "change":
            return _may_change(shown, part)
        case "new":
            return WriteOp.ADDRESS in shown.ops
        case "pay" | "chalu":
            return WriteOp.PREPAID in shown.ops
        case "turnback" | "unwanted" | "seller":
            return returns
        case "way":
            # "Start the return", "the online option". Alone it may be another option.
            names_it = {"turnback"} if returns else {"pay"}
            return bool(tags & names_it) and (returns or WriteOp.PREPAID in shown.ops)
        case "drop":
            # "Leave it, bring it tomorrow at noon": they give up the discount, not the parcel.
            later = {w.tag for w in part.words[i + 1 :]}
            return _TIME in later and bool(later & {"go", "bring"})
        case "time" | "day_after":
            return True  # `_time_fits` has compared it
        case _:
            return word.tag in _ALWAYS


def _may_change(shown: Shown, part: _Part) -> bool:
    """ "Yes, change it" agrees to a new address or payment. Beside a day it may mean the day."""
    said = _sounds_in(part)
    if not said.isdisjoint(_TIME_THINGS):
        return False
    if not said.isdisjoint(_ADDRESS_WORDS):
        return WriteOp.ADDRESS in shown.ops
    if WriteOp.PREPAID in shown.ops:
        return True
    return shown.ops == {WriteOp.ADDRESS}


def _agrees(part: _Part, shown: Shown) -> bool:
    # "Change it" alone is no yes. It may still be the wish that we have just repeated.
    agreeing = {"yes", "fine", "go"}
    agreeing |= {"turnback", "unwanted"} if WriteOp.RTO in shown.ops else {"bring"}
    if WriteOp.ADDRESS in shown.ops and _points_at_the_address(part):
        return True
    if shown.ops == {WriteOp.PREPAID} and "change" in part.tags:
        # "Switch to online please" is what we have just offered. `may_mean_cash` came before.
        return True
    return bool(part.tags & agreeing)


def _points_at_the_address(part: _Part) -> bool:
    """ "That is my new address" agrees without a yes."""
    said = _sounds_in(part)
    return not said.isdisjoint(_THIS) and not said.isdisjoint(_ADDRESS_WORDS)


def _sounds_in(part: _Part) -> set[str]:
    return {key for word in part.words for text in word.text.split() for key in _keys(text)}


def _keys(word: str) -> set[str]:
    return {hindi_key(word), tamil_key(word)}


_THIS = frozenset(
    key
    for word in ("this", "that", "thats", "yahi", "yehi", "idhudhaan", "adhudhaan", "idhuve")
    for key in _keys(word)
)
_TIME_THINGS = frozenset(
    key
    for word in _set("time timing day date slot samay din tarikh neram naal thethi thedhi")
    for key in _keys(word)
)
_DELIVERY = frozenset(key for word in ("delivery", "deliver") for key in _keys(word))
_TO_TAKE = frozenset(key for word in ("lena", "leni") for key in _keys(word))
_DOOR = frozenset(key for word in ("door", "doorstep", "darwaze") for key in _keys(word))
_ABOUT_THE_PARCEL = _DELIVERY | frozenset(
    key
    for word in _set("parcel package order item product booking book buk appointment schedule slot")
    for key in _keys(word)
)
_WILL_BE_FINE = frozenset(
    key for word in _set("rahega rahegi hoga hogi irukkum irukku") for key in _keys(word)
)
_BANKNOTES = frozenset(key for word in _set("cash nakad nagad kaash") for key in _keys(word))
_ONLINE = frozenset(
    key
    for word in _set("online prepaid upi gpay jipe phonepe fonpe ponpe paytm card kard link qr")
    for key in _keys(word)
)
_ADDRESS_WORDS = frozenset(
    key for word in ("address", "pata", "mugavari", "edres", "attras") for key in _keys(word)
)


# "Do it fast" orders. "Do you" and "do they" ask.
_DO_IT = (("do", "it"), ("do", "this"), ("do", "that"))


def _asks(part: Typed) -> bool:
    if part.question:
        # "Monday evening? Yes, that is fine": they only repeat the day.
        return not all(_time_of(word) is not None for word in part.words)
    if part.words[:2] in _DO_IT:
        return False
    return part.words[0] in _ASKS and len(part.words) > 1 and part.words[1] in _ASKED_ABOUT


def _sets_a_condition(part: Typed, tamil: bool) -> bool:
    """ "Ghar pe rahunga to bhej do" and "phone karenge to"."""
    if tamil:
        return False
    if only_if(part.words):
        return True
    last_two = part.words[-2:]
    before = everyday_tag(last_two[0], tamil) if len(last_two) == 2 else None
    return last_two[-1] in _THEN and before not in ("yes", "fine")


def _is_only_yes_so(text: str, message: frozenset[str]) -> bool:
    """ "Haan to" asks "yes, and?". "Haan to bhej do" agrees."""
    return split_words(text)[-1] in (*_THEN, "so") and message.isdisjoint({"go", "bring", "fine"})


# --- the day and the slot --------------------------------------------------------------

_DAYS_AHEAD = {"today": 0, "tonight": 0, "tomorrow": 1, "kal": 1, "parso": 2, "day_after": 2}
_DAYS_AHEAD["three_days"] = 3
_WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
_SUNDAY = 6


def _time_of(word: str) -> str | None:
    meaning = word if is_calendar(word) else meaning_of(word)
    return meaning if meaning is not None and (meaning in TIME_WORDS or is_calendar(word)) else None


def _time_fits(parts: Sequence[_Part], shown: Shown, today: date) -> bool:
    """True if the message names no other day and no other part of the day than we showed."""
    said = [_time_of(w.text) or w.tag for part in parts for w in part.words if _is_time(w)]
    if not said:
        return True
    if shown.day is None or shown.slot is None:
        return False
    slots = {name for name in said if name in {slot.value for slot in Slot}}
    if "tonight" in said:
        slots.add(Slot.EVENING.value)
    # "Yes, 6 pm" fits the evening that we showed. The proposal said that no hour is promised.
    slots |= {name.removeprefix("hour_") for name in said if name and name.startswith("hour_")}
    if not slots <= {shown.slot.value}:
        return False
    not_days = {*slots, *(f"hour_{slot}" for slot in slots)}
    days = [date_of(name, today) if name else None for name in said if name not in not_days]
    if shown.day in days:
        # "Oh, tomorrow is Sunday. OK, Monday": we never come on a Sunday.
        days = [day for day in days if day is None or day.weekday() != _SUNDAY]
    return set(days) <= {shown.day}


def _repeats_all_of_it(parts: Sequence[_Part], shown: Shown) -> bool:
    """ "Saturday afternoon", to "Saturday 16 January, afternoon. Is this right?".

    Only the day and the slot together, because one of them alone may be the start of a change.
    `_time_fits` has compared both with what we showed.
    """
    if shown.ops != {WriteOp.REATTEMPT}:
        return False
    words = [word for part in parts for word in part.words if _is_time(word)]
    said = [_time_of(word.text) or word.tag for word in words]
    slots = {slot.value for slot in Slot}
    return any(name in slots for name in said) and any(name not in slots for name in said)


def _is_time(word: _Word) -> bool:
    return word.tag in (_TIME, "day_after")


def date_of(name: str, today: date) -> date | None:
    """The date of a day word or a calendar word. None for a part of the day."""
    if is_calendar(name):
        return nearest_date(*calendar_parts(name), today)
    if name in _DAYS_AHEAD:
        return today + timedelta(days=_DAYS_AHEAD[name])
    if name in _WEEKDAYS:
        ahead = (_WEEKDAYS.index(name) - today.weekday()) % 7
        return today + timedelta(days=ahead)
    return None


# --- the whole message -----------------------------------------------------------------

_LONGEST = 40
# What stands between a yes and a STOP: "book it and after that no more messages".
_BEFORE_A_STOP = frozenset(
    fold(
        """uske iske baad ke bad after that this then phir fir now ab please pls bas aur and mujhe
        me i dont mujhko adhukku adhuku appuram apram apparam piragu enaku enakku inime ini koi
        whatsapp whatsap watsapp sms व्हाट्सएप व्हाट्सऐप वॉट्सऐप वाट्सएप एसएमएस வாட்ஸ்அப் வாட்சப்
        कोई இனிமேல் inimel
        aage se mobile phone par pe number mere is once done booked it s mela idhukku
        आगे से मोबाइल फोन पर पे नंबर मेरे इस அதுக்கப்புறம் இதுக்கு மேல இந்த நம்பருக்கு
        उसके इसके बाद फिर अब मुझे बस और அதுக்கு அப்புறம் பிறகு எனக்கு இனிமே இனி"""
    ).split()
)


# "Haan bhai kar do, aur kya": what else would I want.
_WHAT_ELSE = re.compile(r"[ ,]+(?:aur|or|और) (?:kya|क्या)[ .!]*$")


# "Sure, because your timing is perfect": praise for the people who have just missed them.
_MOCKS = re.compile(
    r"(?<!\S)(?:because|bcoz|bcz|coz|cuz|since|as|kyunki|kyuki|क्योंकि|yena|yenna|ஏன்னா) "
    r"(?:\S+ )?(?:you|u|your|ur|youre|aap|aapka|aapki|aapke|tum|tumhari|आप|आपका|आपकी|आपके"
    r"|neenga|unga|நீங்க|உங்க)(?!\S)|(?<!\S)(?:your|such|what a|perfect|great) (?:\S+ )?timing(?!\S)"
)


def says_yes(text: str, shown: Shown, today: date) -> bool:
    text = without_grumbling(_WHAT_ELSE.sub("", fold(text)))
    if _MOCKS.search(text) or has_doubtful_sign(text) or _has_an_open_but(text):
        return False
    if wants_the_opposite(text, shown):
        return False
    if WriteOp.PREPAID in shown.ops and may_mean_cash(text):
        return False
    typed = typed_sentences(text)
    stop = next((i for i, part in enumerate(typed) if asks_to_stop(part)), None)
    before = typed if stop is None else tuple(_before_the_stop(typed[: stop + 1]))
    if not before or sum(len(part.words) for part in typed) > _LONGEST:
        return False
    tamil = speaks_tamil([word for part in before for word in part.words])
    if any(_asks(part) or _sets_a_condition(part, tamil) for part in before):
        return False
    if not _time_fits([_read(part, tamil, shown) for part in before], shown, today):
        return False
    # "Tomorrow evening?" asks, so it agrees to nothing. What comes after it may.
    before = tuple(part for part in before if not part.question)
    parts = _with_drops_joined([_read(part, tamil, shown) for part in before])
    message = frozenset(tag for part in parts for tag in part.tags)
    if _is_only_yes_so(text, message):
        return False
    agrees = any(_agrees(part, shown) for part in parts) or _repeats_all_of_it(parts, shown)
    return agrees and all(
        _is_harmless(part, i, shown, message) for part in parts for i in range(len(part.words))
    )


# --- the opposite of what we asked -----------------------------------------------------

_REFUSALS = frozenset({"nahi", "not", "no", "dont", "unwanted"})


def wants_the_opposite(text: str, shown: Shown) -> bool:
    """ "OK, bring it" is a no to a return, and "OK, cash" is one to an online payment.

    It counts more than any yes beside it: people say "ok" to us and not to our question.
    """
    words = split_words(fold(text))
    tamil = speaks_tamil(words)
    tags = {everyday_tag(word, tamil) for word in words}
    if WriteOp.PREPAID in shown.ops:
        if _names_online(words) or tags & _REFUSALS:
            return False
        return _has_sound(words, _BANKNOTES) or {"cash", "ready"} <= tags
    if WriteOp.RTO not in shown.ops:
        return False
    parts = [_read(part, tamil, shown) for part in typed_sentences(text)]
    joined = {tag for part in parts for tag in part.tags}
    if "kept" in joined:
        # "Don't send it back"
        return True
    # In "no problem" and "don't miss it" the "no" refuses nothing, so the joined tags count.
    if joined & ({"turnback", "unwanted"} | _REFUSALS) or "back" in tags:
        return False
    # "Theek rahega" agrees. Who says that they are at home waits for the parcel, and so does who
    # has the cash ready.
    at_home = any(
        everyday_tag(word, tamil) == "be" and _keys(word).isdisjoint(_WILL_BE_FINE)
        for word in words
    )
    at_home = at_home or expects_a_visit(fold(text))
    if tags & _REFUSALS:
        # "My money will not be cut, will it?" names cash and a "no", and orders nothing.
        return at_home
    waits = joined & {"bring", "want"} or tags & {"bring", "want", "cash"}
    return at_home or bool(waits) or _has_sound(words, _DELIVERY | _TO_TAKE)


def sends_it_either_way(text: str) -> bool:
    """ "Yes, send it" after "It goes back to the seller, is that right?".

    To the seller or to the customer? "Bring it" and "I want it" leave no doubt.
    """
    words = split_words(fold(text))
    tamil = speaks_tamil(words)
    tags = {everyday_tag(word, tamil) for word in words}
    brings = [word for word in words if everyday_tag(word, tamil) == "bring"]
    return (
        bool(brings)
        and all(_SENDS.match(word) for word in brings)
        and bool(tags & {"yes", "fine"})
        and tags <= _NOTHING_BUT_SEND_IT
    )


_SENDS = re.compile(r"send|bhej|bhj|भेज|anup|anupp|அனுப்")
_NOTHING_BUT_SEND_IT = frozenset({"yes", "fine", "bring", "aux", "thanks", "you", "small"})


def may_mean_cash(text: str) -> bool:
    """ "OK, on delivery" and "yes, the amount is ready" may refuse to pay online.

    "Yes, no cash with me" does not.
    """
    words = split_words(fold(text))
    tamil = speaks_tamil(words)
    tags = {everyday_tag(word, tamil) for word in words}
    if _names_online(words):
        return False
    at_the_door = _has_sound(words, _DELIVERY | _DOOR) and "bring" not in tags
    # "Yes, delivery tomorrow evening" repeats the booking that we showed with the payment.
    has_cash = "cash" in tags and not tags & _REFUSALS
    return has_cash or (at_the_door and not any(map(_time_of, words)))


def _names_online(words: Sequence[str]) -> bool:
    return _has_sound(words, _ONLINE)


def _has_sound(words: Sequence[str], sounds: frozenset[str]) -> bool:
    return any(not _keys(word).isdisjoint(sounds) for word in words)


def _with_drops_joined(parts: list[_Part]) -> list[_Part]:
    """ "Leave it" and what they want instead may stand in two sentences."""
    for i, part in enumerate(parts):
        if "drop" in part.tags:
            rest = tuple(word for later in parts[i:] for word in later.words)
            return [*parts[:i], _Part(rest)]
    return parts


def _before_the_stop(parts: Sequence[Typed]) -> list[Typed]:
    kept = []
    for part in without_stop(parts):
        words = part.words
        while words and words[-1] in _BEFORE_A_STOP:
            words = words[:-1]
        if words:
            kept.append(Typed(words, part.question))
    return kept


def _has_an_open_but(text: str) -> bool:
    """ "Yes, but" limits the yes, even if nothing follows. Only a STOP may come after it."""
    has_but = says_yes_but(fold(text)) or any(
        meaning_of(word) in ("but", "else") for word in split_words(fold(text))
    )
    return has_but and not any(asks_to_stop(part) for part in typed_sentences(text))
