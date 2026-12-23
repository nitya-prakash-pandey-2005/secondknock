"""Which day and slot a message asks for, and which day the courier can really come."""

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from typing import Literal

from secondknock.clock import IST
from secondknock.contracts import DayWord, Slot
from secondknock.understanding.words import (
    TIME_WORDS,
    Clause,
    Sentence,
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


# --- from words to a day word ---------------------------------------------------------

_DAYS = {
    # "kal" and "parso" also mean yesterday and the day before. Past use is removed below.
    "kal": DayWord.TOMORROW,
    "parso": DayWord.DAY_AFTER,
    "tonight": DayWord.TODAY,
    **{day.value: day for day in DayWord},
}
_SLOTS = {
    "tonight": Slot.EVENING,
    **{slot.value: slot for slot in Slot},
    **{f"hour_{slot.value}": slot for slot in Slot},
}
# English puts these before the thing they deny. Hindi and Tamil put theirs after it.
NEGATIVE_BEFORE = word_set("not dont didnt cant insteadof")
NEGATIVE_AFTER = word_set(
    "nahi mat na illa venam maaten nosend notdo nocome nocomeplease bajay nodo"
)
PAST = word_set(
    "tha came did kiya was said yesterday nocome nocall refused paid nodo cancelled old"
)
_AWAY = word_set("unavailable nocash")
_LIMITS_BEFORE = word_set("after before until since")
_LATER = word_set("after baad later")
_LIMITS_AFTER = word_set("baad after pehle before")
_REQUEST = word_set("bring send come aana dena karo want fine good hoga take delivered")
_AGREES = word_set("fine good available home")
_CORRECTIONS = word_set("sorry nahi no illa instead")
_UNCLEAR = word_set("far maybe nowadays why")

Verdict = Literal["yes", "no", "past", "unclear"]


@dataclass(frozen=True, slots=True)
class When:
    """The day and slot of a message, after negations and past days are removed."""

    day: DayWord | None = None
    slot: Slot | None = None
    # Something about time was said that these rules cannot settle.
    unclear: bool = False
    # A day or slot was turned down and nothing was offered in its place.
    declined: bool = False


@dataclass(slots=True)
class _Findings:
    days: list[DayWord] = field(default_factory=list)
    slots: list[Slot] = field(default_factory=list)
    declined_days: list[DayWord] = field(default_factory=list)
    declined_slots: list[Slot] = field(default_factory=list)
    # "kal subah nahi, shaam ko" refuses the morning, not the day.
    days_with_declined_slot: list[DayWord] = field(default_factory=list)
    unclear: bool = False
    # After "sorry" or "no", the next day or slot replaces the earlier one.
    replace_days: bool = False
    replace_slots: bool = False
    after_that: bool = False


def find_day(text: str) -> DayWord | None:
    """Return the one day the customer asks for, or None if there is none or a doubt."""
    return find_when(sentences(text)).day


def find_when(message: Sequence[Sentence]) -> When:
    found = _Findings()
    for sentence in message:
        before: Clause | None = None
        for clause in sentence.clauses:
            _read_clause(clause, before, found)
            before = clause
    return _settle(found)


def _groups(words: Sequence[str]) -> list[tuple[int, int]]:
    """Find runs such as ("kal", "evening") that name one moment."""
    groups: list[tuple[int, int]] = []
    for i, word in enumerate(words):
        if word not in TIME_WORDS:
            continue
        if groups and groups[-1][1] == i:
            start = groups[-1][0]
            # "kal parso" is two moments, "kal evening" is one.
            if word not in _DAYS or not any(w in _DAYS for w in words[start:i]):
                groups[-1] = (start, i + 1)
                continue
        groups.append((i, i + 1))
    return groups


def _read_clause(clause: Clause, before: Clause | None, found: _Findings) -> None:
    words = clause.words
    if not _UNCLEAR.isdisjoint(words):
        found.unclear = True
    groups = _groups(words)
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
    if "yesterday" in words:
        return "past"
    if right and right[0] in _AGREES and (NEGATIVE_AFTER | _AWAY).isdisjoint(right):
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
    days = [_DAYS[word] for word in group if word in _DAYS]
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


def _one[T](values: list[T]) -> tuple[T | None, bool]:
    """Return the only value, or report that there are several."""
    if len(set(values)) > 1:
        return None, True
    return (values[0] if values else None), False


def _settle(found: _Findings) -> When:
    days = found.days
    if not days and found.slots:
        days = found.days_with_declined_slot
    day, two_days = _one(days)
    slot, two_slots = _one(found.slots)
    if two_days or found.after_that or day in found.declined_days or slot in found.declined_slots:
        return When(unclear=True)
    nothing = day is None and slot is None
    refused = found.declined_days or found.declined_slots or found.days_with_declined_slot
    return When(
        day=day,
        slot=slot,
        unclear=two_slots or (nothing and found.unclear),
        declined=nothing and bool(refused),
    )
