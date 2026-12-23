"""Expected values follow the client brief: today to today+3, no Sundays, three slots."""

from datetime import UTC, date, datetime, time, timedelta

import pytest

from secondknock.clock import IST
from secondknock.contracts import DayWord, Slot
from secondknock.understanding.dates import DateOffer, find_day, find_when, resolve
from secondknock.understanding.words import sentences

MONDAY = date(2026, 12, 21)
THURSDAY, FRIDAY, SATURDAY, SUNDAY = (MONDAY + timedelta(days=n) for n in (3, 4, 5, 6))
NEXT_MONDAY = MONDAY + timedelta(days=7)

DAY_WORDS = {
    DayWord.TODAY: ("today", "आज", "aaj", "இன்று", "inniku"),
    DayWord.TOMORROW: ("tomorrow", "कल", "kal", "நாளை", "naalai"),
    DayWord.DAY_AFTER: (
        "day after tomorrow",
        "परसों",
        "parso",
        "நாளை மறுநாள்",
        "naalai marunaal",
        "நாளன்னைக்கு",
    ),
    DayWord.THREE_DAYS: ("in 3 days", "तीन दिन बाद", "3 din baad", "3 நாள் கழித்து"),
    DayWord.MONDAY: ("Monday", "सोमवार", "somvar", "திங்கட்கிழமை", "thingal"),
    DayWord.TUESDAY: ("Tuesday", "मंगलवार", "mangalwar", "செவ்வாய்க்கிழமை", "sevvai"),
    DayWord.WEDNESDAY: ("Wednesday", "बुधवार", "budhwar", "புதன்கிழமை", "budhan"),
    DayWord.THURSDAY: ("Thursday", "गुरुवार", "guruvar", "வியாழக்கிழமை", "viyazhan"),
    DayWord.FRIDAY: ("Friday", "शुक्रवार", "shukravar", "வெள்ளிக்கிழமை", "velli"),
    DayWord.SATURDAY: ("Saturday", "शनिवार", "shanivar", "சனிக்கிழமை", "sani"),
    DayWord.SUNDAY: ("Sunday", "रविवार", "ravivar", "ஞாயிற்றுக்கிழமை", "nyayiru"),
}
SPELLINGS = [(word, day) for day, words in DAY_WORDS.items() for word in words]

# Offered day for each word (rows) and each weekday it is said on (Monday to Sunday),
# as days ahead. Worked out by hand from the brief.
OFFERED_DAYS_AHEAD = {
    DayWord.TODAY: (0, 0, 0, 0, 0, 0, 1),
    DayWord.TOMORROW: (1, 1, 1, 1, 1, 2, 1),
    DayWord.DAY_AFTER: (2, 2, 2, 2, 3, 2, 2),
    DayWord.THREE_DAYS: (3, 3, 3, 2, 3, 3, 3),
    DayWord.MONDAY: (0, 3, 3, 2, 3, 2, 1),
    DayWord.TUESDAY: (1, 0, 3, 2, 3, 3, 2),
    DayWord.WEDNESDAY: (2, 1, 0, 2, 3, 3, 3),
    DayWord.THURSDAY: (3, 2, 1, 0, 3, 3, 3),
    DayWord.FRIDAY: (3, 3, 2, 1, 0, 3, 3),
    DayWord.SATURDAY: (3, 3, 3, 2, 1, 0, 3),
    DayWord.SUNDAY: (3, 3, 3, 2, 3, 2, 1),
}


def at(day: date, hour: int, minute: int = 0) -> datetime:
    return datetime.combine(day, time(hour, minute), IST)


@pytest.mark.parametrize(("word", "day"), SPELLINGS)
def test_every_day_word_in_every_language(word: str, day: DayWord) -> None:
    assert find_day(word) is day


@pytest.mark.parametrize("weekday", range(7))
@pytest.mark.parametrize(("word", "day"), SPELLINGS)
def test_day_word_to_date_on_every_weekday(word: str, day: DayWord, weekday: int) -> None:
    said_on = MONDAY + timedelta(days=weekday)
    found = find_day(word)
    assert found is not None
    offer = resolve(found, Slot.EVENING, at(said_on, 8))
    assert offer.date == said_on + timedelta(days=OFFERED_DAYS_AHEAD[day][weekday])
    assert offer.slot is Slot.EVENING
    assert offer.date.weekday() != 6


@pytest.mark.parametrize(
    ("said", "word", "slot", "expected"),
    [
        (THURSDAY, DayWord.SUNDAY, Slot.MORNING, DateOffer(SATURDAY, Slot.MORNING, "sunday")),
        (FRIDAY, DayWord.DAY_AFTER, Slot.EVENING, DateOffer(NEXT_MONDAY, Slot.EVENING, "sunday")),
        (SATURDAY, DayWord.TOMORROW, None, DateOffer(NEXT_MONDAY, None, "sunday")),
        (SUNDAY, DayWord.TODAY, Slot.EVENING, DateOffer(NEXT_MONDAY, Slot.EVENING, "sunday")),
        (MONDAY, DayWord.SATURDAY, Slot.EVENING, DateOffer(THURSDAY, Slot.EVENING, "too_far")),
        (THURSDAY, DayWord.MONDAY, None, DateOffer(SATURDAY, None, "too_far")),
        (MONDAY, DayWord.TOMORROW, None, DateOffer(MONDAY + timedelta(days=1), None, None)),
    ],
)
def test_days_the_courier_does_not_work(
    said: date, word: DayWord, slot: Slot | None, expected: DateOffer
) -> None:
    assert resolve(word, slot, at(said, 8)) == expected


@pytest.mark.parametrize(
    ("hour", "minute", "slot", "expected"),
    [
        (8, 59, Slot.MORNING, DateOffer(MONDAY, Slot.MORNING)),
        (9, 0, Slot.MORNING, DateOffer(MONDAY, Slot.AFTERNOON, "past")),
        (12, 0, Slot.AFTERNOON, DateOffer(MONDAY, Slot.EVENING, "past")),
        (12, 0, Slot.MORNING, DateOffer(MONDAY, Slot.EVENING, "past")),
        (15, 59, Slot.EVENING, DateOffer(MONDAY, Slot.EVENING)),
        (15, 59, None, DateOffer(MONDAY, None)),
        (16, 0, Slot.EVENING, DateOffer(MONDAY + timedelta(days=1), Slot.MORNING, "past")),
        (16, 0, None, DateOffer(MONDAY + timedelta(days=1), None, "past")),
    ],
)
def test_today_offers_the_next_slot(
    hour: int, minute: int, slot: Slot | None, expected: DateOffer
) -> None:
    assert resolve(DayWord.TODAY, slot, at(MONDAY, hour, minute)) == expected


def test_saturday_evening_today_moves_past_sunday() -> None:
    offer = resolve(DayWord.TODAY, Slot.EVENING, at(SATURDAY, 17))
    assert offer == DateOffer(NEXT_MONDAY, Slot.MORNING, "past")


@pytest.mark.parametrize(
    ("now", "tomorrow"),
    [
        (at(MONDAY, 23, 59), date(2026, 12, 22)),
        (at(MONDAY, 0, 1), date(2026, 12, 22)),
        # 05:29 in India is still 23:59 of the day before in UTC.
        (at(MONDAY, 5, 29), date(2026, 12, 22)),
        (at(MONDAY, 5, 29).astimezone(UTC), date(2026, 12, 22)),
    ],
)
def test_tomorrow_around_midnight_uses_the_indian_date(now: datetime, tomorrow: date) -> None:
    assert resolve(DayWord.TOMORROW, Slot.MORNING, now) == DateOffer(tomorrow, Slot.MORNING)


def test_a_time_without_a_timezone_is_rejected() -> None:
    with pytest.raises(ValueError, match="timezone"):
        resolve(DayWord.TODAY, None, datetime(2026, 12, 21, 9))  # noqa: DTZ001


@pytest.mark.parametrize(
    "text",
    [
        "kal aaya tha koi nahi",
        "kal koi nahi aaya",
        "koi nahi aaya kal",
        "parso bhi koi nahi aaya tha",
        "main kal ghar pe nahi tha",
        "kal phone band tha",
        "aaj subah koi nahi aaya",
        "कल कोई नहीं आया",
        "कल कोई आया ही नहीं था",
        "Nobody came yesterday evening",
        "no one came today",
        "you said Monday",
        "you were supposed to come today",
        "நேற்று யாரும் வரவில்லை",
        "இன்று யாரும் வரவில்லை",
        "nethu yaarum varala",
    ],
)
def test_a_past_day_is_not_a_request(text: str) -> None:
    assert find_day(text) is None


@pytest.mark.parametrize(
    "text",
    [
        "not tomorrow",
        "tomorrow is not possible",
        "please don't come tomorrow",
        "I am out of town tomorrow",
        "I can't do Friday",
        "kal nahi",
        "kal mat aana",
        "kal main ghar pe nahi hoon",
        "kal parso mat aana",
        "कल मत आना",
        "कल नहीं",
        "நாளை வேண்டாம்",
        "naalai vara vendam",
        "நாளை வராதீர்கள்",
        "நாளை வீட்டில் இருக்க மாட்டேன்",
    ],
)
def test_a_refused_day_is_not_returned(text: str) -> None:
    assert find_day(text) is None


@pytest.mark.parametrize(
    ("text", "day"),
    [
        ("kal nahi parso", DayWord.DAY_AFTER),
        ("kal nahi, parso aana", DayWord.DAY_AFTER),
        ("aaj nahi to kal", DayWord.TOMORROW),
        ("कल नहीं परसों", DayWord.DAY_AFTER),
        ("not today, Friday please", DayWord.FRIDAY),
        ("not tomorrow but day after", DayWord.DAY_AFTER),
        ("I'm busy tomorrow so come on Friday", DayWord.FRIDAY),
        ("I'm not home today please come tomorrow", DayWord.TOMORROW),
        ("Friday instead of tomorrow", DayWord.FRIDAY),
        ("tomorrow, sorry, Friday", DayWord.FRIDAY),
        ("kal, nahi nahi parso", DayWord.DAY_AFTER),
        ("ghar pe nahi tha kal bhej do", DayWord.TOMORROW),
        ("kal koi nahi aaya tha aaj bhej do", DayWord.TODAY),
        ("koi baat nahi kal bhej dena", DayWord.TOMORROW),
        ("no problem, come tomorrow", DayWord.TOMORROW),
        ("don't forget to come tomorrow", DayWord.TOMORROW),
        ("naalai vendam naalannaikku vaanga", DayWord.DAY_AFTER),
        ("நாளை வேண்டாம், வெள்ளிக்கிழமை வாருங்கள்", DayWord.FRIDAY),
        ("tommorow is fine", DayWord.TOMORROW),
        ("come on wendesday", DayWord.WEDNESDAY),
        ("Can it be delivered tomorrow?", DayWord.TOMORROW),
        ("kal tak bhej do", DayWord.TOMORROW),
        ("I will be home on Saturday", DayWord.SATURDAY),
        ("kal office jaunga parso theek rahega", DayWord.DAY_AFTER),
        ("actually make it Friday", DayWord.FRIDAY),
        ("can we do Friday instead", DayWord.FRIDAY),
    ],
)
def test_the_day_that_is_really_meant(text: str, day: DayWord) -> None:
    assert find_day(text) is day


@pytest.mark.parametrize(
    "text",
    [
        "tomorrow or friday",
        "kal ya parso",
        "நாளை அல்லது வெள்ளி",
        "next week",
        "next Friday",
        "25 december ko",
        "after Friday",
        "friday ke baad",
        "maybe tomorrow",
        "kal meri behen ki shaadi hai",
        "why not tomorrow?",
        "aaj kal main bahar hoon",
        "I will be back on Friday, deliver after that",
        "",
        "Sundar",
        "Mondal",
    ],
)
def test_a_doubtful_day_is_not_guessed(text: str) -> None:
    assert find_day(text) is None


@pytest.mark.parametrize(
    ("text", "slot"),
    [
        ("shaam ko", Slot.EVENING),
        ("tomorrow morning", Slot.MORNING),
        ("कल दोपहर में", Slot.AFTERNOON),
        ("நாளை காலையில்", Slot.MORNING),
        ("naalaikku saayangalam", Slot.EVENING),
        ("tomorrow after 6 pm", Slot.EVENING),
        ("kal 11 baje", Slot.MORNING),
        ("kal subah 8 baje", Slot.MORNING),
        ("come before 12 pm tomorrow", Slot.MORNING),
        ("kal 5 baje ke baad", Slot.EVENING),
        ("between 1 and 3 pm tomorrow", Slot.AFTERNOON),
        ("not in the morning, evening please", Slot.EVENING),
        ("kal subah nahi, shaam ko", Slot.EVENING),
        ("morning or evening", None),
        ("not in the evening", None),
        ("good morning", None),
        ("tomorrow", None),
    ],
)
def test_slots(text: str, slot: Slot | None) -> None:
    assert find_when(sentences(text)).slot is slot


def test_refusing_a_slot_keeps_the_day() -> None:
    assert find_day("kal subah nahi, shaam ko") is DayWord.TOMORROW
    assert find_day("tomorrow but not in the morning") is DayWord.TOMORROW


@pytest.mark.parametrize(
    ("now", "slot", "expected"),
    [
        (at(MONDAY, 8), Slot.MORNING, DateOffer(MONDAY, Slot.MORNING)),
        (at(MONDAY, 10), Slot.MORNING, DateOffer(MONDAY, Slot.AFTERNOON, "past")),
        (at(MONDAY, 16), Slot.EVENING, DateOffer(MONDAY + timedelta(days=1), Slot.MORNING, "past")),
    ],
)
def test_a_weekday_that_is_today_means_today(
    now: datetime, slot: Slot, expected: DateOffer
) -> None:
    assert resolve(DayWord.MONDAY, slot, now) == expected


def test_saturday_said_on_saturday_evening_offers_monday_morning() -> None:
    offer = resolve(DayWord.SATURDAY, Slot.EVENING, at(SATURDAY, 16))
    assert offer == DateOffer(NEXT_MONDAY, Slot.MORNING, "past")
