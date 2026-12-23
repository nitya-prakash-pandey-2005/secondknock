"""Understand a message with rules only.

Each check looks at meanings, not spellings, and is strict on purpose: a wrong "yes" sends
a van on the wrong day, while "unknown" only costs one more question.
"""

from collections.abc import Iterable, Sequence
from itertools import pairwise

from secondknock.contracts import Intent, Language, Understanding
from secondknock.understanding.address import split_address
from secondknock.understanding.dates import (
    NEGATIVE_AFTER,
    NEGATIVE_BEFORE,
    PAST,
    When,
    find_when,
)
from secondknock.understanding.language import detect_language
from secondknock.understanding.optout import asks_to_stop
from secondknock.understanding.words import (
    TIME_WORDS,
    Clause,
    Sentence,
    is_unknown,
    sentences,
    word_set,
)

_NEGATIVE = NEGATIVE_AFTER | NEGATIVE_BEFORE
_QUESTION_WORDS = word_set("why who kyu")
_WEAK_YES = word_set("correct fine good sure")
_NO = word_set("no nahi illa not na mat")
_COMING_DAYS = TIME_WORDS - {"kal", "parso", "today", "morning", "afternoon", "evening"}
_DELIVER = word_set("bring send come aana dena")
# "Send the link" and "when will it come?" do not ask us to bring the parcel.
_OTHER_WISHES = _QUESTION_WORDS | word_set("what kab link upi message call discount")
_NOT_A_DELIVERY = word_set("cancel sendback came tha was did said back stop online moneyback")


def understand_by_rules(text: str, expecting_address: bool) -> Understanding:
    address, rest = split_address(text, expecting_address)
    message = sentences(rest)
    on_topic = [sentence for sentence in message if not _is_off_topic(sentence)]
    when = find_when(on_topic)

    # Opt-out reads the whole message: an address must never hide a STOP.
    opt_out = asks_to_stop(message) or asks_to_stop(sentences(text))
    found = _find_intents(on_topic, when)
    if address is not None:
        found.add(Intent.ADDRESS)
    off_topic = len(on_topic) < len(message)
    if off_topic and not found:
        found.add(Intent.OFF_TOPIC)
    if opt_out:
        found.add(Intent.OPT_OUT)

    unclear = when.unclear or _is_conflict(found, on_topic)
    if Intent.CONFIRM in found and (unclear or _takes_back_yes(on_topic, when, off_topic)):
        # "Yes, but I am out then" must not count as the one yes that starts a write.
        if not (when.day or when.slot or opt_out):
            found.discard(Intent.CONFIRM)
        unclear = True
    if not found:
        found.add(Intent.UNKNOWN)
    if opt_out:
        unclear = False
    return Understanding(
        intents=frozenset(found),
        source="rule" if address is None else "local_address",
        day=when.day,
        slot=when.slot,
        address=address,
        language=_language(text, rest if address else text),
        needs_clarification=unclear or Intent.UNKNOWN in found,
    )


def _language(text: str, rest: str) -> Language | None:
    # Street names look like English or Hindi words, so the talk around them decides.
    return detect_language(rest) or (None if rest != text else detect_language(text))


def _find_intents(message: Sequence[Sentence], when: When) -> set[Intent]:
    checks = {
        Intent.CONFIRM: _is_yes,
        Intent.DENY: _is_no,
        Intent.PREPAID: _pays_online,
        Intent.CANCEL: _cancels,
        Intent.DISCOUNT_DEMAND: _wants_discount,
        Intent.ABUSE: _is_abuse,
        Intent.ATTEMPT_DISPUTED: _disputes_attempt,
        Intent.ADDRESS: _says_address_is_wrong,
        Intent.HUMAN: _needs_a_person,
    }
    found = {intent for intent, check in checks.items() if any(map(check, message))}
    if when.day or when.slot or any(map(_wants_delivery, message)):
        found.add(Intent.RESCHEDULE)
    if when.declined:
        found.add(Intent.DENY)
    return found


def _has(words: Iterable[str], *meanings: str) -> bool:
    return not set(meanings).isdisjoint(words)


def _is_denied(words: Sequence[str], at: int) -> bool:
    """True if the word at `at` is refused, in English or in Hindi/Tamil word order."""
    before, after = words[max(0, at - 4) : at], words[at + 1 : at + 4]
    for i in range(len(before) - 1, -1, -1):
        if before[i] in NEGATIVE_BEFORE:
            return True
        if before[i] in _DELIVER | TIME_WORDS:
            # In "if you can't come today cancel it" the "can't" is about coming.
            break
    return not NEGATIVE_BEFORE.isdisjoint(after[:1]) or not NEGATIVE_AFTER.isdisjoint(
        (*(w for w in before[-1:] if w in ("nahi", "na", "mat")), *after)
    )


# --- one check per intent -------------------------------------------------------------


def _is_yes(sentence: Sentence) -> bool:
    words = sentence.words
    if sentence.question or not _NEGATIVE.isdisjoint(words) or _has(words, "wrong", "maybe", "no"):
        return False
    if words[0] == "yes":
        # Unknown words after "yes" may turn it around, and "yes, I refused it" is a story.
        return PAST.isdisjoint(words) and not any(map(is_unknown, words))
    return set(words) <= _WEAK_YES | {"yes", "address", "parcel", "order", "karo"} and _has(
        words, *_WEAK_YES, "yes"
    )


def _is_no(sentence: Sentence) -> bool:
    words = sentence.words
    if words == ("noproblem",):
        return False
    if words[0] in ("no", "nahi", "illa") and len(words) > 1 and _has(words[1:], *TIME_WORDS):
        # "nahi, parso": a no to the old day, and a new day.
        return not _has(words[1:], *_NEGATIVE)
    if words == ("not",):
        return False
    if set(words) <= _NO | {"wrong"} | _WEAK_YES:
        return _has(words, *_NO, "wrong")
    if words[0] == "no" and set(words[1:]) <= _DELIVER | {"want", "sorry"}:
        return True
    # "don't cancel" refuses the cancellation we may have proposed.
    return any(
        w in ("cancel", "sendback", "return") and _is_denied(words, i) for i, w in enumerate(words)
    )


def _wants_delivery(sentence: Sentence) -> bool:
    """A wish to get the parcel, with or without a day."""
    if not _OTHER_WISHES.isdisjoint(sentence.words):
        return False
    return any(_asks_for_parcel(clause) for clause in sentence.clauses)


def _asks_for_parcel(clause: Clause) -> bool:
    words = clause.words
    if not (_NEGATIVE | _NOT_A_DELIVERY).isdisjoint(words):
        return False
    if "cash" in words and not _has(words, "aana", "come"):
        return False
    known = not any(map(is_unknown, words))
    return known and _has(words, "want", *_DELIVER)


def _pays_online(sentence: Sentence) -> bool:
    for clause in sentence.clauses:
        words = clause.words
        if _has(words, "paid", "came", "did", "kiya", "tha", "was", "why", "kyu"):
            continue
        for i, word in enumerate(words):
            online_payment = word == "online" and (
                _has(words, "pay", "karo", "dena") or len(words) == 1
            )
            if (online_payment or word in ("upi", "link", "prepaid")) and not _is_denied(words, i):
                return True
    return False


# "Don't want ..." is a refusal of the parcel only if nothing else is named.
_THE_PARCEL = word_set(
    """want take parcel order ordered neverordered nahi dont not didnt no venam illa sorry fine
    good correct yes karo back insult interested send"""
)


def _cancels(sentence: Sentence) -> bool:
    words = sentence.words
    if _has(words, *_QUESTION_WORDS):
        return False
    if _has(words, "neverordered", "notinterested"):
        return True
    for i, word in enumerate(words):
        if word == "refuse" and not _is_denied(words, i):
            return True
        # "delivery stop karo" may mean hold it, so it stays unknown.
        if word in ("cancel", "sendback") and not (_is_denied(words, i) or _is_story(words, i)):
            return True
    return any(_does_not_want(clause) for clause in sentence.clauses)


def _is_story(words: Sequence[str], at: int) -> bool:
    """True for "I had said cancel" and "cancel ho gaya", which tell and do not ask."""
    return "said" in words[:at] or _has(words[at + 1 : at + 3], "did", "tha", "said")


def _does_not_want(clause: Clause) -> bool:
    words = clause.words
    if clause.question or not set(words) <= _THE_PARCEL or _has(words, "cancel", "sendback"):
        return False
    if "venam" in words:
        return True
    return _has(words, "want", "take") and _has(words, "nahi", "dont", "not", "didnt", "illa")


def _wants_discount(sentence: Sentence) -> bool:
    words = sentence.words
    # "50 off" and "thoda kam"
    if words == ("less",) or ("off" in words and any(w[1:].isdigit() for w in words)):
        return True
    return any(
        word in ("discount", "moneyback")
        and not _is_denied(words, i)
        and words[max(0, i - 1)] != "no"
        for i, word in enumerate(words)
    ) or ("cash" in words and "back" in words and not _has(words, *_NEGATIVE))


def _is_abuse(sentence: Sentence) -> bool:
    words = sentence.words
    if _has(words, "insult", "waste"):
        return True
    # Bewakoof is also a clothing brand, so the word alone is not an insult.
    if "fool" in words:
        return len(words) == 1 or not _has(words, "parcel", "order", *_DELIVER, "cancel", "return")
    # "Why do you message again and again" is the common polite form of the same anger.
    return _has(words, "why", "kyu") and "message" in words


_NOT_A_VISIT = ("link", "cash", "pay", "discount", "message", "upi", "?otp")


def _disputes_attempt(sentence: Sentence) -> bool:
    """The customer says nobody came or nobody called."""
    words = sentence.words
    if _has(words, "hoga", "if", *_NOT_A_VISIT):
        return False
    if _has(words, "nocome", "nocall", "lie"):
        return True
    if "yaarum" in words and "nodo" in words:
        return True
    arrived = [i for i, word in enumerate(words) if word in ("came", "call", "delivered")]
    for i in arrived:
        near = words[max(0, i - 3) : i]
        if _has(near, "nobody", "didnt") and not _has(near, "home"):
            return True
        # "koi nahi aaya", "call nahi aaya", "aaya hi nahi"
        if words[i] == "came" and (_has(near, "nahi") or words[i + 1 : i + 2] == ("nahi",)):
            return True
        if words[i] == "call" and "nahi" in words[i + 1 : i + 3] and _has(words, "kiya", "did"):
            return True
        if words[i] == "call" and i and words[i - 1] in ("no", "didnt"):
            return True
    didnt_come = ("didnt", "come") in pairwise(words)
    # "kal aaya tha koi nahi": the "nobody" comes after the visit it denies.
    nobody_last = words[-2:] == ("koi", "nahi") and "came" in words
    return didnt_come or nobody_last


def _says_address_is_wrong(sentence: Sentence) -> bool:
    return "address" in sentence.words and _has(sentence.words, "wrong", "new", "nahi", "not")


def _needs_a_person(sentence: Sentence) -> bool:
    """Things the bot must not promise or cannot check: a talk, a payment, a neighbour."""
    words = sentence.words
    if not _NEGATIVE.isdisjoint(words):
        return False
    if "human" in words:
        return len(words) == 1 or _has(words, "talk", "want", "call", "karo", "bring", "message")
    if "neighbour" in words:
        return _has(words, "leave", "tell", *_DELIVER)
    if {"cash", "did"} <= set(words):
        return not _has(words, "back", "hoga", "sendback") and not any(map(is_unknown, words))
    # "I get paid on Friday" is about a salary.
    return "paid" in words and not sentence.question and not _has(words, "if", *_COMING_DAYS)


def _is_off_topic(sentence: Sentence) -> bool:
    words = sentence.words
    if "offtopic" in words:
        return True
    if "recommend" in words and _has(words, "gadget", "call", "good"):
        return True
    if "tell" in words and _has(words, "gadget", "call") and _has(words, "good", "fine"):
        return True
    return "won" in words and _has(words, "match", "who", "today", "kal")


# --- doubts about the message as a whole ----------------------------------------------


def _is_conflict(found: set[Intent], message: Sequence[Sentence]) -> bool:
    """Cancelling and receiving cannot both be meant. Nor can a cancel with an "if"."""
    if Intent.CANCEL not in found:
        return False
    conditional = any(_has(sentence.words, "if", "else", "maybe") for sentence in message)
    return conditional or bool(found & {Intent.RESCHEDULE, Intent.PREPAID, Intent.ADDRESS})


def _is_firm(message: Sequence[Sentence]) -> bool:
    """True for "yes" and "correct". A bare "ok" may only mean "I see"."""
    return any(_is_yes(sentence) and sentence.words[0] != "fine" for sentence in message)


def _takes_back_yes(message: Sequence[Sentence], when: When, off_topic: bool) -> bool:
    if when.declined:
        return True
    unknown = off_topic or any(any(map(is_unknown, sentence.words)) for sentence in message)
    if unknown and not _is_firm(message):
        return True
    return any(_has(sentence.words, "unavailable", "maybe", "no", "wrong") for sentence in message)
