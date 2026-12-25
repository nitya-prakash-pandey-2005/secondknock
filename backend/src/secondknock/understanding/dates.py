"""Which day and slot a message asks for, and which day the courier can really come."""

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from typing import Literal

from secondknock.clock import IST, SystemClock
from secondknock.contracts import DayWord, Slot
from secondknock.understanding.times import calendar_parts, is_calendar
from secondknock.understanding.words import (
    TIME_WORDS,
    Clause,
    Sentence,
    is_time_word,
    is_unknown,
    sentences,
    word_set,
)

# --- from a day word to a date --------------------------------------------------------

LAST_DAY_AHEAD = 3
SLOT_STARTS = {Slot.MORNING: time(9), Slot.AFTERNOON: time(12), Slot.EVENING: time(16)}
_SUNDAY = 6
_DAYS_AHEAD = {
    DayWord.TODAY: 0,
    DayWord.TOMORROW: 1,
    DayWord.DAY_AFTER: 2,
    DayWord.THREE_DAYS: 3,
}
_WEEKDAYS = (
    DayWord.MONDAY,
    DayWord.TUESDAY,
    DayWord.WEDNESDAY,
    DayWord.THURSDAY,
    DayWord.FRIDAY,
    DayWord.SATURDAY,
    DayWord.SUNDAY,
)

Change = Literal["sunday", "past", "too_far"]


@dataclass(frozen=True, slots=True)
class DateOffer:
    """The nearest allowed day. `changed_because` says why it is not what was asked."""

    date: date
    slot: Slot | None
    changed_because: Change | None = None


def resolve(day: DayWord, slot: Slot | None, now: datetime) -> DateOffer:
    """Turn a day word into a date the courier accepts: today to today+3, never Sunday."""
    if now.tzinfo is None:
        raise ValueError("resolve needs a timezone-aware datetime")
    local = now.astimezone(IST)
    today = local.date()
    weekday_ahead = 0 if day in _DAYS_AHEAD else (_WEEKDAYS.index(day) - today.weekday()) % 7
    ahead = _DAYS_AHEAD.get(day, weekday_ahead)

    wanted = today + timedelta(days=ahead)
    last = today + timedelta(days=LAST_DAY_AHEAD)
    if wanted.weekday() == _SUNDAY:
        return _instead_of_sunday(wanted, slot, today, last)
    if wanted > last:
        return DateOffer(_not_sunday_before(last), slot, "too_far")
    if wanted == today:
        return _today_or_next(today, slot, local.time())
    return DateOffer(wanted, slot)


def _not_sunday_before(day: date) -> date:
    return day - timedelta(days=1) if day.weekday() == _SUNDAY else day


def _instead_of_sunday(sunday: date, slot: Slot | None, today: date, last: date) -> DateOffer:
    monday, saturday = sunday + timedelta(days=1), sunday - timedelta(days=1)
    if monday <= last:
        return DateOffer(monday, slot, "sunday")
    if today <= saturday <= last:
        return DateOffer(saturday, slot, "sunday")
    # Early in the week the distance is the real problem, not the Sunday.
    return DateOffer(last, slot, "too_far")


def _today_or_next(today: date, slot: Slot | None, clock: time) -> DateOffer:
    still_open = [s for s, start in SLOT_STARTS.items() if clock < start]
    if slot in still_open or (slot is None and still_open):
        return DateOffer(today, slot)
    if still_open:
        # Slots are in day order, so a started slot can only be followed by later ones.
        return DateOffer(today, still_open[0], "past")
    tomorrow = today + timedelta(days=1)
    if tomorrow.weekday() == _SUNDAY:
        tomorrow += timedelta(days=1)
    return DateOffer(tomorrow, None if slot is None else Slot.MORNING, "past")


# --- from a day of the month to a date ------------------------------------------------


def nearest_date(day: int, month: int | None, year: int | None, today: date) -> date | None:
    """Fill in what the customer left out with the date nearest to today.

    In December "2 January" is next year, and a day that has just gone by is past, not
    eleven months ahead. None means that there is no such date.
    """
    years = [year] if year else [today.year - 1, today.year, today.year + 1]
    months = [month] if month else list(range(1, 13))
    dates = [found for y in years for m in months if (found := _real_date(y, m, day))]
    return min(dates, key=lambda found: abs(found - today), default=None)


def _real_date(year: int, month: int, day: int) -> date | None:
    try:
        return date(year, month, day)
    except ValueError:
        return None


# --- from words to a day --------------------------------------------------------------

_DAYS = {
    # "kal" and "parso" also mean yesterday and the day before. Past use is removed below.
    "kal": DayWord.TOMORROW,
    "parso": DayWord.DAY_AFTER,
    "tonight": DayWord.TODAY,
    **{day.value: day for day in DayWord},
}
_SLOTS = {
    "tonight": Slot.EVENING,
    # We do not come at night. The evening is the nearest that we can offer, and the customer
    # sees it before anything is booked.
    "night": Slot.EVENING,
    **{slot.value: slot for slot in Slot},
    **{f"hour_{slot.value}": slot for slot in Slot},
}
# English puts these before the thing they deny. Hindi and Tamil put theirs after it.
NEGATIVE_BEFORE = word_set("not dont didnt cant never insteadof")
NEGATIVE_AFTER = word_set(
    "nahi mat na illa venam maaten nosend notdo nocome nocomeplease bajay nodo"
)
PAST = word_set(
    "tha came did kiya was said yesterday nocome nocall refused paid nodo cancelled old"
)
_AWAY = word_set("unavailable nocash")
# "Kal shaam ko main ghar par tha" is about yesterday.
_WAS = word_set("tha was")
_LIMITS_BEFORE = word_set("after before until since")
_LATER = word_set("after baad later")
_LIMITS_AFTER = word_set("baad after pehle before")
_REQUEST = word_set("bring send come aana dena karo want fine good hoga take delivered")
_AGREES = word_set("fine good available home")
_CORRECTIONS = word_set("sorry nahi no illa instead")
_UNCLEAR = word_set("far maybe nowadays why")
# "Any time" is an answer only if nothing beside it can turn it around.
_ANY_TIME = word_set("anytime anyday")
_WITH_ANY_TIME = _REQUEST | _AGREES | TIME_WORDS | _ANY_TIME
_WITH_ANY_TIME |= word_set("yes correct sure parcel address instead sorry take")

Verdict = Literal["yes", "no", "past", "unclear"]


@dataclass(frozen=True, slots=True)
class When:
    """The day and slot of a message, after negations and past days are removed."""

    day: DayWord | None = None
    # A calendar date, such as "23 December". Then `day` is None.
    on_date: date | None = None
    slot: Slot | None = None
    # Something about time was said that these rules cannot settle.
    unclear: bool = False
    # A day or slot was turned down and nothing was offered in its place.
    declined: bool = False


@dataclass(slots=True)
class _Findings:
    today: date
    days: list[DayWord | date] = field(default_factory=list)
    slots: list[Slot] = field(default_factory=list)
    declined_days: list[DayWord | date] = field(default_factory=list)
    declined_slots: list[Slot] = field(default_factory=list)
    # "kal subah nahi, shaam ko" refuses the morning, not the day.
    days_with_declined_slot: list[DayWord | date] = field(default_factory=list)
    any_time: bool = False
    any_day: bool = False
    unclear: bool = False
    # After "sorry" or "no", the next day or slot replaces the earlier one.
    replace_days: bool = False
    replace_slots: bool = False
    after_that: bool = False


def find_day(text: str) -> DayWord | None:
    """Return the one day word the customer asks for, or None if there is none or a doubt."""
    return find_when(sentences(text)).day


def find_when(message: Sequence[Sentence], today: date | None = None) -> When:
    """`today` is only needed to complete a calendar date. Without it the real date counts."""
    today = today or SystemClock().now().date()
    if _is_only_yesterday(message):
        slot, two_slots = _one([_SLOTS[word] for word in message[0].words if word in _SLOTS])
        return When(on_date=today - timedelta(days=1), slot=slot, unclear=two_slots)
    found = _Findings(today)
    for sentence in message:
        before: Clause | None = None
        for clause in sentence.clauses:
            _read_clause(clause, before, found)
            before = clause
    return _settle(found)


def _is_only_yesterday(message: Sequence[Sentence]) -> bool:
    """True for "yesterday evening" as the whole message. It answers "Which day?" with a day
    that is over, and with any other word it is a story."""
    return (
        len(message) == 1
        and not message[0].question
        and "yesterday" in message[0].words
        and set(message[0].words) <= {"yesterday", *_SLOTS}
    )


def _groups(words: Sequence[str]) -> list[tuple[int, int]]:
    """Find runs such as ("kal", "evening") that name one moment."""
    groups: list[tuple[int, int]] = []
    for i, word in enumerate(words):
        if not is_time_word(word):
            continue
        if groups and groups[-1][1] == i:
            start = groups[-1][0]
            days = [w for w in words[start : i + 1] if _names_day(w)]
            # "kal parso" is two moments. "kal evening" and "friday 25 december" are one.
            pair = len(days) == 2 and sum(map(is_calendar, days)) == 1
            if not _names_day(word) or len(days) == 1 or pair:
                groups[-1] = (start, i + 1)
                continue
        groups.append((i, i + 1))
    return groups


def _names_day(word: str) -> bool:
    return word in _DAYS or is_calendar(word)


def _read_clause(clause: Clause, before: Clause | None, found: _Findings) -> None:
    words = clause.words
    if not _UNCLEAR.isdisjoint(words):
        found.unclear = True
    beside = {word for word in words if not is_calendar(word)}
    if beside & _ANY_TIME and beside <= _WITH_ANY_TIME and not clause.question:
        found.any_time = found.any_time or "anytime" in words
        found.any_day = found.any_day or "anyday" in words
    groups = _groups(words)
    if any(map(is_calendar, words)) and any(word[1:2].isdigit() for word in words):
        # In "23 or 24 december" the 23 has no month of its own, so two days are meant.
        found.unclear = True
        return
    if not groups and not _LATER.isdisjoint(words) and not _REQUEST.isdisjoint(words):
        # "Back on Friday, deliver after that": the day is a limit, not the answer.
        found.after_that = True
    opening = words[: groups[0][0]] if groups else words
    if not _CORRECTIONS.isdisjoint(opening):
        found.replace_days = found.replace_slots = True

    verdicts: list[Verdict] = []
    for n, (start, end) in enumerate(groups):
        followed = n + 1 < len(groups)
        left = words[groups[n - 1][1] if n else 0 : start]
        right = words[end : groups[n + 1][0] if followed else len(words)]
        if followed and right and right[-1] in NEGATIVE_BEFORE:
            # In "today not friday" the "not" belongs to friday.
            right = right[:-1]
        is_hour = any(word.startswith("hour_") for word in words[start:end])
        verdicts.append(_verdict(clause, before, left, right, is_hour))

    for n in range(len(groups) - 1, 0, -1):
        # "kal parso mat aana" and "not today or tomorrow" refuse both days.
        between = set(words[groups[n - 1][1] : groups[n][0]])
        if not between and (verdicts[n - 1], verdicts[n]) == ("yes", "no"):
            verdicts[n - 1] = "no"
        elif between == {"or"} and "no" in verdicts[n - 1 : n + 1]:
            verdicts[n - 1 : n + 1] = ["no", "no"]
    for (start, end), verdict in zip(groups, verdicts, strict=True):
        _record(words[start:end], verdict, found)


def _verdict(
    clause: Clause,
    before: Clause | None,
    left: Sequence[str],
    right: Sequence[str],
    is_hour: bool,
) -> Verdict:
    words = clause.words
    if "stop" in words:
        # "Stop the delivery today"
        return "unclear"
    if "yesterday" in words or "ordered" in (*left[-1:], *right[:1]):
        return "past"
    if right and right[0] in _AGREES and (NEGATIVE_AFTER | _AWAY | _WAS).isdisjoint(right):
        return "yes"
    if not _UNCLEAR.isdisjoint(words):
        return "unclear"
    if not is_hour and _has_limit(left, right):
        return "unclear"
    if not PAST.isdisjoint(words):
        return "past"
    if (
        not NEGATIVE_AFTER.isdisjoint(right)
        or not NEGATIVE_BEFORE.isdisjoint((*left, *right))
        or not _AWAY.isdisjoint((*left, *right))
    ):
        # "can't you come tomorrow?" asks for tomorrow, it does not refuse it.
        return "unclear" if clause.question else "no"
    if left and left[-1] == "no" and _REQUEST.isdisjoint(right):
        # "no tomorrow" is either "no, tomorrow" or "not tomorrow".
        return "unclear"
    if before is not None and clause.guessed:
        if "said" in before.words:
            return "unclear"
        told = (PAST | _AWAY | NEGATIVE_AFTER | NEGATIVE_BEFORE) & set(before.words)
        if told and not left and _REQUEST.isdisjoint(right):
            # "ghar pe nahi tha kal": the day may belong to the first half.
            return "past" if told & PAST else "unclear"
    supported = not (_REQUEST | _AGREES).isdisjoint(words)
    if not supported and any(map(is_unknown, words)):
        # "kal meri shaadi hai" names a day but asks for nothing we understand.
        return "unclear"
    return "yes"


def _has_limit(left: Sequence[str], right: Sequence[str]) -> bool:
    """True for "after friday" or "kal se pehle": near that day, but not that day."""
    if left and left[-1] in _LIMITS_BEFORE:
        return True
    after = [word for word in right if word != "se"][:1]
    if after and after[0] in _LIMITS_AFTER:
        return True
    # "kal tak bhej do" is a request for tomorrow. "kal tak bahar hoon" is not.
    return after == ["until"] and _REQUEST.isdisjoint(right)


def _record(group: Sequence[str], verdict: Verdict, found: _Findings) -> None:
    days = _days_named(group, found.today)
    if days is None:
        found.unclear = True
        return
    named = [_SLOTS[w] for w in group if w in _SLOTS and not w.startswith("hour_")]
    # In "subah 8 baje" the word is clearer than the number.
    slots = named or [_SLOTS[w] for w in group if w in _SLOTS]
    if verdict == "yes":
        if days:
            found.days = days if found.replace_days else found.days + days
            found.replace_days = False
        if slots:
            found.slots = slots if found.replace_slots else found.slots + slots
            found.replace_slots = False
    elif verdict == "unclear":
        found.unclear = True
    elif verdict == "no" and days and slots:
        found.days_with_declined_slot += days
    elif verdict == "no":
        found.declined_days += days
        found.declined_slots += slots


def _days_named(group: Sequence[str], today: date) -> list[DayWord | date] | None:
    """Return the day of one moment. None means no such date, or "friday" on a wrong date."""
    words = [_DAYS[word] for word in group if word in _DAYS]
    dates = [nearest_date(*calendar_parts(word), today) for word in group if is_calendar(word)]
    if not dates:
        return [*words]
    on_date = dates[0]
    if on_date is None or not all(_is_same_day(word, on_date, today) for word in words):
        return None
    return [on_date]


def _is_same_day(word: DayWord, on_date: date, today: date) -> bool:
    if word in _DAYS_AHEAD:
        return on_date == today + timedelta(days=_DAYS_AHEAD[word])
    return on_date.weekday() == _WEEKDAYS.index(word)


def _without_repeats(days: list[DayWord | date], today: date) -> list[DayWord | date]:
    """In "Wednesday, 23 December" both words name the same day. Keep the date."""
    dates = [day for day in days if isinstance(day, date)]
    return [
        day
        for day in days
        if not (isinstance(day, DayWord) and any(_is_same_day(day, d, today) for d in dates))
    ]


def _one[T](values: list[T]) -> tuple[T | None, bool]:
    """Return the only value, or report that there are several."""
    if len(set(values)) > 1:
        return None, True
    return (values[0] if values else None), False


def _settle(found: _Findings) -> When:
    days = found.days
    if not days and found.slots:
        days = found.days_with_declined_slot
    day, two_days = _one(_without_repeats(days, found.today))
    slot, two_slots = _one(found.slots)
    if two_days or found.after_that or day in found.declined_days or slot in found.declined_slots:
        return When(unclear=True)
    any_time = found.any_time and not (found.unclear or found.declined_slots or two_slots)
    if slot is None and any_time:
        # The last slot is the one that is still open whichever day they take.
        slot = max(SLOT_STARTS, key=lambda s: SLOT_STARTS[s])
    if day is None and found.any_day and not found.declined_days:
        day = DayWord.TOMORROW
    nothing = day is None and slot is None
    # "Tomorrow, but not in the morning": the slot from before no longer counts.
    lost_slot = slot is None and day is not None and bool(found.declined_slots)
    refused = found.declined_days or found.declined_slots or found.days_with_declined_slot
    return When(
        day=day if isinstance(day, DayWord) else None,
        on_date=None if isinstance(day, DayWord) else day,
        slot=slot,
        unclear=two_slots or lost_slot or (nothing and found.unclear),
        declined=nothing and bool(refused),
    )
