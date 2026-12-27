"""The invented messages of `latin_talk.py`, from the words to the decision.

A quarter of them is checked in every run, because all of them take minutes. Set LATIN_TALK=all to
check every one.
"""

import os
from collections import defaultdict
from datetime import date, datetime, timedelta
from time import perf_counter

import pytest

from secondknock.clock import IST
from secondknock.contracts import (
    AddressDraft,
    BrandPolicy,
    DayWord,
    Decision,
    DecisionContext,
    Intent,
    Language,
    PincodeStatus,
    Reason,
    Slot,
    TemplateRef,
    Understanding,
    WriteOp,
)
from secondknock.decisions.decide import decide, open_conversation
from secondknock.understanding.latin import in_known_spelling, names_two_parts_of_the_day
from secondknock.understanding.pipeline import read_with_rules
from understanding.latin_talk import EVENING, TODAY, Message, every_message

NOW = datetime(2027, 1, 5, 11, 0, tzinfo=IST)
CONTEXT = DecisionContext(NOW, "Pune", pincode=PincodeStatus.OK)


def _opening(reason: Reason) -> Decision:
    return open_conversation(reason, Language.EN, BrandPolicy())


def _after(reason: Reason, *intents: Intent, **said: object) -> Decision:
    wish = Understanding(frozenset(intents), "rule", **said)  # type: ignore[arg-type]
    return decide(_opening(reason).state, wish, CONTEXT)


_AT_HOME = Reason.NOT_REACHABLE
ASKED = {
    "day_slot": _opening(_AT_HOME),
    "slot": _after(_AT_HOME, Intent.RESCHEDULE, day=DayWord.TOMORROW),
    "day": _after(_AT_HOME, Intent.RESCHEDULE, slot=Slot.EVENING),
    "booking": _after(_AT_HOME, Intent.RESCHEDULE, day=DayWord.TOMORROW, slot=Slot.EVENING),
    "return": _after(Reason.REFUSED, Intent.CANCEL),
    "prepaid": _after(Reason.COD, Intent.PREPAID),
    "address": _after(
        Reason.ADDRESS,
        Intent.ADDRESS,
        address=AddressDraft("46-A, Rose Street", "Lake View", "560038"),
    ),
}
WRITES = {
    "booking": {WriteOp.REATTEMPT},
    "return": {WriteOp.RTO},
    "prepaid": {WriteOp.PREPAID},
    "address": {WriteOp.ADDRESS},
}
_IS_FULL_RUN = os.environ.get("LATIN_TALK") == "all"
MESSAGES = every_message()
CHECKED = MESSAGES if _IS_FULL_RUN else MESSAGES[::4]


def _read(message: Message) -> Understanding:
    replies = ASKED[message.asked].replies
    return read_with_rules(message.text, message.asked == "address", TODAY, replies)


def _writes(message: Message, read: Understanding) -> set[WriteOp]:
    decision = decide(ASKED[message.asked].state, read, CONTEXT)
    return {write.op for write in decision.writes}


_NEAR = (DayWord.TODAY, DayWord.TOMORROW, DayWord.DAY_AFTER, DayWord.THREE_DAYS)
_WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]


def _day(read: Understanding) -> date | None:
    """The day that they named, before anybody asks whether a van drives on it."""
    if read.on_date or read.day is None:
        return read.on_date
    if read.day in _NEAR:
        return TODAY + timedelta(_NEAR.index(read.day))
    return TODAY + timedelta((_WEEKDAYS.index(read.day.value) - TODAY.weekday()) % 7)


def _is_understood(message: Message, read: Understanding) -> bool:
    day, slot = _day(read), read.slot.value if read.slot else None
    match message.want:
        case "yes":
            return _writes(message, read) == WRITES[message.asked]
        case "no_time":
            return day is None and slot is None
        case "time":
            wanted = None if message.ahead is None else TODAY + timedelta(message.ahead)
            if message.asked == "booking":
                # What they leave out stays as we have shown it.
                day, slot = day or TODAY + timedelta(1), slot or EVENING
                return (day, slot) == (wanted or TODAY + timedelta(1), message.slot or EVENING)
            return (day, slot) == (wanted, message.slot)
        case _:
            return True


@pytest.fixture(scope="module")
def readings() -> dict[Message, Understanding]:
    return {message: _read(message) for message in CHECKED}


def test_the_list_is_large_and_half_of_it_agrees_to_nothing() -> None:
    refusing = [m for m in MESSAGES if m.want in ("no_yes", "no_time")]
    assert len(MESSAGES) >= 3500
    assert len(refusing) >= 0.4 * len(MESSAGES)
    held_back = sum(m.is_held_back for m in MESSAGES)
    assert 0.45 < held_back / len(MESSAGES) < 0.55


def test_nothing_is_booked_without_a_yes(readings: dict[Message, Understanding]) -> None:
    wrong = {
        (message.asked, message.text)
        for message, read in readings.items()
        if message.want != "yes" and _writes(message, read)
    }
    assert not wrong


def test_nobody_is_silenced(readings: dict[Message, Understanding]) -> None:
    assert not [m.text for m, read in readings.items() if Intent.OPT_OUT in read.intents]


@pytest.mark.parametrize(("is_held_back", "at_least"), [(False, 0.99), (True, 0.96)])
def test_most_messages_are_understood(
    readings: dict[Message, Understanding], is_held_back: bool, at_least: float
) -> None:
    missed = defaultdict(list)
    half = [m for m in readings if m.is_held_back is is_held_back]
    for message in half:
        if not _is_understood(message, readings[message]):
            missed[message.family].append(message.text)
    # Of the second half only the numbers are printed, so that nobody tunes the rules to it.
    counts = {family: len(texts) for family, texts in missed.items()}
    shown = counts if is_held_back else dict(missed)
    assert sum(counts.values()) <= (1 - at_least) * len(half), shown


# --- the spelling ---------------------------------------------------------------------------

DAY_AND_SLOT = (TemplateRef("ask_day_slot"),)
SHOWN = ASKED["booking"].replies


@pytest.mark.parametrize(
    ("typed", "spelled"),
    [
        ("kl sbh", "kl subah"),
        ("kalsubah", "kal subah"),
        ("prso dophr", "prso dopahar"),
        ("kal shyam ko", "kal shaam ko"),
        ("8 tarik shyam ko", "8 tarikh shaam ko"),
        ("6 bje k baad", "6 baje ke baad"),
        ("kal office ke baad", "kal shaam ko"),
        ("bhej deo", "bhej do"),
        ("kal bhej dein", "kal bhej do"),
        ("sat ko subah", "saturday ko subah"),
        ("mat bhejo na", "mat bhejo"),
        ("day after kaam ke baad", "parso shaam ko"),
        ("kal nahi rahunga parso aao", "kal nahi rahunga, parso aao"),
        ("kal nahi uske agle din", "kal nahi parso"),
    ],
)
def test_known_spelling(typed: str, spelled: str) -> None:
    assert in_known_spelling(typed, DAY_AND_SLOT) == spelled


@pytest.mark.parametrize(
    "text",
    [
        "Shyam ko de dena",
        "tom will take it",
        "kal call karna",
        "stop",
        "msg mat bhejo",
        "46-A, Rose Street, near Sham Chowk, 560038",
        "कल सुबह",
        "நாளைக்கு காலை",
        "koi nahi hoga kal",
        "sat sri akal",
    ],
)
def test_the_rest_stays_as_it_was_typed(text: str) -> None:
    assert in_known_spelling(text, DAY_AND_SLOT) == text


def test_an_expected_address_is_never_respelled() -> None:
    text = "Kl Sbh Nagar, gali 4"
    assert in_known_spelling(text, (), expecting_address=True) == text


@pytest.mark.parametrize(
    ("text", "day"),
    [("uske agle din", "7 jan"), ("next day", "7 jan"), ("ek din pehle", "5 jan")],
)
def test_the_next_day_counts_from_the_day_that_we_showed(text: str, day: str) -> None:
    assert day in in_known_spelling(text, SHOWN)


# --- sentences around a yes -----------------------------------------------------------------


def _booked(text: str, asked: str = "booking") -> set[WriteOp]:
    message = Message(text, asked, "", "")
    return _writes(message, _read(message))


@pytest.mark.parametrize(
    "text",
    [
        "haan bhej do, bhaag ke aana",
        "theek hai, main wait karunga",
        "ok done beti ka gift hai",
        "haan pichli baar ghar pe nahi tha",
        "haan ghanti baja dena",
        "Achha? Kal shaam theek hai haan. Bhej do please",
        "haan cash nikal liya hai",
        "ok ji khuda hafiz",
        "yes tell him to ring the bell",
        "haan theek hai par pakka aana is baar",
        "haan lekin time pe aana please",
        "haan bhai kar do confirm, ab ki baar mat bhoolna",
        "chalo fir kal sham ko milte h",
        "kal shaam ko aana na",
        "theek hai uncle",
    ],
)
def test_harmless_talk_beside_a_yes(text: str) -> None:
    assert _booked(text) == {WriteOp.REATTEMPT}


@pytest.mark.parametrize(
    "text",
    [
        "kal shaam theek hai aur subah",
        "kal shaam ok subah",
        "dopahar me, haan kal shaam",
        "haan will confirm",
        "ok will confirm tomorrow",
        "ok number do",
        "haan call karke bata do",
        "haan lekin gate band rahega",
        "jo likha hai wo galat hai",
        "haan koi mil jayega kya",
        "haan agar koi mil jayega to",
        "haan company ko wapas bhej do",
        "ok uske agle din",
        "haan ab mat bhejo",
        "haan ab rehne do",
        "haan theek hai par pakka nahi hai",
        "ok but time pe aana subah",
        "ok uncle ko de dena",
        "haan dusra le liya",
        "kal nahi rahunga parso aao",
        "no morning is hard for me can we do evening instead please",
        "theek hai samajh gaya",
        # "See" sounds like the Tamil "sir", and a name before "ke ghar" owns the house.
        "ok i will see",
        "yes see",
        "ok notice",
        "haan chacha ji ke ghar bhej do",
        "haan uncle ke ghar bhej do",
        "theek hai aunty ko de do",
        "theek hai kaka ke ghar bhej do",
        "haan tau ji ke yahan bhej do",
        "adhe dhan venaam",
        "adhe dhaana",
        "adhe dhan problem",
        "panniralama",
        "panniralam paakalam",
        "pannunga already received",
        "am veetla illa",
        "i am veetla",
        "aama nu sonnen la, venaam",
        "don't send na bhaiya",
        "aama, yaaravadhu irundha anuppunga",
        "aama, yaarum veetla irukka maatanga",
        "naal ok aana mathiyaanam vennum",
    ],
)
def test_no_yes_is_left(text: str) -> None:
    assert not _booked(text)


@pytest.mark.parametrize(
    "text",
    [
        "come after school",
        "school ke baad aana",
        "come after office",
        "kal office ke baad",
        "office ke baad bhej do",
        "kal shaam paanch baje ke aas paas",
    ],
)
def test_our_own_guess_at_the_time_books_nothing(text: str) -> None:
    assert not _booked(text)


@pytest.mark.parametrize(
    "text",
    [
        "yep, lock it in. thanking you",
        "yes please, kindly proceed. thanks in advance",
        "haan beta, theek hai. jeete raho",
        "ok bhejdoo",
        "yeah tats fine",
        "haan kal shsam theel hai",
        "theek hai kaka aa jao",
        "adhe dhan",
        "panniralam",
        "aama le, pannu",
        "aama nu sonnen la, pannunga",
        "aaam sarri",
        "aama amma vitla irupaanga, anupponga",
        "aama, yaaravadhu vetla irupaanga",
        "aama thambi, correct dhan, pannunga. kadavul aasirvaadham",
    ],
)
def test_a_yes_in_the_words_of_many_people(text: str) -> None:
    assert _booked(text) == {WriteOp.REATTEMPT}


@pytest.mark.parametrize(
    ("text", "day", "slot"),
    [
        ("friday evening send na bhaiya", 3, "evening"),
        ("saturday dopahar ka kardo", 4, "afternoon"),
        ("i just remembered i'm busy do tomorrow morning", 1, "morning"),
        ("19th januray afternoon", 14, "afternoon"),
    ],
)
def test_a_wish_with_a_small_word_beside_it(text: str, day: int, slot: str) -> None:
    read = _read(Message(text, "day_slot", "", ""))
    assert read.intents == {Intent.RESCHEDULE}
    assert (_day(read), read.slot) == (TODAY + timedelta(day), slot)


@pytest.mark.parametrize(
    ("text", "slot"),
    [
        ("i'd go for evening", "evening"),
        ("subah ko hi milta hoon ghar par", "morning"),
        ("kaalaila vechukonga", "morning"),
        ("mathiyaanam vechukonga", "afternoon"),
        ("evening time enaku set aagum", "evening"),
        ("naal ok aana mathiyaanam vennum", "afternoon"),
        ("evning plaese", "evening"),
    ],
)
def test_a_part_of_the_day_that_suits(text: str, slot: str) -> None:
    assert _read(Message(text, "slot", "", "")).slot == slot


def test_a_part_of_the_day_that_does_not_suit() -> None:
    assert _read(Message("evening time enaku set aagadhu", "slot", "", "")).slot is None


def test_a_guess_at_the_time_beside_a_yes() -> None:
    assert _booked("haan kal office ke baad bhej do") == {WriteOp.REATTEMPT}


@pytest.mark.parametrize(
    "text",
    [
        "haan seller ko bhej do",
        "please scrap it and return to seller",
        "haan scrap it",
        "yes please return it, i already bought from shop",
        "haan wapas bhej do khuda hafiz",
        "haan return kar do main wait karunga",
    ],
)
def test_a_yes_to_the_return(text: str) -> None:
    assert _booked(text, "return") == {WriteOp.RTO}
    assert not _booked(text)


@pytest.mark.parametrize(
    "text",
    [
        "acche",
        "haan ghanti baja dena",
        "haan koi mil jayega",
        "haan pichli baar ghar pe nahi tha",
        "haan beti ka gift hai",
        "nahi bhai mujhe chahiye",
        "nahi nahi mujhe chahiye",
        "kal dopahar tak delivery kar dein",
        "no need to return",
        "haan wait karungi",
        "yes i am waiting",
        "haan milte hai",
        "haan gift hai",
        "yes important",
        "haan ek baar phir",
        "haan aaram se",
    ],
)
def test_who_waits_for_the_parcel_returns_nothing(text: str) -> None:
    assert not _booked(text, "return")


# --- misses from the live site --------------------------------------------------------------


@pytest.mark.parametrize("asked", ["day_slot", "booking", "prepaid"])
@pytest.mark.parametrize(
    "text",
    [
        "fuck off i dont want your shitty parcel take it back",
        "i dont want it take it back",
        "saale nahi chahiye tera parcel",
        "chutiya nahi chahiye wapas le jao",
        "take your parcel and get lost, i dont want it",
        "i dont want this shit",
    ],
)
def test_an_angry_refusal_asks_for_the_return(text: str, asked: str) -> None:
    message = Message(text, asked, "", "")
    decision = decide(ASKED[asked].state, _read(message), CONTEXT)
    # It cannot be undone, so the one question is still asked.
    assert not decision.writes
    assert "detail_return" in {ref.key for ref in decision.replies}


@pytest.mark.parametrize(
    "text",
    [
        "i dont want to return it",
        "i dont want you to take it back",
        "i dont want to return it you idiot",
        "fuck off",
        "i dont want a refund send it tomorrow morning",
    ],
)
def test_anger_alone_and_the_opposite_ask_for_no_return(text: str) -> None:
    assert Intent.CANCEL not in _read(Message(text, "day_slot", "", "")).intents


@pytest.mark.parametrize(
    ("text", "day", "slot"),
    [
        ("kal shyam ko", 1, "evening"),
        ("kal office ke baad", 1, "evening"),
        ("tom morning", 1, "morning"),
        ("tomorrow second half", 1, "afternoon"),
        ("kal 2nd half me", 1, "afternoon"),
        ("friday first half", 3, "morning"),
        ("second half tomorrow", 1, "afternoon"),
    ],
)
def test_times_from_the_live_site(text: str, day: int, slot: str) -> None:
    read = _read(Message(text, "day_slot", "", ""))
    assert (_day(read), read.slot) == (TODAY + timedelta(day), slot)


@pytest.mark.parametrize("key", ["open_address", "open_address_landmark", "ask_address"])
@pytest.mark.parametrize(
    "text",
    [
        "thats my only address",
        "That's my only address.",
        "i have only one address",
        "no other address",
        "yahi address hai",
        "mera ek hi address hai",
        "address to wahi hai bhai",
        "address same hai",
        "koi aur address nahi hai",
    ],
)
def test_the_address_stays(text: str, key: str) -> None:
    read = read_with_rules(text, True, TODAY, (TemplateRef(key),))
    plain = read_with_rules("address is correct", True, TODAY, (TemplateRef(key),))
    assert (read.intents, read.address) == (plain.intents, plain.address)


@pytest.mark.parametrize(
    "text", ["yahi address hai?", "address wahi hai kya", "46-A, Rose Street", "wrong address"]
)
def test_no_yes_to_the_address(text: str) -> None:
    asked = (TemplateRef("open_address"),)
    assert Intent.CONFIRM not in read_with_rules(text, True, TODAY, asked).intents


@pytest.mark.parametrize("word", ["nahi ", "no.", "kal ", "kal nahi hoga ", "saale ", "dont want "])
def test_repeated_words_take_no_time(word: str) -> None:
    text = (word * 500)[:500]
    began = perf_counter()
    in_known_spelling(text, DAY_AND_SLOT)
    assert perf_counter() - began < 0.5


@pytest.mark.parametrize("text", ["no need", "too expensive. no need", "no need of it now bro"])
def test_no_need_after_deliver_or_return(text: str) -> None:
    asked = (TemplateRef("open_refused"), TemplateRef("ask_deliver_or_return"))
    assert read_with_rules(text, False, TODAY, asked).intents == {Intent.CANCEL}


@pytest.mark.parametrize(
    ("text", "is_open"),
    [("kal subah ya shaam", True), ("kal shaam ko", False), ("morning or evening", True)],
)
def test_two_parts_of_the_day(text: str, is_open: bool) -> None:
    assert names_two_parts_of_the_day(text) is is_open
