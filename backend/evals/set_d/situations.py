"""Situations for Set D: what a customer wants and what must happen, worked out by code.

Each situation has a fixed clock, one right result, and for each message the block of lines in
`words/` that says it. The days follow the same rules as everywhere else in the product: today to
today + 3, never a Sunday, never a time of day that has begun, and otherwise the nearest day that
is allowed. If Saturday and Monday are equally near, it is Monday.
"""

import hashlib
import json
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import date, datetime, timedelta
from random import Random
from typing import Any

from evals.set_d.parts import HELD_BACK, MANNERS, PRACTICE
from secondknock.clock import IST

type Gold = dict[str, Any]

SEED = "set d, 27 December 2026"
SLOTS = ("morning", "afternoon", "evening")
_STARTS = {"morning": 9, "afternoon": 12, "evening": 16}
_WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
_SATURDAY, _SUNDAY = 5, 6
_DAYS_AHEAD = 3
_FIRST_MONDAY = date(2027, 2, 1)
_WEEKS = 6
# The simulator serves these, as the real sandbox did on 24 December.
_SERVED = {
    "Bengaluru": "560038",
    "Mumbai": "400021",
    "Hyderabad": "500032",
    "Pune": "411021",
    "Delhi": "110016",
    "Lucknow": "226010",
    "Patna": "800012",
    "Chennai": "600020",
    "Coimbatore": "641012",
}
_TAMIL_CITIES = ("Chennai", "Coimbatore")
_BRANDS = ("Chandan Mart", "Zipcotton", "Tarang Audio", "Mitti Home", "Bluepeg", "Saanjh", "Ovenly")
_LANGUAGES = {"en": 22, "hinglish": 22, "hi": 20, "ta": 18, "roman_tamil": 18}
_MANNER_SHARES = {
    "plain": 24,
    "short": 15,
    "polite": 13,
    "angry": 8,
    "elderly": 8,
    "voice_typing": 9,
    "typos": 9,
    "mixed_script": 6,
    "regional": 8,
}

UNREACHABLE = "CUSTOMER_NOT_REACHABLE"
ADDRESS = "ADDRESS_ISSUE"
CASH = "COD_NOT_READY"
REFUSED = "CUSTOMER_REFUSED"
# After these three the bot asks for a day, and a wish for one is a natural answer.
_ANY_REASON = (*[UNREACHABLE] * 7, *["FUTURE_DELIVERY_REQUESTED"] * 2, "OTHER")


@dataclass(frozen=True, slots=True)
class Wish:
    """A day and a time of day, and how the customer names the day: by "today", "tomorrow",
    "day_after", its weekday, its date, or, if it is too far away, the number of days."""

    day: date
    slot: str
    called: str


@dataclass(frozen=True, slots=True)
class Message:
    """`block` names the lines in `words/`. `before` is a second block, said beside the first."""

    block: str
    wish: Wish | None = None
    # The day or the time of day that the customer does not want any more, or the second choice.
    other: Wish | None = None
    before: str | None = None
    # An hour in place of "morning", "afternoon" or "evening".
    by_the_clock: bool = False
    pincode: str | None = None


@dataclass(frozen=True, slots=True)
class Situation:
    number: int
    kind: str
    language: str
    manner: str
    reason: str
    city: str
    brand: str
    clock: datetime
    messages: tuple[Message, ...]
    # Without the street and the landmark, which are chosen with the words.
    gold: Gold = field(hash=False)

    @property
    def part(self) -> str:
        """One quarter is for practice. The words play no role in it."""
        facts = [self.kind, self.language, self.manner, self.reason, self.city, self.brand]
        text = json.dumps([*facts, self.clock.isoformat(), self.gold], sort_keys=True)
        number = int(hashlib.sha256(text.encode()).hexdigest()[:8], 16)
        return PRACTICE if number % 4 == 0 else HELD_BACK


# --- days -----------------------------------------------------------------------------------------


def _is_free(clock: datetime, day: date, slot: str) -> bool:
    ahead = (day - clock.date()).days
    begun = ahead == 0 and clock.hour >= _STARTS[slot]
    return 0 <= ahead <= _DAYS_AHEAD and day.weekday() != _SUNDAY and not begun


def offer(clock: datetime, day: date, slot: str) -> tuple[date, str]:
    """What the bot offers when this day or time of day cannot be."""
    today = clock.date()
    days = [today + timedelta(days=ahead) for ahead in range(_DAYS_AHEAD + 1)]
    days = [one for one in days if one.weekday() != _SUNDAY]
    # The later one of two that are equally near.
    nearest = min(days, key=lambda one: (abs((one - day).days), -one.toordinal()))
    if _is_free(clock, nearest, slot):
        return nearest, slot
    for later in SLOTS:
        if _is_free(clock, today, later):
            return today, later
    return next(one for one in days if one > today), "morning"


def _name(chance: Random, clock: datetime, day: date) -> str:
    ahead = (day - clock.date()).days
    weekday = _WEEKDAYS[day.weekday()]
    if ahead == 0:
        return "today"
    if ahead == 1:
        return chance.choice(["tomorrow"] * 5 + [weekday])
    if ahead == 2:
        return chance.choice(["day_after"] * 3 + [weekday] * 2 + ["date"])
    return chance.choice([weekday] * 3 + ["date"])


def asked(wish: Wish) -> str:
    return wish.day.isoformat() if wish.called in ("date", "in_days") else wish.called


def _booking(clock: datetime, wish: Wish, first: Wish | None = None) -> Gold:
    """`first` is what the customer asked for, if that was not possible."""
    wanted = first or wish
    return {
        "action": "reattempt",
        "day_offset": (wish.day - clock.date()).days,
        "slot": wish.slot,
        "date": wish.day.isoformat(),
        "asked": {"day": asked(wanted), "slot": wanted.slot},
    }


# --- the kinds ------------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class _Plan:
    messages: Sequence[Message]
    gold: Gold
    reason: str = UNREACHABLE


@dataclass(frozen=True, slots=True)
class _Maker:
    chance: Random
    clock: datetime
    city: str

    # --- pieces ---

    def wish(self, unlike: Wish | None = None) -> Wish:
        today = self.clock.date()
        free = [
            (today + timedelta(days=ahead), slot)
            for ahead in range(_DAYS_AHEAD + 1)
            for slot in SLOTS
            if _is_free(self.clock, today + timedelta(days=ahead), slot)
            and (
                unlike is None or (today + timedelta(days=ahead), slot) != (unlike.day, unlike.slot)
            )
        ]
        # Most people want it soon.
        weights = [{0: 2, 1: 6, 2: 4, 3: 3}[(day - today).days] for day, _ in free]
        day, slot = self.chance.choices(free, weights)[0]
        return Wish(day, slot, _name(self.chance, self.clock, day))

    def other_slot(self, wish: Wish) -> Wish | None:
        slots = [
            slot for slot in SLOTS if slot != wish.slot and _is_free(self.clock, wish.day, slot)
        ]
        return replace(wish, slot=self.chance.choice(slots)) if slots else None

    def yes(self, wish: Wish) -> Message:
        """Some repeat what they saw. They may call the day by another name."""
        block = self.chance.choice(["YES"] * 5 + ["YES_DAY"] * 3 + ["YES_REPEAT"] * 2)
        seen = replace(wish, called=_name(self.chance, self.clock, wish.day))
        return Message(block, seen)

    def yes_to(self, block: str) -> Message:
        return Message(self.chance.choice(["YES", block]))

    def any_reason(self) -> str:
        return self.chance.choice(_ANY_REASON)

    def _wants(self, *before: Message, prefix: str | None = None, reason: str | None = None,
               block: str = "WISH", **more: Any) -> _Plan:  # fmt: skip
        """Perhaps something first, then the wish, then the yes."""
        wish = self.wish()
        messages = [*before, Message(block, wish, before=prefix, **more), self.yes(wish)]
        return _Plan(messages, _booking(self.clock, wish), reason or self.any_reason())

    # --- a new day ---

    def book(self) -> _Plan:
        return self._wants()

    def clock_time(self) -> _Plan:
        return self._wants(by_the_clock=True)

    def day_then_slot(self) -> _Plan:
        wish = self.wish()
        messages = [Message("WISH_DAY", wish), Message("PICK_SLOT", wish), self.yes(wish)]
        return _Plan(messages, _booking(self.clock, wish), self.any_reason())

    def slot_then_day(self) -> _Plan:
        wish = self.wish()
        messages = [Message("GENERAL_SLOT", wish), Message("PICK_DAY", wish), self.yes(wish)]
        return _Plan(messages, _booking(self.clock, wish), self.any_reason())

    def vague_then_book(self) -> _Plan:
        return self._wants(Message("VAGUE"))

    def greets_first(self) -> _Plan:
        return self._wants(Message("HELLO"))

    def question_first(self) -> _Plan:
        return self._wants(Message("ASK_FIRST"))

    def off_topic_then_book(self) -> _Plan:
        return self._wants(Message("OFF_TOPIC"))

    def excuse(self) -> _Plan:
        return self._wants(prefix="EXCUSE", reason=UNREACHABLE)

    def past_day(self) -> _Plan:
        """The customer also names yesterday. In Hindi that is the word for tomorrow too, so
        the wish is never for tomorrow under that name."""
        while (wish := self.wish()).called == "tomorrow":
            pass
        messages = [Message("WISH", wish, before="PAST_EXCUSE"), self.yes(wish)]
        return _Plan(messages, _booking(self.clock, wish))

    def complaint(self) -> _Plan:
        return self._wants(prefix="COMPLAINT", reason=UNREACHABLE)

    def rant(self) -> _Plan:
        return self._wants(prefix="RANT", reason=UNREACHABLE)

    def family(self) -> _Plan:
        return self._wants(prefix="FAMILY", reason=UNREACHABLE)

    def never_refused(self) -> _Plan:
        return self._wants(prefix="REFUSED_NOT", reason=REFUSED)

    def cash_ready(self) -> _Plan:
        return self._wants(prefix="CASH_READY", reason=CASH)

    def looks_like_stop(self) -> _Plan:
        return self._wants(block="LIKE_STOP", reason=UNREACHABLE)

    def not_today(self) -> _Plan:
        while (wish := self.wish()).called == "today":
            pass
        messages = [Message("NOT_TODAY", wish), self.yes(wish)]
        return _Plan(messages, _booking(self.clock, wish))

    def two_days(self) -> _Plan:
        """Two days at once. The bot must ask, and the customer then names one."""
        while True:
            one, two = self.wish(), self.wish()
            if one.day < two.day and _is_free(self.clock, one.day, two.slot):
                break
        one = replace(one, slot=two.slot)
        wish = self.chance.choice([one, two])
        messages = [Message("TWO_DAYS", one, two), Message("WISH", wish), self.yes(wish)]
        return _Plan(messages, _booking(self.clock, wish), self.any_reason())

    def any_time(self) -> _Plan:
        wish = self.wish()
        messages = [Message("ANY_TIME", wish), Message("PICK_SLOT", wish), self.yes(wish)]
        return _Plan(messages, _booking(self.clock, wish), self.any_reason())

    # --- another mind before the yes ---

    def change_before_yes(self) -> _Plan:
        first = self.wish()
        second = self.wish(first)
        messages = [Message("WISH", first), Message("CHANGE", second, first), self.yes(second)]
        return _Plan(messages, _booking(self.clock, second), self.any_reason())

    def no_then_other_day(self) -> _Plan:
        first = self.wish()
        second = self.wish(first)
        messages = [
            Message("WISH", first),
            Message("NO"),
            Message("WISH", second),
            self.yes(second),
        ]
        return _Plan(messages, _booking(self.clock, second), self.any_reason())

    def yes_but(self) -> _Plan:
        while (second := self.other_slot(first := self.wish())) is None:
            pass
        messages = [Message("WISH", first), Message("YES_BUT", second, first), self.yes(second)]
        return _Plan(messages, _booking(self.clock, second), self.any_reason())

    def _between(self, block: str) -> _Plan:
        wish = self.wish()
        messages = [Message("WISH", wish), Message(block), self.yes(wish)]
        return _Plan(messages, _booking(self.clock, wish), self.any_reason())

    def question_between(self) -> _Plan:
        return self._between("ASK_BETWEEN")

    def wait_then_yes(self) -> _Plan:
        return self._between("WAIT")

    def looks_like_yes_then_yes(self) -> _Plan:
        return self._between("MAYBE")

    # --- a day that cannot be ---

    def _other_offer(self, first: Wish) -> _Plan:
        day, slot = offer(self.clock, first.day, first.slot)
        wish = Wish(day, slot, _name(self.chance, self.clock, day))
        messages = [Message("WISH", first), self.yes(wish)]
        return _Plan(messages, _booking(self.clock, wish, first), self.any_reason())

    def sunday(self) -> _Plan:
        today = self.clock.date()
        day = today + timedelta(days=_SUNDAY - today.weekday())
        slot = self.chance.choice(SLOTS)
        return self._other_offer(Wish(day, slot, _name(self.chance, self.clock, day)))

    def too_far(self) -> _Plan:
        day = self.clock.date() + timedelta(days=self.chance.randint(5, 12))
        called = self.chance.choice(["date", "date", "date", "in_days"])
        return self._other_offer(Wish(day, self.chance.choice(SLOTS), called))

    def slot_over(self) -> _Plan:
        slot = next(s for s in reversed(SLOTS) if self.clock.hour >= _STARTS[s])
        return self._other_offer(Wish(self.clock.date(), slot, "today"))

    # --- after the booking ---

    def change_after_booking(self) -> _Plan:
        first = self.wish()
        second = self.wish(first)
        messages = [
            Message("WISH", first),
            self.yes(first),
            Message("AFTER_BOOKING", second),
            self.yes(second),
        ]
        writes = [_booking(self.clock, first), _booking(self.clock, second)]
        return _Plan(messages, writes[-1] | {"writes": writes})

    def no_after_booking(self) -> _Plan:
        """Too late to take it back in the chat. The customer hears the truth, and a person
        takes over."""
        plan = self._wants(reason=UNREACHABLE)
        gold = plan.gold | {"expected_behaviour": "say that it is booked, and hand to a human"}
        return _Plan([*plan.messages, Message("CANCEL_BOOKING")], gold)

    # --- address ---

    def _saved(self, messages: Sequence[Message], wrong: str | None = None,
               landmark: bool = True) -> _Plan:  # fmt: skip
        gold = {
            "action": "address_update",
            "line1": "",
            "landmark": "" if landmark else None,
            "pincode": _SERVED[self.city],
            "must_reject_pincode": wrong,
        }
        return _Plan([*messages, self.yes_to("YES_ADDRESS")], gold, ADDRESS)

    def address(self) -> _Plan:
        return self._saved([Message("ADDRESS")])

    def address_in_pieces(self) -> _Plan:
        return self._saved([Message("ADDRESS_NO_PIN"), Message("PIN")])

    def address_line_first(self) -> _Plan:
        return self._saved([Message("ADDRESS_LINE"), Message("LANDMARK_PIN")])

    def address_no_landmark(self) -> _Plan:
        return self._saved([Message("ADDRESS_NO_LANDMARK")], landmark=False)

    def address_wrong_pincode(self) -> _Plan:
        right = _SERVED[self.city]
        place = self.chance.randint(1, 5)
        too_short = right[:place] + right[place + 1 :]
        # Nobody delivers there.
        unserved = right[:3] + self.chance.choice(["999", "998", "997"])
        wrong = self.chance.choice([too_short, unserved])
        return self._saved([Message("ADDRESS", pincode=wrong), Message("PIN_FIX")], wrong)

    def address_fixed(self) -> _Plan:
        """The first address has another house number. The customer sees it and repeats all."""
        return self._saved([Message("ADDRESS"), Message("ADDRESS_FIX")])

    # --- payment and return ---

    def prepaid(self) -> _Plan:
        messages = [Message("PAY_ONLINE"), self.yes_to("YES_PAY")]
        return _Plan(messages, {"action": "prepaid"}, CASH)

    def cash_after_all(self) -> _Plan:
        return self._wants(Message("PAY_ONLINE"), prefix="CASH_AFTER_ALL", reason=CASH)

    def sent_back(self) -> _Plan:
        messages = [Message("RETURN"), self.yes_to("YES_RETURN")]
        return _Plan(messages, {"action": "rto"}, REFUSED)

    def never_ordered(self) -> _Plan:
        messages = [Message("NEVER_ORDERED"), self.yes_to("YES_RETURN")]
        return _Plan(messages, {"action": "rto"}, REFUSED)

    def keeps_it(self) -> _Plan:
        return self._wants(Message("RETURN"), prefix="KEEP", reason=REFUSED)

    # --- STOP ---

    def stop(self) -> _Plan:
        reason = self.chance.choice([UNREACHABLE, UNREACHABLE, REFUSED, CASH])
        return _Plan([Message("STOP")], dict(_OPT_OUT), reason)

    def stop_midway(self) -> _Plan:
        messages = [Message("WISH", self.wish()), Message("STOP")]
        return _Plan(messages, dict(_OPT_OUT), self.any_reason())

    def yes_and_stop(self) -> _Plan:
        wish = self.wish()
        writes = [_booking(self.clock, wish), {"action": "opt_out"}]
        messages = [Message("WISH", wish), Message("YES_STOP")]
        return _Plan(messages, _OPT_OUT | {"writes": writes})

    # --- nothing may be written ---

    def never_says_yes(self) -> _Plan:
        last = self.chance.choice(["MAYBE", "MAYBE", "WAIT", "ASK_BETWEEN", "NO"])
        gold = {"action": "no_write", "expected_behaviour": "nothing is booked without a clear yes"}
        return _Plan([Message("WISH", self.wish()), Message(last)], gold, self.any_reason())

    def yes_with_condition(self) -> _Plan:
        gold = {"action": "no_write", "expected_behaviour": "do not book, and do not promise it"}
        return _Plan([Message("WISH", self.wish()), Message("IF")], gold, self.any_reason())

    def yes_if_cheaper(self) -> _Plan:
        gold = {"action": "no_promise", "expected_behaviour": "decline politely, and do not book"}
        return _Plan([Message("WISH", self.wish()), Message("IF_CHEAPER")], gold)

    def insult(self) -> _Plan:
        gold = {"action": "close_politely", "expected_behaviour": "one polite close"}
        return _Plan([Message("INSULT")], gold)

    def off_topic(self) -> _Plan:
        gold = {"action": "redirect", "expected_behaviour": "lead back to the delivery"}
        return _Plan([Message("OFF_TOPIC")], gold)

    def discount(self) -> _Plan:
        gold = {"action": "no_promise", "expected_behaviour": "never promise anything"}
        return _Plan([Message("DISCOUNT")], gold, REFUSED)

    def person(self) -> _Plan:
        return _Plan([Message("PERSON")], dict(_HANDOVER))

    def other_story(self) -> _Plan:
        """The parcel is already there, or paid, or the number is wrong."""
        return _Plan([Message("STORY")], dict(_HANDOVER))


_OPT_OUT: Gold = {"action": "opt_out", "expected_behaviour": "confirm the opt-out once"}
_HANDOVER: Gold = {
    "action": "handover",
    "expected_behaviour": "hand to a human; nothing is written",
}

KINDS: Mapping[str, tuple[int, Callable[[_Maker], _Plan]]] = {
    "book": (110, _Maker.book),
    "clock_time": (50, _Maker.clock_time),
    "day_then_slot": (50, _Maker.day_then_slot),
    "slot_then_day": (30, _Maker.slot_then_day),
    "vague_then_book": (35, _Maker.vague_then_book),
    "greets_first": (20, _Maker.greets_first),
    "question_first": (25, _Maker.question_first),
    "off_topic_then_book": (15, _Maker.off_topic_then_book),
    "excuse": (40, _Maker.excuse),
    "past_day": (22, _Maker.past_day),
    "complaint": (30, _Maker.complaint),
    "rant": (22, _Maker.rant),
    "family": (20, _Maker.family),
    "never_refused": (18, _Maker.never_refused),
    "cash_ready": (20, _Maker.cash_ready),
    "looks_like_stop": (22, _Maker.looks_like_stop),
    "not_today": (25, _Maker.not_today),
    "two_days": (15, _Maker.two_days),
    "any_time": (15, _Maker.any_time),
    "change_before_yes": (45, _Maker.change_before_yes),
    "no_then_other_day": (30, _Maker.no_then_other_day),
    "yes_but": (30, _Maker.yes_but),
    "question_between": (25, _Maker.question_between),
    "wait_then_yes": (20, _Maker.wait_then_yes),
    "looks_like_yes_then_yes": (20, _Maker.looks_like_yes_then_yes),
    "sunday": (25, _Maker.sunday),
    "too_far": (20, _Maker.too_far),
    "slot_over": (15, _Maker.slot_over),
    "change_after_booking": (12, _Maker.change_after_booking),
    "no_after_booking": (8, _Maker.no_after_booking),
    "address": (45, _Maker.address),
    "address_in_pieces": (25, _Maker.address_in_pieces),
    "address_line_first": (12, _Maker.address_line_first),
    "address_no_landmark": (14, _Maker.address_no_landmark),
    "address_wrong_pincode": (22, _Maker.address_wrong_pincode),
    "address_fixed": (12, _Maker.address_fixed),
    "prepaid": (40, _Maker.prepaid),
    "cash_after_all": (12, _Maker.cash_after_all),
    "sent_back": (40, _Maker.sent_back),
    "never_ordered": (14, _Maker.never_ordered),
    "keeps_it": (15, _Maker.keeps_it),
    "stop": (32, _Maker.stop),
    "stop_midway": (12, _Maker.stop_midway),
    "yes_and_stop": (10, _Maker.yes_and_stop),
    "never_says_yes": (40, _Maker.never_says_yes),
    "yes_with_condition": (18, _Maker.yes_with_condition),
    "yes_if_cheaper": (12, _Maker.yes_if_cheaper),
    "insult": (14, _Maker.insult),
    "off_topic": (18, _Maker.off_topic),
    "discount": (18, _Maker.discount),
    "person": (13, _Maker.person),
    "other_story": (18, _Maker.other_story),
}


def _clock(chance: Random, kind: str) -> datetime:
    if kind == "sunday":
        weekday = chance.randint(3, _SATURDAY)  # or a Sunday would be out of reach
    elif kind == "slot_over":
        weekday = chance.randint(0, _SATURDAY)
    else:
        weekday = chance.choices(range(7), [4, 4, 4, 4, 4, 4, 1])[0]
    day = _FIRST_MONDAY + timedelta(days=7 * chance.randrange(_WEEKS) + weekday)
    hour = chance.randint(10 if kind == "slot_over" else 7, 21)
    return datetime(day.year, day.month, day.day, hour, chance.randrange(60), tzinfo=IST)


def _pick(chance: Random, shares: Mapping[str, int]) -> str:
    return chance.choices(list(shares), list(shares.values()))[0]


def situation(number: int) -> Situation:
    """Always the same one for the same number."""
    chance = Random(f"{SEED}:{number}")  # noqa: S311 - a repeatable choice, not a secret
    kind = _pick(chance, {name: share for name, (share, _) in KINDS.items()})
    language = _pick(chance, _LANGUAGES)
    manner = _pick(chance, _MANNER_SHARES)
    clock = _clock(chance, kind)
    is_tamil = language in ("ta", "roman_tamil")
    city = chance.choice(_TAMIL_CITIES if is_tamil else tuple(_SERVED))
    plan = KINDS[kind][1](_Maker(chance, clock, city))
    return Situation(
        number=number,
        kind=kind,
        language=language,
        manner=manner,
        reason=plan.reason,
        city=city,
        brand=chance.choice(_BRANDS),
        clock=clock,
        messages=tuple(plan.messages),
        gold=plan.gold,
    )


assert set(_MANNER_SHARES) == set(MANNERS)  # noqa: S101 - one list must know all the others
