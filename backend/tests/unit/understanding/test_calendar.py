"""Calendar dates and clock hours, in the forms that people type in four languages."""

from datetime import date

import pytest

from secondknock.contracts import AddressDraft, DayWord, Intent, Slot, Understanding
from secondknock.understanding.dates import nearest_date
from secondknock.understanding.rules import understand_by_rules

MONDAY = date(2026, 12, 21)
WEDNESDAY_23 = date(2026, 12, 23)


def read(text: str, today: date = MONDAY) -> Understanding:
    return understand_by_rules(text, False, today)


@pytest.mark.parametrize(
    "text",
    [
        "23 December evening",
        "23rd December evening",
        "December 23 evening",
        "Dec 23rd, evening",
        "on the 23rd of December in the evening",
        "Wednesday, 23 December, evening",
        "23rd evening",
        "evening of 23rd",
        "come on the 23rd in the evening",
        "deliver on 23 evening",
        "23 evening",
        "23/12 evening",
        "23/12/2026 evening",
        "23-12-2026 evening",
        "2026-12-23 evening",
        "23.12.26 evening",
        "23 tarikh shaam",
        "23 tareekh ko shaam ko bhej do",
        "23 december ko shaam mein aana",
        "23 dec shaam",
        "23 ko shaam ko aana",
        "23 दिसंबर शाम",
        "23 दिसम्बर को शाम को भेज दो",
        "23 तारीख शाम",
        "२३ दिसंबर शाम",
        "बुधवार, 23 दिसंबर, शाम",
        "23 டிசம்பர் மாலை",
        "டிசம்பர் 23 மாலை",
        "23 தேதி மாலை",
        "23ஆம் தேதி மாலை வாருங்கள்",
        "புதன், 23 டிசம்பர், மாலை",
        "23 december saayangalam",
        "23 theethi maalai",
    ],
)
def test_a_date_and_a_slot(text: str) -> None:
    found = read(text)
    assert (found.day, found.on_date, found.slot) == (None, WEDNESDAY_23, Slot.EVENING)
    assert found.intents == {Intent.RESCHEDULE}
    assert not found.needs_clarification


@pytest.mark.parametrize(
    ("text", "today", "expected"),
    [
        ("2 January", date(2026, 12, 30), date(2027, 1, 2)),
        ("31 December", date(2027, 1, 1), date(2026, 12, 31)),
        ("2nd please", date(2026, 12, 30), date(2027, 1, 2)),
        ("30th please", date(2027, 1, 2), date(2026, 12, 30)),
        ("29 February", date(2028, 2, 27), date(2028, 2, 29)),
        ("19 December", MONDAY, date(2026, 12, 19)),
        ("30 December", MONDAY, date(2026, 12, 30)),
    ],
)
def test_the_missing_month_or_year_is_the_nearest(text: str, today: date, expected: date) -> None:
    assert read(text, today).on_date == expected


def test_a_date_that_does_not_exist() -> None:
    assert nearest_date(29, 2, None, MONDAY) is None
    assert nearest_date(29, 2, 2028, MONDAY) == date(2028, 2, 29)
    # No 31 November: 28 days back or 33 days ahead.
    assert nearest_date(31, None, None, date(2026, 11, 28)) == date(2026, 10, 31)


@pytest.mark.parametrize(
    "text",
    [
        "31 November evening",
        "29 February evening",
        "Friday, 23 December",
        "tomorrow 23 december",
        "23 or 24 December",
        "23 December or 24 December",
        "23rd or 24th",
        "after 23 December",
        "maybe 23 December",
        "December",
        "why 23 December?",
    ],
)
def test_a_doubtful_date_is_asked_about(text: str) -> None:
    found = read(text)
    assert found.on_date is None
    assert found.needs_clarification


@pytest.mark.parametrize(
    "text",
    [
        "I am home 24/7",
        "after 5 days",
        "2nd floor",
        "3rd time I am telling you",
        "I waited 23 minutes",
        "10-12 people came",
        "I may come",
        "order 23",
        "nobody came on 19 December",
        "I ordered it on 10 December",
        "not on 23 December",
        "5/2 baar bola",
    ],
)
def test_other_numbers_are_not_a_wish_for_a_date(text: str) -> None:
    assert read(text).on_date is None


def test_a_refused_date_and_another_one() -> None:
    assert read("not 23 December, 24 December please").on_date == date(2026, 12, 24)
    assert read("not on the 23rd").intents == {Intent.DENY}
    assert read("23 december ko nahi, kal aana").day is DayWord.TOMORROW


def test_a_date_that_says_the_same_as_a_day_word() -> None:
    assert read("tomorrow 22 December").on_date == date(2026, 12, 22)
    assert read("Tuesday, 22 December").on_date == date(2026, 12, 22)


def test_a_date_while_an_address_is_expected_is_not_an_address() -> None:
    found = understand_by_rules("23 December evening", True, MONDAY)
    assert (found.address, found.on_date) == (None, WEDNESDAY_23)
    house = understand_by_rules("23 Rose Street, 400050", True, MONDAY)
    assert house.address == AddressDraft("23 Rose Street", None, "400050")
    assert house.on_date is None


# --- hours ----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "slot"),
    [
        ("tomorrow after 6pm", Slot.EVENING),
        ("tomorrow after 5", Slot.EVENING),
        ("any time after 5 tomorrow", Slot.EVENING),
        ("tomorrow between 4 and 6 pm", Slot.EVENING),
        ("tomorrow between 4 and 6", Slot.EVENING),
        ("tomorrow from 5 to 7", Slot.EVENING),
        ("tomorrow 4-6", Slot.EVENING),
        ("tomorrow at 5", Slot.EVENING),
        ("tomorrow before 11 am", Slot.MORNING),
        ("tomorrow by 12", Slot.MORNING),
        ("tomorrow 9 to 11", Slot.MORNING),
        ("tomorrow 1-3 pm", Slot.AFTERNOON),
        ("tomorrow around 2 pm", Slot.AFTERNOON),
        ("kal 5 baje ke baad", Slot.EVENING),
        ("kal 6 ke baad aana", Slot.EVENING),
        ("kal 4 se 6 baje ke beech", Slot.EVENING),
        ("kal 4 aur 6 ke beech", Slot.EVENING),
        ("kal 11 baje se pehle", Slot.MORNING),
        ("कल 5 बजे के बाद", Slot.EVENING),
        ("कल 4 से 6 बजे के बीच", Slot.EVENING),
        ("நாளை 5 மணிக்கு மேல்", Slot.EVENING),
        ("நாளை 4 மணி முதல் 6 மணி வரை", Slot.EVENING),
        ("naalai 5 mani ku mela", Slot.EVENING),
    ],
)
def test_hours_inside_one_slot_choose_it(text: str, slot: Slot) -> None:
    found = read(text)
    assert (found.day, found.slot) == (DayWord.TOMORROW, slot)
    assert not found.needs_clarification


@pytest.mark.parametrize(
    "text",
    [
        "tomorrow after 2 pm",
        "tomorrow between 11 and 5",
        "tomorrow 11 am to 1 pm",
        "tomorrow before 3 pm",
        "kal 2 baje ke baad",
        "நாளை 11 மணி முதல் 2 மணி வரை",
    ],
)
def test_hours_in_two_slots_keep_the_day_and_ask_for_the_slot(text: str) -> None:
    found = read(text)
    assert (found.day, found.slot) == (DayWord.TOMORROW, None)
    assert found.needs_clarification


# --- any time -------------------------------------------------------------------------


@pytest.mark.parametrize(
    "text",
    [
        "anytime",
        "Any time is fine",
        "any time works for me",
        "any slot",
        "kabhi bhi",
        "kabhi bhi aa jao",
        "koi bhi time chalega",
        "कभी भी",
        "எப்போது வேண்டுமானாலும்",
        "eppo venumnalum",
    ],
)
def test_any_time_is_one_slot_to_confirm(text: str) -> None:
    found = read(text)
    assert (found.day, found.slot) == (None, Slot.EVENING)
    assert found.intents == {Intent.RESCHEDULE}


def test_any_time_keeps_the_day_and_a_named_slot() -> None:
    assert read("tomorrow any time") == read("any time tomorrow")
    assert read("tomorrow any time").day is DayWord.TOMORROW
    assert read("any time in the morning").slot is Slot.MORNING


@pytest.mark.parametrize(
    "text", ["not any time", "any time but not the evening", "can I cancel any time?", "sometime"]
)
def test_any_time_with_a_limit_chooses_nothing(text: str) -> None:
    assert read(text).slot is None


# --- a wish inside other talk ---------------------------------------------------------


def test_a_request_inside_a_long_story() -> None:
    found = read(
        "hello sir so yesterday I was in the office the whole day and my phone was on silent, "
        "then in the night I saw the missed call, my mother is also not well these days. "
        "please send him again tomorrow, any time after 5 is good for me. thank you"
    )
    assert (found.day, found.slot) == (DayWord.TOMORROW, Slot.EVENING)
    assert Intent.RESCHEDULE in found.intents


@pytest.mark.parametrize(
    "text",
    [
        "actually no make it evening",
        "no, make it evening",
        "nahi shaam ko",
        "नहीं, शाम को",
        "இல்லை, மாலை வாருங்கள்",
        "sorry, evening",
        "wait, evening instead",
    ],
)
def test_a_no_with_a_new_slot_is_a_correction(text: str) -> None:
    found = read(text)
    assert found.slot is Slot.EVENING
    assert Intent.RESCHEDULE in found.intents
    assert Intent.CONFIRM not in found.intents


@pytest.mark.parametrize(
    "text",
    [
        "இனி வேண்டாம், திருப்பி அனுப்புங்கள்",
        "வேண்டாம், திரும்ப அனுப்புங்கள்",
        "திருப்பி அனுப்பிடுங்க",
        "venam, thiruppi anuppunga",
        "இந்த பார்சல் வேண்டாம்",
    ],
)
def test_a_refusal_in_tamil_is_a_return(text: str) -> None:
    assert read(text).intents == {Intent.CANCEL}


@pytest.mark.parametrize("text", ["மீண்டும் அனுப்புங்கள்", "திரும்ப வாங்க", "thirumba anuppunga"])
def test_sending_again_in_tamil_is_not_a_return(text: str) -> None:
    assert Intent.CANCEL not in read(text).intents


# --- the address is right -------------------------------------------------------------


@pytest.mark.parametrize(
    "text",
    [
        "The address is correct, your driver is lazy",
        "address is correct",
        "my address is right",
        "address is not wrong",
        "address galat nahi hai",
        "address sahi hai",
        "पता सही है",
        "முகவரி சரி",
    ],
)
def test_a_right_address_is_an_empty_correction(text: str) -> None:
    found = read(text)
    assert found.address == AddressDraft()
    assert Intent.RESCHEDULE in found.intents
    assert Intent.ADDRESS not in found.intents


@pytest.mark.parametrize(
    "text",
    [
        "is the address correct?",
        "address is not correct",
        "the address is old",
        "address?",
        "address is wrong, not correct",
        "address galat hai, sahi nahi",
        "address is wrong not correct",
        "is the address not wrong?",
    ],
)
def test_a_doubt_about_the_address_is_not_a_right_one(text: str) -> None:
    assert read(text).address is None


def test_a_wrong_address_stays_wrong_beside_a_not() -> None:
    assert Intent.ADDRESS in read("address is wrong, not correct").intents
    assert Intent.ADDRESS in read("address is wrong not correct").intents
    assert Intent.ADDRESS in read("address galat hai, sahi nahi").intents


@pytest.mark.parametrize("text", ["please stop delivery today", "stop the delivery tomorrow"])
def test_stopping_a_delivery_is_not_a_wish_for_that_day(text: str) -> None:
    found = read(text)
    assert Intent.RESCHEDULE not in found.intents
    assert found.needs_clarification


def test_a_stop_to_calls_does_not_hide_a_wish() -> None:
    found = read("stop calling. Come tomorrow evening")
    assert (found.day, found.slot) == (DayWord.TOMORROW, Slot.EVENING)


@pytest.mark.parametrize(
    ("text", "slot"),
    [
        ("I meant evening", Slot.EVENING),
        ("shift to evening", Slot.EVENING),
        ("tomorrow late evening", Slot.EVENING),
    ],
)
def test_other_ways_to_name_a_slot(text: str, slot: Slot) -> None:
    assert read(text).slot is slot


def test_for_a_night_we_offer_the_evening_and_promise_no_hour() -> None:
    found = read("tomorrow night")
    assert (found.day, found.slot) == (DayWord.TOMORROW, Slot.EVENING)
    assert found.names_an_hour
    assert not found.needs_clarification


@pytest.mark.parametrize(
    ("text", "slot"),
    [
        ("yesterday evening", Slot.EVENING),
        ("Yesterday.", None),
        ("last night", None),
        ("beete kal shaam ko", Slot.EVENING),
        ("yesterday at 10 am", Slot.MORNING),
        ("நேற்று மாலை", Slot.EVENING),
    ],
)
def test_only_a_day_that_is_over_is_read_as_that_day(text: str, slot: Slot | None) -> None:
    # The decision then says that this time has passed, and offers the next one.
    u = read(text)
    assert u.intents == {Intent.RESCHEDULE}
    assert (u.on_date, u.slot, u.needs_clarification) == (date(2026, 12, 20), slot, False)


@pytest.mark.parametrize(
    "text",
    [
        "yesterday?",
        "nobody came yesterday",
        "not yesterday",
        "yesterday I was home",
        "yesterday evening your boy called",
        "it was yesterday",
        "yesterday or tomorrow",
        "stop, yesterday",
    ],
)
def test_a_story_about_yesterday_is_not_a_wish_for_it(text: str) -> None:
    assert read(text).on_date is None
