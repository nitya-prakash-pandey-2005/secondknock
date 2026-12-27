"""A kinder look at a message that the strict rules did not understand.

`rules.py` stops at the first word it does not know. That is right for a yes, and too careful
for a wish: whatever is found here is only shown to the customer, and nothing is written before
they say yes to it. So this module ignores strange words and looks for the wish between them.

It never finds a yes, a no or an opt-out, and it only fills in what the rules left open.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import date, timedelta

from secondknock.contracts import Intent, Slot, TemplateRef, Told, Understanding
from secondknock.understanding.address import split_address
from secondknock.understanding.answers import date_of, everyday_tag, speaks_tamil
from secondknock.understanding.families import (
    ABUSE,
    ACT,
    AGAIN,
    ALREADY,
    ANOTHER,
    ASKS,
    AT_LEAST,
    AT_THE_DOOR,
    BEFORE,
    BOUGHT,
    BOUGHT_ONLINE,
    CALL_ME,
    CANCEL,
    CASH,
    CHARGE,
    CHEAPER,
    COMES_BACK,
    DONE,
    DRIVER,
    FOR_FREE,
    FOR_THIS_MUCH,
    GIVE,
    GIVE_ME,
    HALF,
    HUMAN,
    LEAVE,
    LEAVE_IT,
    MACHINE,
    MESSAGE,
    MONEY,
    NEXT_DOOR,
    NO_USE,
    NOT,
    NOT_YET_PAID,
    OCCASIONS,
    OFFER,
    ONLINE,
    ONLY,
    OTHER_THINGS,
    OUR_BUSINESS,
    OUR_PARCEL,
    PAID,
    PAY_THAT_WAY,
    PAYING,
    PLACES,
    REMOVE,
    RIGHT,
    SEND,
    SOMEONE,
    TALK,
    TELL_ME,
    WAIVED,
    WANT,
    WHERE_THEY_LIVE,
    Family,
    time_by_sound,
)
from secondknock.understanding.indic_forms import without_who_is_in
from secondknock.understanding.phrasing import talk_on_the_phone
from secondknock.understanding.rules import never_refused, wants_it_after_all
from secondknock.understanding.stories import (
    Story,
    far_day,
    is_away,
    leaves_us_the_choice,
    what_they_tell,
)
from secondknock.understanding.words import (
    TIME_WORDS,
    Clause,
    Typed,
    fold,
    folded_set,
    is_time_word,
    meaning_of,
    sentences,
    typed_sentences,
    word_set,
)


def look_again(
    text: str,
    read: Understanding,
    today: date,
    question: Sequence[TemplateRef],
    expecting_address: bool,
) -> Understanding:
    """`read` is what the rules made of `text`."""
    read = _look(text, read, today, question, expecting_address)
    return replace(read, told=_told(text)) if Intent.HUMAN in read.intents else read


def _told(text: str) -> Told | None:
    """What a person has to look at. None: they only want to talk to somebody."""
    if told := _TOLD.get(what_they_tell(text)):
        return told
    parts = typed_sentences(text)
    if any(map(_has_paid, parts)):
        return Told.HAS_PAID
    next_door = any(map(_names_next_door, parts)) or any(
        "neighbour" in sentence.words for sentence in sentences(text)
    )
    return Told.NEEDS_HELP if next_door else None


_TOLD: dict[Story | None, Told] = {
    Story.HAS_IT: Told.HAS_IT,
    Story.WRONG_NUMBER: Told.WRONG_NUMBER,
    Story.FOR_A_PERSON: Told.NEEDS_HELP,
}


def _look(
    text: str,
    read: Understanding,
    today: date,
    question: Sequence[TemplateRef],
    expecting_address: bool,
) -> Understanding:
    if Intent.OPT_OUT in read.intents or read.question is not None or read.aside:
        return read
    if read.intents == {Intent.ATTEMPT_DISPUTED} and never_refused(text):
        # Its "refuse" is what they deny.
        return read
    if read.address is not None:
        # A street can be called "Sunday Market Road".
        text = split_address(text, expecting_address)[1]
    if _ANOTHER_COMPANY.search(fold(text)):
        # "When do I get the refund for my train ticket" cancels nothing here.
        return Understanding(frozenset({Intent.OFF_TOPIC}), read.source, language=read.language)
    asked = {ref.key for ref in question}
    if ("ask_deliver_or_return" in asked and _chooses_the_return(text)) or (
        read.intents == {Intent.DENY} and _sends_it_back(text)
    ):
        return Understanding(frozenset({Intent.CANCEL}), read.source, language=read.language)
    if read.intents <= _NOT_NEEDED and not (read.day or read.on_date) and _has_another(text):
        return Understanding(frozenset({Intent.CANCEL}), read.source, language=read.language)
    if read.address and not read.wrong_part and what_they_tell(text) is Story.ANOTHER_PLACE:
        # "To my office, near City Mall": the street that the courier has does not go with it.
        read = replace(read, another_place=True)
    if story := _with_their_story(text, read):
        return story
    if Intent.PREPAID in read.intents and any(map(_has_paid, typed_sentences(text))):
        # "The money went online last week" asks for no new payment.
        return replace(read, intents=read.intents - {Intent.PREPAID} | {Intent.HUMAN})
    if not _has_a_gap(read):
        return _with_online_payment(text, read)
    if read.intents <= _NOT_NEEDED and _asks_for_another_thing(text):
        # "Is it very hot today?" names a day and asks for no delivery.
        return Understanding(frozenset({Intent.OFF_TOPIC}), read.source, language=read.language)
    wishes = _wishes(text, read)
    talks_of_paying = not asked.isdisjoint(("open_cod", "ask_payment_or_day"))
    time = _wished_time(text, today, talks_of_paying)
    if not (time and time.day) and (day := far_day(text, today)):
        time = _Time(day, time.slot if time else None)
    found = set(read.intents - {Intent.UNKNOWN}) | wishes
    before = read
    if time and Intent.HUMAN not in found:
        if time.day and not (read.day or read.on_date):
            read = replace(read, on_date=time.day)
        if time.slot and not read.slot:
            read = replace(read, slot=time.slot)
        if read != before:
            found.add(Intent.RESCHEDULE)
    if found <= {Intent.DENY, Intent.OFF_TOPIC} and what_they_tell(text) in _STILL_WANTED:
        found = {Intent.RESCHEDULE}
    if not found and _wants_it_sent_again(text):
        found.add(Intent.RESCHEDULE)
    if not found and _gives_it_up(text):
        found.add(Intent.CANCEL)
    if not found and _is_about_something_else(text):
        found.add(Intent.OFF_TOPIC)
    if not found or (found == read.intents and read == before):
        return read
    if Intent.ABUSE in found:
        found.discard(Intent.OFF_TOPIC)
    if before.needs_clarification:
        # "Yes, Thursday 6th evening", and the 6th is a Wednesday: we show the day again.
        found.discard(Intent.CONFIRM)
    if found >= {Intent.CANCEL, Intent.RESCHEDULE} and wants_it_after_all(text):
        found = found - {Intent.CANCEL} | {Intent.DENY}
    both_ways = Intent.CANCEL in found and bool(
        found & {Intent.RESCHEDULE, Intent.PREPAID, Intent.ADDRESS}
    )
    return replace(read, intents=frozenset(found), needs_clarification=both_ways)


_FOR_SOMEBODY = frozenset({Intent.HUMAN, Intent.ABUSE, Intent.ATTEMPT_DISPUTED})


def _with_their_story(text: str, read: Understanding) -> Understanding | None:
    """None if the message holds no story, or says more than the story does."""
    if read.intents & _FOR_SOMEBODY:
        return None
    story = what_they_tell(text)
    if story in (Story.HAS_IT, Story.WRONG_NUMBER):
        # The courier says "not delivered", or this is a stranger. No van and no return is right.
        return Understanding(frozenset({Intent.HUMAN}), read.source, language=read.language)
    names_no_place = read.address is None and read.wrong_part is None
    if story is Story.ANOTHER_PLACE and names_no_place and Intent.CANCEL not in read.intents:
        # "Deliver to my office tomorrow": with the day alone, the van would come to the old place.
        found = read.intents - {Intent.UNKNOWN, Intent.CONFIRM, Intent.DENY} | {Intent.ADDRESS}
        return replace(read, intents=found, needs_clarification=False, another_place=True)
    has_time = bool(read.day or read.on_date or read.slot)
    says_no_more = read.intents <= _NOT_NEEDED | {Intent.OFF_TOPIC}
    if story is Story.FOR_A_PERSON and says_no_more and not has_time:
        return Understanding(frozenset({Intent.HUMAN}), read.source, language=read.language)
    return None


_STILL_WANTED = (Story.SOMEONE_ELSE_TAKES_IT, Story.NEVER_CAME)

# "Kahin aur se le liya". The "aur" in the middle also means "and".
_FROM_ELSEWHERE = re.compile(
    r"(?:kahi[n]?|कहीं|dusri jagah|दूसरी जगह) (?:aur |और )?(?:se |से )"
    r"(?:le|khareed|kharid|mangwa|ले|खरीद|मंगवा) ?(?:liya|li|लिया|ली)(?!\w)"
)
_NOT_NEEDED = frozenset({Intent.DENY, Intent.RESCHEDULE, Intent.UNKNOWN})


def _has_another(text: str) -> bool:
    """ "I bought one from the shop": the rules may see only the "bought" and a "no"."""
    if _FROM_ELSEWHERE.search(fold(text)):
        return True
    words = [word for part in typed_sentences(text) for word in part.words]
    if SEND.is_in(words) or WHERE_THEY_LIVE.is_in(words):
        return False
    return BOUGHT.is_in(words) and ANOTHER.is_in(words)


def _with_online_payment(text: str, read: Understanding) -> Understanding:
    """ "I will pay online, bring it on Thursday morning": the rules may see only the day."""
    if read.intents != {Intent.RESCHEDULE}:
        return read
    if Intent.PREPAID in _wishes(text, read):
        return replace(read, intents=read.intents | {Intent.PREPAID})
    return read


def _has_a_gap(read: Understanding) -> bool:
    has_day, has_slot = bool(read.day or read.on_date), bool(read.slot)
    # Without a day and a slot, "bring" and "come" may be only a part of what was said.
    vague = (
        read.intents in ({Intent.RESCHEDULE}, {Intent.ATTEMPT_DISPUTED})
        and read.address is None
        and not has_slot
    )
    return (
        read.needs_clarification or Intent.UNKNOWN in read.intents or has_day != has_slot or vague
    )


# --- the day and the slot --------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class _Time:
    day: date | None
    slot: Slot | None


@dataclass(frozen=True, slots=True)
class _Mention[Value: (date, Slot)]:
    """A day or a slot in the message, and how much the words around it ask for it."""

    value: Value
    weight: int
    at: int
    # An hour such as "2 pm". A slot in words is clearer.
    is_hour: bool = False
    # A day that stands beside a part of the day.
    is_exact: bool = False


_REFUSED_AFTER = word_set("nahi na mat illa venam maaten nosend notdo nocome nocomeplease nodo")
_REFUSED_BEFORE = word_set("not dont didnt cant never insteadof no")
_AWAY = word_set("unavailable closed band")
_PAST = word_set("tha came did kiya was said yesterday nocome nocall refused paid nodo cancelled")
_REQUEST = word_set("bring send come aana dena karo want take delivered chuno")
_SUITS = word_set("fine good correct available home hoga")
# "Will the same person come?" asks about the driver. It sounds like "ravivaar".
_WILL_THEY_COME = re.compile(r"\?(?:varuva+r?a+|வருவா(?:ரா|ங்களா|னா))$")
_ARRIVES = re.compile(r"\?(?:aaung|aung|laut|loat|varuv|pahunch)|\?(?:आऊं|लौट|पहुंच|வருவ|திரும்ப)")
_LIMITS_BEFORE = word_set("after before since until")
_LIMITS_AFTER = word_set("baad pehle after before until")
_CORRECTS = word_set("sorry nahi no illa instead not")
# "Saayangaalam podhum": the evening is fine.
_IS_ENOUGH = word_set(
    """podhum pothum podum poothum nallarukkum nallaarukkum nallarkum போதும் போதுங்க
    நல்லாருக்கும் நல்லாயிருக்கும் நல்லது"""
)
_IF_THEY_COME = word_set("vandha vandhaa vantha வந்தா வந்தால் வந்தாலே")
_MONEY_COMES = Family("salary cash money", "paise paisa pagaar tankhwah", "sambalam panam kaasu")
_CONSIDERED, _LIKELY, _ASKED = 1, 2, 3
_SLOTS = {slot.value: slot for slot in Slot} | {"night": Slot.EVENING}


def _wished_time(text: str, today: date, talks_of_paying: bool) -> _Time | None:
    clauses = [clause for sentence in sentences(text) for clause in sentence.clauses]
    tamil = speaks_tamil([word for part in typed_sentences(text) for word in part.words])
    message = [_plainly(clause, tamil) for clause in clauses]
    every = [word for words in message for word in words]
    names_both = any(_names_day(w) for w in every) and any(_slot_of(w) for w in every)
    days: list[_Mention[date]] = []
    slots: list[_Mention[Slot]] = []
    corrected_at = -1
    offset = 0
    for words in message:
        places = [i for i, word in enumerate(words) if is_time_word(word)]
        if any(_is_a_limit(words, i) for i in places if _names_day(words[i])):
            return _from_the_day_after(text, message, today)
        for i in places:
            weight = _weight(words, i, places, names_both, talks_of_paying)
            if weight is None:
                continue
            if day := date_of(words[i], today):
                exact = any(j in places and _slot_of(words[j]) for j in (i - 1, i + 1))
                days.append(_Mention(day, weight, offset + i, is_exact=exact))
            if slot := _slot_of(words[i]):
                slots.append(_Mention(slot, weight, offset + i, words[i].startswith("hour_")))
        corrected_at = max(
            [corrected_at, *(offset + i for i, word in enumerate(words) if word in _CORRECTS)]
        )
        offset += len(words) + 1
    if leaves_us_the_choice(text) and (len(days) > 1 or len(slots) > 1):
        # "Wednesday or Thursday evening": the first one is the soonest that suits them.
        days, slots = sorted(days, key=lambda day: day.value)[:1], slots[:1]
    day, day_unclear = _settle(days, corrected_at)
    slot, slot_unclear = _settle(slots, corrected_at)
    if slot is None and not slot_unclear and "anytime" in every and day:
        # The last slot is the one that is still open whichever day they take.
        slot = Slot.EVENING
    if day_unclear or (day is None and slot is None):
        return None
    return _Time(day, slot)


def _from_the_day_after(text: str, message: Sequence[Sequence[str]], today: date) -> _Time | None:
    """ "After Friday" and "out of town till Friday" name the first day that does not fit."""
    every = [word for words in message for word in words]
    days = {day for word in every if (day := date_of(word, today))}
    slots = {slot for word in every if (slot := _slot_of(word))}
    ends = not _STARTS_AFTER.isdisjoint(every) or ("until" in every and is_away(text))
    if len(days) != 1 or not ends or not _ENDS_BEFORE.isdisjoint(every):
        return None
    return _Time(days.pop() + timedelta(days=1), slots.pop() if len(slots) == 1 else None)


_STARTS_AFTER, _ENDS_BEFORE = word_set("after baad"), word_set("before pehle since")


def _plainly(clause: Clause, tamil: bool) -> list[str]:
    """The meanings of a clause. An unknown word gets the meaning of a word that sounds alike."""
    plain = []
    for word in clause.words:
        if not word.startswith("?") or _ARRIVES.match(word) or _WILL_THEY_COME.match(word):
            plain.append(word)
            continue
        said = word[1:]
        if said in _IS_ENOUGH or said in _IF_THEY_COME:
            plain.append("fine" if said in _IS_ENOUGH else "come")
            continue
        tag = everyday_tag(said, tamil)
        tags = {"bring": "send", "be": "available", "take": "take", "fine": "fine", "not": "nahi"}
        # "மதியத்துக்கு மாத்துங்க" asks for the afternoon.
        tags |= {"go": "karo", "change": "karo", "dont": "mat"}
        plain.append(time_by_sound(said, tamil) or tags.get(tag or "", word))
    return plain


def _names_day(word: str) -> bool:
    return is_time_word(word) and (word not in _SLOTS) and not word.startswith("hour_")


def _slot_of(word: str) -> Slot | None:
    if word == "tonight":
        return Slot.EVENING
    return _SLOTS.get(word.removeprefix("hour_")) if word in TIME_WORDS else None


def _is_a_limit(words: Sequence[str], at: int) -> bool:
    """True for "after friday" and "kal ke baad". "After friday" is no friday."""
    if at and words[at - 1] in _LIMITS_BEFORE:
        return True
    after = [word for word in words[at + 1 :] if not is_time_word(word)][:1]
    return bool(after) and after[0] in _LIMITS_AFTER and words[at + 1 : at + 2] == after


def _weight(
    words: Sequence[str], at: int, places: Sequence[int], names_both: bool, talks_of_paying: bool
) -> int | None:
    """None if the day is refused or over."""
    group_end = at
    while group_end + 1 in places:
        group_end += 1
    group_start = at
    while group_start - 1 in places:
        group_start -= 1
    following = next((i for i in places if i > group_end), len(words))
    previous = max((i for i in places if i < group_start), default=-1)
    before, after = words[previous + 1 : group_start], words[group_end + 1 : following]
    # The words before the first day belong to it, and so do all words after the last one.
    if not _REFUSED_BEFORE.isdisjoint(before[-2:]) and not _asks_politely(before):
        return None
    if not (_REFUSED_AFTER | _AWAY).isdisjoint(after):
        return None
    beside = {*before, *after}
    if not _AWAY.isdisjoint(before) and _REQUEST.isdisjoint(after):
        return None
    if not _PAST.isdisjoint(beside) and _REQUEST.isdisjoint(after):
        return None
    if any(_ARRIVES.match(word) for word in after):
        return _CONSIDERED
    if not (_REQUEST | _SUITS).isdisjoint(beside):
        return _ASKED
    strange = any(word.startswith("?") for word in words)
    if names_both or not strange:
        return _LIKELY
    money = any(word == "cash" or word[1:] in _MONEY_COMES for word in words)
    return _CONSIDERED if money and talks_of_paying else None


def _asks_politely(before: Sequence[str]) -> bool:
    """ "Can't you come tomorrow" asks for tomorrow."""
    return "cant" in before and "come" in before


def _settle[Value: (date, Slot)](
    mentions: list[_Mention[Value]], corrected_at: int
) -> tuple[Value | None, bool]:
    """Return the one that is meant, or say that it is unclear which."""
    named = [mention for mention in mentions if not mention.is_hour] or mentions
    if not named:
        return None, False
    # "The money comes today, I can pay tomorrow evening": a day with an hour is meant more.
    named = [mention for mention in named if mention.is_exact] or named
    best = max(mention.weight for mention in named)
    chosen = [mention for mention in named if mention.weight == best]
    if len({mention.value for mention in chosen}) == 1:
        return chosen[0].value, False
    after_correction = [mention for mention in chosen if mention.at > corrected_at >= 0]
    if len({mention.value for mention in after_correction}) == 1:
        return after_correction[0].value, False
    return None, True


# --- other wishes ----------------------------------------------------------------------


def _wishes(text: str, read: Understanding) -> set[Intent]:
    found: set[Intent] = set()
    parts = typed_sentences(without_who_is_in(talk_on_the_phone(fold(text))))
    whole = Typed(tuple(word for part in parts for word in part.words))
    talks_of_cash = CASH.is_in(whole.words)
    for part in parts:
        if _has_paid(part) or (read.address is None and _names_next_door(part)):
            found.add(Intent.HUMAN)
        if _wants_it_cheaper(part):
            found.add(Intent.DISCOUNT_DEMAND)
        if _does_not_want_it(part):
            found.add(Intent.CANCEL)
        if ABUSE.is_in(part.words):
            found.add(Intent.ABUSE)
        if _pays_online(part, talks_of_cash):
            found.add(Intent.PREPAID)
    if _wants_a_person(whole):
        # "Give me the manager's number. I have to talk to him."
        found.add(Intent.HUMAN)
    if Intent.HUMAN in found:
        # Who has paid already has no payment to change.
        found.discard(Intent.PREPAID)
    if _has_another(text):
        found.add(Intent.CANCEL)
    return found


def _wants_a_person(part: Typed) -> bool:
    words = part.words
    if MACHINE.is_in(words) and NOT.is_in(words):
        return True
    wants_one = TALK.is_in(words) or WANT.is_in(words) or GIVE_ME.is_in(words)
    if HUMAN.is_in(words) and wants_one:
        return True
    # "Ask the driver to call me before he comes" needs no person at our desk.
    for_the_driver = DRIVER.is_in(words) or BEFORE.is_in(words)
    someone = SOMEONE.is_in(words) or HUMAN.is_in(words)
    return CALL_ME.is_in(words) and someone and not (for_the_driver or NOT.is_in(words))


_NEAR = 4


def _has_paid(part: Typed) -> bool:
    words = part.words
    if NOT_YET_PAID.is_in(words) or CHEAPER.is_in(words):
        return False
    if part.question and not DONE.is_in(words):
        return False
    if PAID.is_in(words):
        return True
    if NOT.is_in(words):
        return False
    if PAYING.is_in(words) and ALREADY.is_in(words) and DONE.is_in(words):
        return True
    # "Paise de diye": the verb stands close behind the money.
    return any(
        word in PAYING and DONE.is_in(words[i + 1 : i + _NEAR]) for i, word in enumerate(words)
    )


def _pays_online(part: Typed, talks_of_cash: bool) -> bool:
    """ "Can I pay by card" and "switch it to online". A question counts: we only propose it."""
    words = part.words
    # "Kal ka kardo" says "do it". It only sounds like "card".
    named = tuple("" if meaning_of(word) == "karo" else word for word in words)
    if BOUGHT_ONLINE.is_in(words) or _has_paid(part) or not ONLINE.is_in(named):
        return False
    at = next(i for i in range(len(named)) if ONLINE.is_in(named[i : i + 2]))
    # English says "not online". Hindi and Tamil say "cash nahi, online" and "online nahi".
    if _NO_ENGLISH.intersection(words[max(0, at - 3) : at]) or NOT.is_in(words[at + 1 : at + 4]):
        return False
    return talks_of_cash or PAY_THAT_WAY.is_in(words)


_NO_ENGLISH = word_set("not no dont never wont cant didnt without")


def _names_next_door(part: Typed) -> bool:
    """We hand the parcel only to the customer's own door, so a person must agree to this."""
    if NOT.is_in(part.words):
        return False
    # "Gate pe de dena" may mean that they come to the gate. "Gate pe rakh dena" does not.
    return (NEXT_DOOR.is_in(part.words) and GIVE.is_in(part.words)) or (
        AT_THE_DOOR.is_in(part.words) and LEAVE.is_in(part.words)
    )


def _wants_it_cheaper(part: Typed) -> bool:
    words = part.words
    if AT_LEAST.is_in(words):
        return False
    if WAIVED.is_in(words) and MONEY.is_in(words):
        return True
    if FOR_FREE.is_in(words) and (MONEY.is_in(words) or OUR_PARCEL.is_in(words)):
        return True
    if CHARGE.is_in(words) and REMOVE.is_in(words):
        return True
    if OFFER.is_in(words) and not NOT.is_in(words):
        return True
    if WANT.is_in(words) and _FOR_ME.intersection(words) and MONEY.is_in(words):
        # "For this trouble I want money"
        return not (part.question or NOT.is_in(words) or ONLINE.is_in(words))
    if HALF.is_in(words) and (MONEY.is_in(words) or PAYING.is_in(words)):
        return True
    if FOR_THIS_MUCH.is_in(words) and any(map(_is_an_amount, words)):
        return True
    has_amount = MONEY.is_in(words) or any(word.isdigit() for word in words)
    return CHEAPER.is_in(words) and (has_amount or ACT.is_in(words))


_FOR_ME = word_set("mujhe mujhko muje मुझे मुझको enakku enaku எனக்கு")
# Below are hours and house numbers, and above are pincodes.
_AMOUNTS = range(50, 100_000)


def _is_an_amount(word: str) -> bool:
    return word.isdigit() and int(word) in _AMOUNTS


def _does_not_want_it(part: Typed) -> bool:
    words = part.words
    about_something_else = (ASKS, MONEY, PAYING, MACHINE, MESSAGE, HUMAN)
    if part.question or any(family.is_in(words) for family in about_something_else):
        return False
    if CANCEL.is_in(words) and not (NO_USE.is_in(words) or COMES_BACK.is_in(words)):
        return not (NOT.is_in(words) or DONE.is_in(words))
    if any(is_time_word(word) for word in part.meanings):
        # "Not tomorrow" refuses a day.
        return False
    refuses = WANT.is_in(words) and NOT.is_in(words) and not PLACES.is_in(words)
    return refuses or NO_USE.is_in(words)


def _chooses_the_return(text: str) -> bool:
    """ "No, cancel is right" and "cancel hi karo", after "Bring it or send it back?"."""
    parts = typed_sentences(text)
    if any(part.question or SEND.is_in(part.words) for part in parts):
        return False
    for part in parts:
        said = [i for i, word in enumerate(part.words) if word in CANCEL]
        after = part.words[said[0] + 1 :] if said else ()
        if said and not NOT.is_in(after) and (ONLY.is_in(after) or RIGHT.is_in(part.words)):
            return True
    return False


def _sends_it_back(text: str) -> bool:
    """ "It is not needed, take it back" is more than a no."""
    return any(
        CANCEL.is_in(part.words) and _does_not_want_it(part) for part in typed_sentences(text)
    )


_TRY = folded_set("try ट्राई koshish कोशिश")
_TRY_AGAIN = re.compile(
    r"(?<!\S)(?:phir|fir|phr|फिर) (?:se|से) (?:(?:ek baar|एक बार) )?(?:try|koshish|ट्राई|कोशिश)(?!\S)"
)


def _wants_it_sent_again(text: str) -> bool:
    return any(
        (SEND.is_in(part.words) or not _TRY.isdisjoint(part.words))
        and (AGAIN.is_in(part.words) or _TRY_AGAIN.search(fold(text)))
        and not NOT.is_in(part.words)
        for part in typed_sentences(text)
    )


_BY_MISTAKE = re.compile(
    r"(?:galti se|galati se|गलती से|by mistake|by accident|accidentally|தப்பா|தவறுதலா"
    r"|thappa|thavarudhala)"
)
_DONT_SEND = re.compile(
    r"(?:mat|na|मत|न) (?:bhej|भेज|laa|la|ला)|dont (?:send|bring|deliver)|அனுப்பாதீங்க|anuppadhinga"
)


def _gives_it_up(text: str) -> bool:
    if _BY_MISTAKE.search(fold(text)) and _DONT_SEND.search(fold(text)):
        # "It was ordered by mistake, don't send it"
        return True
    return any(LEAVE_IT.is_in(part.words) for part in typed_sentences(text))


# --- something else entirely -----------------------------------------------------------

_ANOTHER_COMPANY = re.compile(
    r"(?<!\w)(?:train|flight|bus|movie|cinema|railway|metro|plane|ट्रेन|फ्लाइट|बस|मूवी|रेल|டிரெயின்|ட்ரெயின்|ரயில்"
    r"|பஸ்|படம்) (?:ka |ki |का |की )?(?:ticket|tickets|tikat|booking|टिकट|டிக்கெட்)(?!\w)"
)


def _is_about_something_else(text: str) -> bool:
    """A question without one word about a parcel. We say what we can help with."""
    parts = typed_sentences(text)
    words = [word for part in parts for word in part.words]
    asks = any(part.question for part in parts) or ASKS.is_in(words) or TELL_ME.is_in(words)
    if TALK.is_in(words) or HUMAN.is_in(words):
        return False
    if OCCASIONS.is_in(words) and _asks_in_tamil(words[-1]):
        return not OUR_BUSINESS.is_in(words)
    if _names_another_thing(words) and not OUR_PARCEL.is_in(words):
        # "Mujhe loan chahiye" and "book me a cab" ask for it without a question.
        asks = asks or _asks_in_tamil(words[-1])
        asks = asks or WANT.is_in(words) or ACT.is_in(words) or SEND.is_in(words)
        return asks or words[0] in _ASKS_FOR_IT
    return asks and len(words) > 2 and not OUR_BUSINESS.is_in(words)


def _asks_for_another_thing(text: str) -> bool:
    parts = typed_sentences(text)
    words = [word for part in parts for word in part.words]
    if SEND.is_in(words) and any(is_time_word(word) for part in parts for word in part.meanings):
        # "I was at a wedding, send it the day after tomorrow"
        return False
    return _names_another_thing(words) and _is_about_something_else(text)


def _names_another_thing(words: Sequence[str]) -> bool:
    """ "மாலை" is the evening. It has the sounds of "மழை", the rain."""
    return OTHER_THINGS.is_in([word for word in words if meaning_of(word) not in TIME_WORDS])


def _asks_in_tamil(last: str) -> bool:
    """Tamil asks with a long "a" at the end of the verb: "aayiduchaa" is "has it happened?"."""
    return last.endswith(("ா", "ucha", "uchaa", "uma", "umaa"))


_ASKS_FOR_IT = word_set("can could do does did is are will tell say sing book play show")
