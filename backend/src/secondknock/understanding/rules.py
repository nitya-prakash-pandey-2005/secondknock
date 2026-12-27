"""Understand a message with rules only.

Each check looks at meanings, not spellings, and is strict on purpose: a wrong "yes" sends
a van on the wrong day, while "unknown" only costs one more question.
"""

import re
from collections.abc import Iterable, Sequence
from datetime import date
from itertools import pairwise

from secondknock.contracts import AddressDraft, Intent, Language, Question, Understanding
from secondknock.understanding.address import split_address
from secondknock.understanding.answers import everyday_tag
from secondknock.understanding.asides import aside, names_the_buyer
from secondknock.understanding.dates import (
    NEGATIVE_AFTER,
    NEGATIVE_BEFORE,
    PAST,
    When,
    find_when,
)
from secondknock.understanding.language import detect_language
from secondknock.understanding.long_stops import without_cancelled_messages
from secondknock.understanding.optout import is_opt_out, without_stop
from secondknock.understanding.questions import find_question
from secondknock.understanding.the_rest import (
    has_no_landmark,
    names_the_wrong_part,
    says_the_rest_is_right,
)
from secondknock.understanding.words import (
    TIME_WORDS,
    Clause,
    Sentence,
    fold,
    is_time_word,
    is_unknown,
    sentences,
    typed_sentences,
    word_set,
)
from secondknock.understanding.yes import is_plain_yes, is_short_yes

_NEGATIVE = NEGATIVE_AFTER | NEGATIVE_BEFORE
_QUESTION_WORDS = word_set("why who kyu")
_WEAK_YES = word_set("correct fine good sure")
_NO = word_set("no nahi illa not na mat")
_YES_THEN_STOP = word_set("yes correct fine stop")
_COMING_DAYS = TIME_WORDS - {"kal", "parso", "today", "morning", "afternoon", "evening", "night"}
_DELIVER = word_set("bring send come aana dena")
# What the rules may find in an aside. A no, a return or a STOP beside it counts more.
_MAY_BE_AN_ASIDE = frozenset({Intent.UNKNOWN, Intent.CONFIRM, Intent.RESCHEDULE, Intent.ADDRESS})
# "Send the link" and "when will it come?" do not ask us to bring the parcel.
_OTHER_WISHES = _QUESTION_WORDS | word_set("what kab link upi message call discount")
_NOT_A_DELIVERY = word_set(
    "cancel sendback came tha was did said back backagain stop online moneyback"
)


def understand_by_rules(
    text: str, expecting_address: bool, today: date | None = None
) -> Understanding:
    """`today` completes dates such as "23 December". Without it the real date counts."""
    # "23 december" would look like a house number while we wait for an address.
    expecting_address = expecting_address and not _is_only_a_time(text, today)
    address, rest = split_address(text, expecting_address)
    message = sentences(rest)
    on_topic = [sentence for sentence in message if not _is_off_topic(sentence)]
    when = find_when(on_topic, today)
    question = find_question(rest)

    # Opt-out reads the whole message: an address must never hide a STOP.
    opt_out = is_opt_out(rest, is_whole=False) or is_opt_out(text)
    found = _find_intents(rest, on_topic, when)
    if never_refused(rest):
        found = found - {Intent.DENY, Intent.CANCEL} | {Intent.ATTEMPT_DISPUTED}
    if len(message) == 1:
        # "Are you a human?" does not ask for one, and "did you book it?" books nothing.
        if question in (Question.WHO, Question.CALL):
            found.discard(Intent.HUMAN)
        elif question is Question.STATUS and not (when.day or when.on_date or when.slot):
            found.discard(Intent.RESCHEDULE)
    wrong_part = names_the_wrong_part(text)
    if address is not None or wrong_part:
        found.add(Intent.ADDRESS)
    elif _says_address_is_right(on_topic, found):
        # They want it at the address we have, so an empty correction and a wish.
        address = AddressDraft()
        found.add(Intent.RESCHEDULE)
    if is_short_yes(rest):
        found.add(Intent.CONFIRM)
    elif Intent.CONFIRM in found and (
        any("night" in s.words for s in message) or not _counts_as_yes(rest, found, when, question)
    ):
        # "Yes, at night" wants a time that we do not have, so we show the evening once more.
        found.discard(Intent.CONFIRM)
    if len(on_topic) < len(message) and not found and question is None:
        found.add(Intent.OFF_TOPIC)
    if opt_out:
        found.add(Intent.OPT_OUT)
        if Intent.ABUSE in found and not _is_angry_beside_the_stop(rest):
            found.discard(Intent.ABUSE)
        if Intent.CANCEL in found and _cancels_only_messages(rest):
            found.discard(Intent.CANCEL)
    if not found:
        found.add(Intent.UNKNOWN)
    may_be_an_aside = found <= _MAY_BE_AN_ASIDE or (
        found <= _MAY_BE_AN_ASIDE | {Intent.DENY} and names_the_buyer(text)
    )
    if address is None and may_be_an_aside and (told := aside(text)):
        # "Kal bataunga" names the day of an answer, and "pata nahi" is no address.
        nothing = frozenset({Intent.UNKNOWN})
        return Understanding(nothing, "rule", language=_language(text, text), aside=told)

    has_a_time = bool(when.day or when.on_date or when.slot)
    # A question that we can answer was understood, although it asks for nothing.
    unread = Intent.UNKNOWN in found and question is None
    return Understanding(
        intents=frozenset(found),
        source="local_address" if Intent.ADDRESS in found and address else "rule",
        day=when.day,
        on_date=when.on_date,
        slot=when.slot,
        address=address,
        language=_language(text, rest if address else text),
        needs_clarification=not opt_out
        and (when.unclear or unread or _is_conflict(found, on_topic)),
        question=question,
        names_an_hour=any(w.startswith(("hour_", "night")) for s in message for w in s.words),
        wrong_part=wrong_part,
        rest_is_right=says_the_rest_is_right(text),
        has_no_landmark=has_no_landmark(text),
        declines_a_time=Intent.CANCEL not in found
        and (when.declined or (Intent.DENY in found and not has_a_time and _names_a_time(message))),
    )


# The courier wrote "refused", and they say that this is not true.
_NEVER_REFUSED = re.compile(
    r"(?<!\w)(?:(?:i|we|they) (?:have |had )?(?:never|didnt|did not|havent|have not|not)"
    r"|(?:nobody|no one|noone)(?: has| had)?) (?:refused?|rejected?|denied|deny)(?!\w)"
    r"|(?<!\S)(?:mana|refuse|reject|मना|रिफ्यूज|रिजेक्ट) (?:hi |to |ही |तो )?"
    r"(?:nahi|nahin|nhi|nai|नहीं|नही) (?:kiya|kia|kiye|ki|किया|की)(?!\S)"
    r"|(?:refuse|reject|ரெஃப்யூஸ்|ரிஜெக்ட்) (?:pannala|pannalai|pannave illa|பண்ணல|பண்ணலை|பண்ணவே இல்ல)"
)


def never_refused(text: str) -> bool:
    return bool(_NEVER_REFUSED.search(fold(text).replace("'", "")))


def _names_a_time(message: Sequence[Sentence]) -> bool:
    return any(is_time_word(word) for sentence in message for word in sentence.words)


def _is_only_a_time(text: str, today: date | None) -> bool:
    message = sentences(text)
    known = not any(is_unknown(word) for sentence in message for word in sentence.words)
    when = find_when(message, today)
    return known and when.on_date is not None


def _counts_as_yes(text: str, found: set[Intent], when: When, question: Question | None) -> bool:
    """A yes that starts a write must be plain. See `yes.py`."""
    if Intent.DISCOUNT_DEMAND in found:
        # The decision never counts a yes beside a demand, but it keeps what was said.
        return True
    return question is None and is_plain_yes(
        text,
        has_time=bool(when.day or when.on_date or when.slot),
        returns=Intent.CANCEL in found,
        pays_online=Intent.PREPAID in found,
    )


def _language(text: str, rest: str) -> Language | None:
    # Street names look like English or Hindi words, so the talk around them decides.
    return detect_language(rest) or (None if rest != text else detect_language(text))


def _find_intents(text: str, message: Sequence[Sentence], when: When) -> set[Intent]:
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
    if when.day or when.on_date or when.slot or any(map(_wants_delivery, message)):
        found.add(Intent.RESCHEDULE)
    if when.declined:
        found.add(Intent.DENY)
    has_a_time = bool(when.day or when.on_date or when.slot)
    if not has_a_time and any(_has(sentence.words, "neverordered") for sentence in message):
        found.discard(Intent.RESCHEDULE)
    if has_a_time and Intent.CANCEL in found and _only_bare_noes(message):
        # "Vendaam, Monday evening": the word that refuses a parcel also refuses a day.
        found = found - {Intent.CANCEL} | {Intent.DENY}
    elif found >= {Intent.CANCEL, Intent.RESCHEDULE} and wants_it_after_all(text):
        found = found - {Intent.CANCEL} | {Intent.DENY}
    return found


def wants_it_after_all(text: str) -> bool:
    """ "No, leave it, I want it. Bring it tomorrow morning": the last word is a delivery.

    It is only proposed, so whoever meant the opposite can still say no.
    """
    words = [word for sentence in sentences(text) for word in sentence.words]
    if _has(words, "if", "else", "maybe") or _EITHER_WAY.search(fold(text)):
        return False
    last_no = max((i for i, word in enumerate(words) if word in _REFUSES), default=-1)
    after = words[last_no + 1 :]
    return any(map(is_time_word, after)) and any(map(_asks_to_bring, after))


# "Cancel it or else come at 5 pm" leaves the choice to us.
_EITHER_WAY = re.compile(
    r"(?<!\w)(?:or|otherwise|warna|varna|nahi to|nahin to|ya|illana|illati|या|वरना|नहीं तो"
    r"|இல்லனா|அல்லது)(?!\w)"
)
_REFUSES = _NEGATIVE | word_set("no illa cancel sendback return refuse unavailable cant kept")
_BRINGS = word_set("bring send come aana dena want take delivered home")


def _asks_to_bring(word: str) -> bool:
    return word in _BRINGS or (is_unknown(word) and everyday_tag(word[1:], True) == "bring")


def _only_bare_noes(message: Sequence[Sentence]) -> bool:
    return all(_is_a_bare_no(sentence) for sentence in message if _cancels(sentence))


def _is_a_bare_no(sentence: Sentence) -> bool:
    words = {word for word in sentence.words if not is_time_word(word)}
    return words <= {"venam", "no", "illa", "sorry"}


def _has(words: Iterable[str], *meanings: str) -> bool:
    return not set(meanings).isdisjoint(words)


def _is_denied(words: Sequence[str], at: int) -> bool:
    """True if the word at `at` is refused, in English or in Hindi/Tamil word order."""
    before, after = words[max(0, at - 4) : at], words[at + 1 : at + 4]
    for i in range(len(before) - 1, -1, -1):
        if before[i] in NEGATIVE_BEFORE:
            return True
        if before[i] in _DELIVER or is_time_word(before[i]):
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
    if _has(words, "stop", "band", "message", "unsubscribe"):
        # "Ok stop" agrees to nothing. "Yes correct STOP" is an answer and then a STOP.
        return "correct" in words and words[-1] == "stop" and set(words) <= _YES_THEN_STOP
    if words[0] in ("yes", "correct", "fine", "sure"):
        # "Yes, I refused it" is a story. Whether the rest is harmless is up to `yes.py`.
        return PAST.isdisjoint(words)
    return set(words) <= _WEAK_YES | {"yes", "address", "parcel", "order", "karo"} and _has(
        words, *_WEAK_YES, "yes"
    )


def _is_no(sentence: Sentence) -> bool:
    words = sentence.words
    if words == ("noproblem",):
        return False
    if words[0] in ("no", "nahi", "illa") and any(map(is_time_word, words[1:])):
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
                # "Online kar dunga" becomes "online hoga".
                _has(words, "pay", "karo", "dena")
                or words[i + 1 : i + 2] == ("hoga",)
                or len(words) == 1
            )
            if (online_payment or word in ("upi", "link", "prepaid")) and not _is_denied(words, i):
                return True
    return False


# "Don't want ..." is a refusal of the parcel only if nothing else is named.
_THE_PARCEL = word_set(
    """want take parcel order ordered neverordered nahi dont not didnt no venam illa sorry fine
    good correct yes karo back backagain never insult interested send"""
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
    refused = _has(words, "nahi", "dont", "not", "never", "didnt", "illa")
    return refused and _has(words, "want", "take")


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


def _is_angry_beside_the_stop(text: str) -> bool:
    """ "Haan, ab pareshan mat karna" holds no other anger than the STOP itself."""
    left = ". ".join(" ".join(part.words) for part in without_stop(typed_sentences(text)))
    return any(map(_is_abuse, sentences(left)))


def _cancels_only_messages(text: str) -> bool:
    """ "Cancel these messages" is a STOP, and the order stays."""
    said = [" ".join(part.words) for part in typed_sentences(text)]
    left = [without_cancelled_messages(part) for part in said]
    return left != said and not any(map(_cancels, sentences(". ".join(left))))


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
        if _has(near, "nobody", "didnt", "never") and not _has(near, "home"):
            return True
        # "koi nahi aaya", "call nahi aaya", "aaya hi nahi"
        if words[i] == "came" and (_has(near, "nahi") or words[i + 1 : i + 2] == ("nahi",)):
            return True
        if words[i] == "call" and "nahi" in words[i + 1 : i + 3] and _has(words, "kiya", "did"):
            return True
        if words[i] == "call" and i and words[i - 1] in ("no", "didnt", "never"):
            return True
    didnt_come = not {("didnt", "come"), ("never", "come")}.isdisjoint(pairwise(words))
    # "kal aaya tha koi nahi": the "nobody" comes after the visit it denies.
    nobody_last = words[-2:] == ("koi", "nahi") and "came" in words
    return didnt_come or nobody_last


def _says_address_is_wrong(sentence: Sentence) -> bool:
    words = sentence.words
    if "address" not in words or _is_not_wrong(words):
        return False
    if sentence.question and "price" in words:
        # "Is there a charge for a new address?"
        return False
    # "Deliver to my old address" may be a wish, so only "the address is old" counts.
    old = "old" in words and not _has(words, "correct", "fine", *_DELIVER)
    return old or _has(words, "wrong", "new", "nahi", "not")


def _is_not_wrong(words: Sequence[str]) -> bool:
    # English puts the "not" first, Hindi and Tamil put it last. The order keeps
    # "the address is wrong, not correct" a wrong address.
    pairs = {("not", "wrong"), ("wrong", "nahi"), ("wrong", "illa")}
    return any(pair in pairs for pair in pairwise(words))


_RIGHT_ADDRESS = word_set(
    "address correct fine sure yes parcel send bring come wrong not nahi illa"
)


def _says_address_is_right(message: Sequence[Sentence], found: set[Intent]) -> bool:
    if found & {Intent.ADDRESS, Intent.CANCEL}:
        return False
    return any(
        "address" in sentence.words
        and _is_not_wrong(sentence.words) == _has(sentence.words, *_NEGATIVE, "wrong")
        and (_has(sentence.words, "correct", "fine") or _is_not_wrong(sentence.words))
        and set(sentence.words) <= _RIGHT_ADDRESS
        and not sentence.question
        for sentence in message
    )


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
