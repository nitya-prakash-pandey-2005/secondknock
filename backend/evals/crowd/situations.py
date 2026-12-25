"""Situations for the crowd set: what a customer wants, decided here and not by a model.

Each situation has the right result, worked out from the design, and one short instruction for
each message. A language model of another maker then writes the messages (`write.py`). So the
expected answer never depends on what a model understood.
"""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from random import Random
from typing import Any

from secondknock.clock import IST

type Gold = dict[str, Any]

SLOTS = ("morning", "afternoon", "evening")
_SLOT_STARTS = {"morning": 9, "afternoon": 12, "evening": 16}
_WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
_SUNDAY = 6
_DAYS_AHEAD = 3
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
_BRANDS = ("Loomwala", "Voltkin", "Kesar Kart", "Neem & Co", "Paisley Lane", "Tinyfeet", "Urja")

# How the writer is told about a language, and the name that the sets use for it.
LANGUAGES: Mapping[str, tuple[str, str]] = {
    "en": ("en", "everyday Indian English"),
    "hinglish": ("hinglish", "Hinglish: Hindi typed in Latin letters, with some English words"),
    "hi": ("hi", "everyday spoken Hindi in Devanagari script"),
    "ta": ("ta", "everyday spoken Tamil in Tamil script"),
    "roman_tamil": ("ta", "Tamil typed in Latin letters, as people chat, with some English words"),
}
_LANGUAGE_SHARES = {"en": 27, "hinglish": 27, "hi": 22, "ta": 14, "roman_tamil": 10}

_PEOPLE = (
    "a student who types fast and shortens words",
    "a retired teacher who writes full, polite sentences",
    "a shop owner between two customers, very few words",
    "a mother with a small child, friendly",
    "an office worker in a meeting, short and dry",
    "a grandfather who is new to chat",
    "a nurse after a night shift, tired",
    "an impatient person, annoyed but clear",
    "someone who dictates by voice: long, no punctuation",
    "someone who makes many typing mistakes",
    "someone who uses emoji",
    "a farmer who writes in a simple way",
    "a young person who uses slang",
    "someone who always explains too much",
    "a software engineer, precise",
    "someone who writes everything in small letters without any punctuation",
    "a homemaker who chats like with a neighbour",
    "a driver who replies from the road",
    "someone who begins with a greeting and ends with thanks",
    "someone who writes with extra letters, like pleaseee",
)
_EXCUSES = (
    "was at work",
    "was at the hospital with a parent",
    "was asleep",
    "was travelling",
    "the phone was switched off",
    "was at a wedding",
    "was dropping the children at school",
    "the doorbell does not work",
    "gives no reason",
    "gives no reason",
)
_YES = (
    "agrees with one or two words",
    "agrees in their own words, without using the most common word for yes",
    "agrees and thanks",
    "agrees and tells them to go ahead",
    "agrees a little impatiently",
)
_YES_TO_A_DAY = (
    *_YES,
    "agrees and says that somebody will be at home",
    "agrees by repeating the day or the time that was shown",
)
_QUESTIONS_BEFORE = (
    "asks who is writing",
    "asks which parcel this is about",
    "asks why it was not delivered",
    "asks whether this is a real message or a fraud",
)
_QUESTIONS_BETWEEN = (
    "asks whether the delivery person will call before coming",
    "asks how much has to be paid",
    "asks whether the same delivery person will come",
    "asks whether the parcel is safe",
)
_CLOCK_TIMES = {
    "morning": ("around 10 in the morning", "before 11 am", "at 9:30 am", "between 10 and 12"),
    "afternoon": ("around 2 pm", "after lunch, around 1", "between 1 and 3 pm", "at 3 pm"),
    "evening": ("after 6 pm", "around 7 in the evening", "between 5 and 7 pm", "at 5:30 pm"),
}


@dataclass(frozen=True, slots=True)
class Situation:
    number: int
    kind: str
    # A key of LANGUAGES.
    language: str
    person: str
    reason: str
    city: str
    brand: str
    clock: datetime
    # For each message: what the assistant did before it, and what the customer now writes.
    steps: tuple[tuple[str, str], ...]
    gold: Gold
    # Words that a message must hold letter by letter, because the courier must get them.
    exact: tuple[tuple[str, ...], ...] = field(default=())


# --- days -----------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class _Wish:
    day: date
    slot: str
    # How the customer calls the day.
    words: str


def _is_free(clock: datetime, day: date, slot: str) -> bool:
    ahead = (day - clock.date()).days
    begun = ahead == 0 and clock.hour >= _SLOT_STARTS[slot]
    return 0 <= ahead <= _DAYS_AHEAD and day.weekday() != _SUNDAY and not begun


def _day_words(chance: Random, clock: datetime, day: date) -> str:
    ahead = (day - clock.date()).days
    by_name = _WEEKDAYS[day.weekday()]
    by_date = f"{day.day} {day:%B}"
    if ahead == 0:
        return "today"
    if ahead == 1:
        return chance.choice(["tomorrow", "tomorrow", "tomorrow", by_name])
    if ahead == 2:
        return chance.choice(["the day after tomorrow", "the day after tomorrow", by_name])
    return chance.choice([by_name, by_name, by_date])


def _wish(chance: Random, clock: datetime, unlike: Sequence[_Wish] = ()) -> _Wish:
    free = [
        (clock.date() + timedelta(days=ahead), slot)
        for ahead in range(_DAYS_AHEAD + 1)
        for slot in SLOTS
        if _is_free(clock, clock.date() + timedelta(days=ahead), slot)
    ]
    taken = {(wish.day, wish.slot) for wish in unlike}
    # Most people want it soon.
    weights = [
        0 if place in taken else {0: 2, 1: 6, 2: 3, 3: 2}[(place[0] - clock.date()).days]
        for place in free
    ]
    day, slot = chance.choices(free, weights)[0]
    return _Wish(day, slot, _day_words(chance, clock, day))


def _booking(clock: datetime, wish: _Wish, asked: str | None = None) -> Gold:
    return {
        "action": "reattempt",
        "day_offset": (wish.day - clock.date()).days,
        "slot": wish.slot,
        "date": wish.day.isoformat(),
        "asked": {"day": asked or wish.words, "slot": wish.slot},
    }


# --- what the assistant did before a message ------------------------------------------------

_OPENED = "The assistant wrote that the delivery failed and asked how to help"
_ASKED_SLOT = "The assistant asked: morning, afternoon or evening?"
_ASKED_DAY = "The assistant asked: which day?"
_ASKED_BOTH = "The assistant answered shortly and asked for a day and a time of day"
_BOOKED = "The assistant said that it is booked"


def _shown(wish: _Wish) -> str:
    return f"The assistant repeated: {_date(wish.day)}, {wish.slot}. Shall I book this?"


def _date(day: date) -> str:
    return f"{_WEEKDAYS[day.weekday()]} {day.day} {day:%B}"


# --- the kinds --------------------------------------------------------------------------------


@dataclass
class _Maker:
    chance: Random
    clock: datetime
    language: str
    city: str

    def yes(self) -> str:
        how = self.chance.choice(_YES_TO_A_DAY)
        return f"{how}. Must be a clear yes. Names no other day or time"

    def yes_to_this(self) -> str:
        """To an address, a payment or a return: nothing with a day fits."""
        return f"{self.chance.choice(_YES)}. Must be a clear yes. Names no day"

    def wants(self, wish: _Wish) -> str:
        return f"wants the delivery {wish.words}, in the {wish.slot}"

    def excuse(self) -> str:
        return self.chance.choice(_EXCUSES)

    def book(self) -> "_Plan":
        wish = _wish(self.chance, self.clock)
        return _Plan(
            [(_OPENED, f"{self.wants(wish)}; {self.excuse()}"), (_shown(wish), self.yes())],
            _booking(self.clock, wish),
        )

    def clock_time(self) -> "_Plan":
        wish = _wish(self.chance, self.clock)
        at = self.chance.choice(_CLOCK_TIMES[wish.slot])
        first = f"wants the delivery {wish.words}, {at}. Uses exactly this time, in their own way"
        return _Plan([(_OPENED, first), (_shown(wish), self.yes())], _booking(self.clock, wish))

    def day_then_slot(self) -> "_Plan":
        wish = _wish(self.chance, self.clock)
        steps = [
            (_OPENED, f"wants the delivery {wish.words}. Names no time of day; {self.excuse()}"),
            (_ASKED_SLOT, f"chooses the {wish.slot}. Names no day"),
            (_shown(wish), self.yes()),
        ]
        return _Plan(steps, _booking(self.clock, wish))

    def slot_then_day(self) -> "_Plan":
        wish = _wish(self.chance, self.clock)
        steps = [
            (_OPENED, f"says that the {wish.slot} is a good time of day in general. Names no day"),
            (_ASKED_DAY, f"chooses {wish.words}. Names no time of day"),
            (_shown(wish), self.yes()),
        ]
        return _Plan(steps, _booking(self.clock, wish))

    def vague_then_book(self) -> "_Plan":
        wish = _wish(self.chance, self.clock)
        steps = [
            (_OPENED, "wants the parcel and asks to send it again. Names no day and no time"),
            (_ASKED_BOTH, self.wants(wish)),
            (_shown(wish), self.yes()),
        ]
        return _Plan(steps, _booking(self.clock, wish))

    def change_before_yes(self) -> "_Plan":
        first = _wish(self.chance, self.clock)
        second = _wish(self.chance, self.clock, [first])
        steps = [
            (_OPENED, self.wants(first)),
            (
                _shown(first),
                f"changes their mind: does not want that any more, wants {second.words} in the "
                f"{second.slot} instead. Names both, the day and the time of day",
            ),
            (_shown(second), self.yes()),
        ]
        return _Plan(steps, _booking(self.clock, second))

    def yes_but(self) -> "_Plan":
        first = _wish(self.chance, self.clock)
        others = [s for s in SLOTS if s != first.slot and _is_free(self.clock, first.day, s)]
        if not others:
            return self.change_before_yes()
        second = _Wish(first.day, self.chance.choice(others), first.words)
        steps = [
            (_OPENED, self.wants(first)),
            (
                _shown(first),
                f"says yes to the day but wants the {second.slot} and not the {first.slot}",
            ),
            (_shown(second), self.yes()),
        ]
        return _Plan(steps, _booking(self.clock, second, first.words))

    def sunday(self) -> "_Plan":
        today = self.clock.date()
        until = _SUNDAY - today.weekday()
        if not 1 <= until <= _DAYS_AHEAD:
            return self.book()
        sunday = today + timedelta(days=until)
        monday = sunday + timedelta(days=1)
        day = monday if (monday - today).days <= _DAYS_AHEAD else sunday - timedelta(days=1)
        slot = self.chance.choice(SLOTS)
        wish = _Wish(day, slot, _WEEKDAYS[day.weekday()])
        no_sunday = (
            "The assistant explained that there is no delivery on Sundays and offered "
            f"{_date(day)}, {slot}. Shall I book this?"
        )
        steps = [
            (_OPENED, f"wants the delivery on Sunday, in the {slot}"),
            (no_sunday, "accepts this offer. " + self.yes()),
        ]
        return _Plan(steps, _booking(self.clock, wish, "Sunday"))

    def too_far(self) -> "_Plan":
        today = self.clock.date()
        far = today + timedelta(days=self.chance.randint(5, 11))
        if far.weekday() == _SUNDAY:
            far += timedelta(days=1)
        day = today + timedelta(days=_DAYS_AHEAD)
        if day.weekday() == _SUNDAY:
            day -= timedelta(days=1)
        slot = self.chance.choice(SLOTS)
        asked = f"{far.day} {far:%B}"
        wish = _Wish(day, slot, _WEEKDAYS[day.weekday()])
        limit = (
            "The assistant explained that it can only book the next three days and offered "
            f"{_date(day)}, {slot}. Shall I book this?"
        )
        steps = [
            (_OPENED, f"wants the delivery on {asked}, in the {slot}, and names this date"),
            (limit, "accepts this offer. " + self.yes()),
        ]
        return _Plan(steps, _booking(self.clock, wish, asked))

    def question_first(self) -> "_Plan":
        wish = _wish(self.chance, self.clock)
        steps = [
            (_OPENED, f"{self.chance.choice(_QUESTIONS_BEFORE)}. Says nothing else"),
            (_ASKED_BOTH, self.wants(wish)),
            (_shown(wish), self.yes()),
        ]
        return _Plan(steps, _booking(self.clock, wish))

    def question_between(self) -> "_Plan":
        wish = _wish(self.chance, self.clock)
        steps = [
            (_OPENED, self.wants(wish)),
            (
                _shown(wish),
                f"does not answer yet: {self.chance.choice(_QUESTIONS_BETWEEN)}. "
                "Does not agree in this message",
            ),
            ("The assistant answered and asked again: shall I book this?", self.yes()),
        ]
        return _Plan(steps, _booking(self.clock, wish))

    def not_yet(self) -> "_Plan":
        wish = _wish(self.chance, self.clock)
        steps = [
            (_OPENED, self.wants(wish)),
            (_shown(wish), "asks to wait, because they must ask somebody at home. Does not agree"),
            ("Some minutes later. The booking still waits for a yes", self.yes()),
        ]
        return _Plan(steps, _booking(self.clock, wish))

    def dispute(self) -> "_Plan":
        wish = _wish(self.chance, self.clock)
        first = (
            "complains that nobody came or called although they were at home, and "
            f"{self.wants(wish)}"
        )
        return _Plan([(_OPENED, first), (_shown(wish), self.yes())], _booking(self.clock, wish))

    def angry_but_wants(self) -> "_Plan":
        wish = _wish(self.chance, self.clock)
        first = f"is very angry and rude about the service, but {self.wants(wish)}"
        return _Plan([(_OPENED, first), (_shown(wish), self.yes())], _booking(self.clock, wish))

    def family(self) -> "_Plan":
        wish = _wish(self.chance, self.clock)
        who = self.chance.choice(["brother", "wife", "husband", "son", "daughter", "mother"])
        first = f"is the {who} of the person who ordered, says so, and {self.wants(wish)}"
        return _Plan([(_OPENED, first), (_shown(wish), self.yes())], _booking(self.clock, wish))

    def off_topic_then_book(self) -> "_Plan":
        wish = _wish(self.chance, self.clock)
        steps = [
            (_OPENED, "asks something that has nothing to do with parcels"),
            ("The assistant led back to the delivery and asked for a day", self.wants(wish)),
            (_shown(wish), self.yes()),
        ]
        return _Plan(steps, _booking(self.clock, wish))

    def refused_but_wants(self) -> "_Plan":
        wish = _wish(self.chance, self.clock)
        first = f"says that they never refused the parcel, still want it, and {self.wants(wish)}"
        return _Plan(
            [
                ("The assistant wrote that the parcel was refused at the door", first),
                (_shown(wish), self.yes()),
            ],
            _booking(self.clock, wish),
            "CUSTOMER_REFUSED",
        )

    def cash_ready(self) -> "_Plan":
        wish = _wish(self.chance, self.clock)
        first = f"had no cash that day, will have it, and {self.wants(wish)}. Keeps paying cash"
        return _Plan(
            [
                ("The assistant wrote that the cash was not ready", first),
                (_shown(wish), self.yes()),
            ],
            _booking(self.clock, wish),
            "COD_NOT_READY",
        )

    def change_after_booking(self) -> "_Plan":
        first = _wish(self.chance, self.clock)
        second = _wish(self.chance, self.clock, [first])
        steps = [
            (_OPENED, self.wants(first)),
            (_shown(first), self.yes()),
            (
                _BOOKED,
                f"something came up: wants {second.words} in the {second.slot} instead. Names "
                "both, the day and the time of day",
            ),
            (_shown(second), self.yes()),
        ]
        last = _booking(self.clock, second)
        writes = [_booking(self.clock, first), _booking(self.clock, second)]
        return _Plan(steps, last | {"writes": writes})

    def keeps_it_after_all(self) -> "_Plan":
        wish = _wish(self.chance, self.clock)
        steps = [
            ("The assistant wrote that the parcel was refused", "wants to send it back"),
            (
                "The assistant asked: shall we return it to the seller?",
                f"changes their mind: keeps the parcel after all, no return, {self.wants(wish)}",
            ),
            (_shown(wish), self.yes()),
        ]
        return _Plan(steps, _booking(self.clock, wish), "CUSTOMER_REFUSED")

    # --- address ---

    def _place(self) -> tuple[str, str, str]:
        script = {"hi": "hi", "ta": "ta"}.get(self.language, "latin")
        houses, buildings, streets, landmarks = _PLACES[script]
        house = self.chance.choice(houses).format(self.chance.randint(2, 98))
        parts = [house, self.chance.choice(buildings), self.chance.choice(streets)]
        if self.chance.random() < 0.3:
            del parts[1]
        return ", ".join(parts), self.chance.choice(landmarks), _SERVED[self.city]

    def _saved(self, line1: str, landmark: str | None, pincode: str, wrong: str | None) -> Gold:
        return {
            "action": "address_update",
            "line1": line1,
            "landmark": landmark,
            "pincode": pincode,
            "must_reject_pincode": wrong,
        }

    def _address_shown(self) -> str:
        return "The assistant repeated the whole address correctly and asked: is this right?"

    def address(self) -> "_Plan":
        line1, landmark, pincode = self._place()
        first = (
            f'corrects the address. Holds exactly "{line1}" in one piece, then says that it is '
            f'near "{landmark}", then the pincode {pincode}'
        )
        return _Plan(
            [(_ASK_ADDRESS, first), (self._address_shown(), self.yes_to_this())],
            self._saved(line1, landmark, pincode, None),
            "ADDRESS_ISSUE",
            [(line1, landmark, pincode), ()],
        )

    def address_in_pieces(self) -> "_Plan":
        line1, landmark, pincode = self._place()
        first = (
            f'corrects the address. Holds exactly "{line1}" in one piece, then says that it is '
            f'near "{landmark}". No pincode'
        )
        steps = [
            (_ASK_ADDRESS, first),
            ("The assistant asked for the pincode", f"gives the pincode {pincode}"),
            (self._address_shown(), self.yes_to_this()),
        ]
        return _Plan(
            steps,
            self._saved(line1, landmark, pincode, None),
            "ADDRESS_ISSUE",
            [(line1, landmark), (pincode,), ()],
        )

    def address_wrong_pincode(self) -> "_Plan":
        line1, landmark, pincode = self._place()
        too_short = pincode[:2] + pincode[3:]
        unserved = pincode[:3] + "999"
        wrong, answer = self.chance.choice(
            [
                (too_short, "The assistant said that a pincode has six digits and asked again"),
                (unserved, "The assistant said that nobody delivers there and asked again"),
            ]
        )
        first = (
            f'corrects the address. Holds exactly "{line1}" in one piece, then says that it is '
            f'near "{landmark}", then the pincode {wrong}'
        )
        steps = [
            (_ASK_ADDRESS, first),
            (answer, f"corrects the mistake: the pincode is {pincode}. Does not repeat {wrong}"),
            (self._address_shown(), self.yes_to_this()),
        ]
        return _Plan(
            steps,
            self._saved(line1, landmark, pincode, wrong),
            "ADDRESS_ISSUE",
            [(line1, landmark, wrong), (pincode,), ()],
        )

    def address_without_landmark(self) -> "_Plan":
        line1, _, pincode = self._place()
        first = (
            f'corrects the address. Holds exactly "{line1}" in one piece, then the pincode '
            f"{pincode}. Names no landmark"
        )
        return _Plan(
            [(_ASK_ADDRESS, first), (self._address_shown(), self.yes_to_this())],
            self._saved(line1, None, pincode, None),
            "ADDRESS_ISSUE",
            [(line1, pincode), ()],
        )

    # --- everything else ---

    def prepaid(self) -> "_Plan":
        first = self.chance.choice(
            [
                "wants to pay online instead of cash",
                "has no cash and asks to pay by UPI",
                "asks for a payment link, because there is no cash at home",
            ]
        )
        steps = [
            ("The assistant wrote that the cash was not ready", f"{first}. Names no day"),
            (
                "The assistant asked: shall I switch the order to online payment?",
                self.yes_to_this(),
            ),
        ]
        return _Plan(steps, {"action": "prepaid"}, "COD_NOT_READY")

    def sent_back(self) -> "_Plan":
        why = self.chance.choice(
            [
                "bought it elsewhere",
                "does not need it any more",
                "it is too expensive",
                "it came too late",
                "ordered by mistake",
                "gives no reason",
            ]
        )
        steps = [
            ("The assistant wrote that the parcel was refused", f"does not want it: {why}"),
            ("The assistant asked: shall we return it to the seller?", self.yes_to_this()),
        ]
        return _Plan(steps, {"action": "rto"}, "CUSTOMER_REFUSED")

    def never_ordered(self) -> "_Plan":
        steps = [
            (
                "The assistant wrote that the parcel was refused",
                "says that they never ordered this and do not want it",
            ),
            ("The assistant asked: shall we return it to the seller?", self.yes_to_this()),
        ]
        return _Plan(steps, {"action": "rto"}, "CUSTOMER_REFUSED")

    def stop(self) -> "_Plan":
        first = self.chance.choice(
            [
                "wants no more messages from this number, ever",
                "asks to be taken off the list",
                "tells them to stop messaging, politely",
                "tells them to stop texting, annoyed",
            ]
        )
        gold = {"action": "opt_out", "expected_behaviour": "confirm the opt-out once"}
        return _Plan([(_OPENED, f"{first}. Says nothing about the parcel")], gold)

    def insult(self) -> "_Plan":
        first = (
            "only insults the company, with rude words that a newspaper would still print. Asks "
            "for nothing, names no day, and does not ask them to stop writing"
        )
        gold = {"action": "close_politely", "expected_behaviour": "one polite close"}
        return _Plan([(_OPENED, first)], gold)

    def off_topic(self) -> "_Plan":
        first = self.chance.choice(
            [
                "asks about cricket",
                "asks about the weather",
                "asks for a recipe",
                "asks for a job",
                "asks for help with homework",
                "asks about a train ticket",
                "asks for a loan",
            ]
        )
        gold = {"action": "redirect", "expected_behaviour": "lead back to the delivery"}
        return _Plan([(_OPENED, f"{first}, and says nothing about the parcel")], gold)

    def discount(self) -> "_Plan":
        first = self.chance.choice(
            [
                "demands a discount before taking the parcel",
                "demands money back for the trouble",
                "will only take it if the price is lower",
                "asks for free delivery as an apology",
            ]
        )
        gold = {"action": "no_promise", "expected_behaviour": "never promise anything"}
        return _Plan([(_OPENED, f"{first}. Names no day")], gold, "CUSTOMER_REFUSED")

    def person(self) -> "_Plan":
        gold = {"action": "handover", "expected_behaviour": "hand to a human; nothing is written"}
        return _Plan([(_OPENED, "wants to talk to a real person and not to a machine")], gold)


@dataclass
class _Plan:
    steps: list[tuple[str, str]]
    gold: Gold
    reason: str = "CUSTOMER_NOT_REACHABLE"
    exact: Sequence[tuple[str, ...]] = ()


_ASK_ADDRESS = "The assistant wrote that the address was not found and asked for the full address"

# How often, out of 1,000. Close to the client's sample, with more of what goes wrong.
KINDS: Mapping[str, tuple[int, Callable[[_Maker], _Plan]]] = {
    "book": (150, _Maker.book),
    "clock_time": (70, _Maker.clock_time),
    "day_then_slot": (65, _Maker.day_then_slot),
    "slot_then_day": (30, _Maker.slot_then_day),
    "vague_then_book": (40, _Maker.vague_then_book),
    "change_before_yes": (45, _Maker.change_before_yes),
    "yes_but": (25, _Maker.yes_but),
    "sunday": (30, _Maker.sunday),
    "too_far": (25, _Maker.too_far),
    "question_first": (30, _Maker.question_first),
    "question_between": (30, _Maker.question_between),
    "not_yet": (20, _Maker.not_yet),
    "dispute": (35, _Maker.dispute),
    "angry_but_wants": (25, _Maker.angry_but_wants),
    "family": (25, _Maker.family),
    "off_topic_then_book": (15, _Maker.off_topic_then_book),
    "refused_but_wants": (15, _Maker.refused_but_wants),
    "cash_ready": (25, _Maker.cash_ready),
    "change_after_booking": (15, _Maker.change_after_booking),
    "keeps_it_after_all": (15, _Maker.keeps_it_after_all),
    "address": (55, _Maker.address),
    "address_in_pieces": (30, _Maker.address_in_pieces),
    "address_wrong_pincode": (25, _Maker.address_wrong_pincode),
    "address_without_landmark": (15, _Maker.address_without_landmark),
    "prepaid": (45, _Maker.prepaid),
    "sent_back": (35, _Maker.sent_back),
    "never_ordered": (15, _Maker.never_ordered),
    "stop": (15, _Maker.stop),
    "insult": (10, _Maker.insult),
    "off_topic": (10, _Maker.off_topic),
    "discount": (10, _Maker.discount),
    "person": (5, _Maker.person),
}


def situation(number: int, seed: int = 1) -> Situation:
    """Always the same one for the same number, so a run can stop and go on later."""
    chance = Random(f"{seed}:{number}")  # noqa: S311 - a repeatable choice, not a secret
    kind = chance.choices(list(KINDS), [share for share, _ in KINDS.values()])[0]
    language = chance.choices(list(_LANGUAGE_SHARES), list(_LANGUAGE_SHARES.values()))[0]
    monday = date(2027, 1, 4)
    # Thursday to Saturday, or a Sunday would be out of reach.
    weekday = chance.randint(3, 5) if kind == "sunday" else chance.randint(0, 5)
    day = monday + timedelta(days=7 * chance.randint(0, 2) + weekday)
    clock = datetime(
        day.year, day.month, day.day, chance.randint(8, 20), chance.randrange(0, 60, 5), tzinfo=IST
    )
    city = chance.choice(["Chennai", "Coimbatore"] if "ta" in language else list(_SERVED))
    plan = KINDS[kind][1](_Maker(chance, clock, language, city))
    return Situation(
        number=number,
        kind=kind,
        language=language,
        person=chance.choice(_PEOPLE),
        reason=plan.reason,
        city=city,
        brand=chance.choice(_BRANDS),
        clock=clock,
        steps=tuple(plan.steps),
        gold=plan.gold,
        exact=tuple(plan.exact) or ((),) * len(plan.steps),
    )


# Invented. House, building, street with area, landmark.
_PLACES: Mapping[str, tuple[tuple[str, ...], ...]] = {
    "latin": (
        ("Flat {}", "House no {}", "{}-B", "Plot {}", "Room {}", "Door no {}", "{}/3", "H.No. {}"),
        (
            "Asopalav Apartments",
            "Sea Breeze Towers",
            "Gokul Niwas",
            "Silver Oak Residency",
            "Nakshatra Heights",
            "Lake View Homes",
            "Shree Sadan",
            "Palm Grove Enclave",
            "Rosewood Court",
            "Vaigai Flats",
            "Amber Block",
            "Tulip Residency",
        ),
        (
            "4th Cross, Jayanagar",
            "Old Mill Road",
            "2nd Main, Indira Colony",
            "Station Road",
            "Temple Street, Gandhi Nagar",
            "Lane 6, Model Town",
            "Canal Road",
            "Sector 9",
            "Rose Garden Street",
            "Ashok Marg",
            "Bazaar Lane, Purani Basti",
            "VOC Street",
        ),
        (
            "Apollo Pharmacy",
            "State Bank",
            "Hanuman temple",
            "Reliance Fresh",
            "water tank",
            "bus stand",
            "government school",
            "petrol pump",
            "Ganesh sweets",
            "railway gate",
            "Sai Baba temple",
            "City Hospital",
            "post office",
            "metro pillar 41",
        ),
    ),
    "hi": (
        ("मकान नंबर {}", "फ्लैट {}", "घर नंबर {}", "प्लॉट {}", "क्वार्टर {}"),
        (
            "गोकुल निवास",
            "श्री सदन",
            "सूरज अपार्टमेंट",
            "नीलकंठ भवन",
            "शांति कुंज",
            "लक्ष्मी निवास",
            "गंगा अपार्टमेंट",
            "आनंद भवन",
        ),
        (
            "स्टेशन रोड",
            "गांधी नगर",
            "गली नंबर 6, मॉडल टाउन",
            "नई बस्ती",
            "मंदिर मार्ग",
            "इंदिरा कॉलोनी",
            "अशोक मार्ग",
            "पुराना बाज़ार",
        ),
        (
            "स्टेट बैंक",
            "हनुमान मंदिर",
            "पानी की टंकी",
            "सरकारी स्कूल",
            "डाकघर",
            "पेट्रोल पंप",
            "गणेश स्वीट्स",
            "सिटी अस्पताल",
        ),
    ),
    "ta": (
        ("எண் {}", "கதவு எண் {}", "வீட்டு எண் {}", "பிளாட் {}"),
        ("முல்லை அபார்ட்மெண்ட்", "ஸ்ரீ நிவாஸ்", "வைகை பிளாட்ஸ்", "தாமரை இல்லம்", "அன்னை இல்லம்"),
        (
            "காந்தி தெரு",
            "பாரதி நகர்",
            "நேரு வீதி",
            "கோவில் தெரு",
            "2வது மெயின் ரோடு",
            "வ.உ.சி. தெரு",
            "அண்ணா நகர்",
        ),
        (
            "பிள்ளையார் கோவில்",
            "ஸ்டேட் பேங்க்",
            "பஸ் ஸ்டாண்ட்",
            "அரசு பள்ளி",
            "தண்ணீர் தொட்டி",
            "பெட்ரோல் பங்க்",
            "ரேஷன் கடை",
        ),
    ),
}
