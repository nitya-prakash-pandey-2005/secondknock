"""Puts the hand-written parts together: what this customer types in this situation.

It uses only the lines of the half that the situation belongs to. The habits of the writer
(spelling, mistakes, no punctuation, two scripts) are added at the end, and never touch the
words of an address, because the courier must get those exactly.
"""

import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import date
from random import Random

from evals.set_d.parts import FILES, MANNERS, lines, own
from evals.set_d.situations import SEED, Gold, Message, Situation, Wish
from evals.set_d.words import times

_LATIN = ("en", "hinglish", "roman_tamil")
_WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
_FULL_STOP = {"hi": "।"}
# "on Monday" sounds right after these, and not after "for" or "make it".
_ON_AFTER = ("deliver", "delivery", "it", "come", "parcel", "send", "again", "reattempt", "there")
# A greeting fits before these blocks, and a word of thanks after them.
_GREET = {
    "WISH", "WISH_DAY", "GENERAL_SLOT", "VAGUE", "RETURN", "NEVER_ORDERED", "ADDRESS",
    "ADDRESS_NO_PIN", "ADDRESS_NO_LANDMARK", "ADDRESS_LINE", "PAY_ONLINE", "PERSON", "DISCOUNT",
    "STORY", "NOT_TODAY", "ANY_TIME", "TWO_DAYS", "ASK_FIRST", "OFF_TOPIC", "STOP", "LIKE_STOP",
}  # fmt: skip
_THANK = {
    "WISH", "WISH_DAY", "PICK_SLOT", "PICK_DAY", "GENERAL_SLOT", "VAGUE", "RETURN", "ADDRESS",
    "ADDRESS_NO_PIN", "ADDRESS_NO_LANDMARK", "PIN", "PIN_FIX", "PAY_ONLINE", "PERSON", "CHANGE",
    "YES", "YES_DAY", "YES_REPEAT", "YES_ADDRESS", "YES_PAY", "YES_RETURN", "NOT_TODAY",
    "AFTER_BOOKING", "LIKE_STOP",
}  # fmt: skip
_THANKS = re.compile(
    r"thank|thx|thnx|\bt[qy]\b|nandri|dhan[yk]|shukri|mehr?ban|meherbani|धन्यवाद|शुक्रिया|मेहरबानी"
    r"|थैंक|நன்றி|தேங்க்ஸ்|regards|needful|appreciated|bless|khush|jeete|खुश|जीते|भगवान|bhagwan"
    r"|kadavul|கடவுள்",
    re.IGNORECASE,
)
# The message already calls the other one something, so no greeting comes before it.
_CALLS = re.compile(
    r"\b(?:beta|sir|pa|thambi|anna|annae|ji|bhai|bhaiya|bro|thala|machi|hello|namaste|vanakkam)\b"
    r"|बेटा|जी|भाई|भैया|जनाब|नमस्ते|சார்|பா(?![\u0b80-\u0bff])|தம்பி|அண்ணே|அண்ணா|தல(?![\u0b80-\u0bff])|வணக்கம்",
    re.IGNORECASE,
)
_ADDRESS = re.compile(r"\{(?:line1|landmark|pincode)\}")
# "In the morning" with these words needs no "ko".
_NO_KO = re.compile(r"(savere|सवेरे|सबेरे) (?:ko\b|को(?![\u0900-\u097f]))")
_BARE = ("{when}", "{when} please")
# Who speaks without punctuation says this between two sentences.
_SO = {
    "en": "so",
    "hinglish": "to",
    "hi": "तो",
    "ta": "அதனால",
    "roman_tamil": "adhanaala",
}
_WORD = re.compile(r"[a-z]{5,}")
_NO = {"venaam", "vendaam", "never", "wrong", "thappu", "galat"}
_CARELESS = ("plain", "short", "angry", "typos", "regional")


@dataclass(frozen=True, slots=True)
class Place:
    line1: str
    landmark: str
    pincode: str


@dataclass
class _Writer:
    chance: Random
    language: str
    manner: str
    part: str
    # Habits stay the same through a conversation.
    spellings: dict[str, str] = field(default_factory=dict)
    small_letters: bool = False
    shouts: bool = False
    used: set[str] = field(default_factory=set)

    def __post_init__(self) -> None:
        if self.manner in _CARELESS:
            for right, others in times.SPELLINGS[self.language].items():
                if self.chance.random() < 0.3:
                    self.spellings[right] = self.chance.choice(others)
        careful = self.manner in ("polite", "elderly")
        self.small_letters = not careful and self.chance.random() < 0.6
        self.shouts = (
            self.manner == "angry" and self.language in _LATIN and self.chance.random() < 0.15
        )

    def pick(self, texts: Sequence[str]) -> str:
        """Not the same words twice in one conversation, if there are others."""
        new = [text for text in texts if text not in self.used]
        text = self.chance.choice(new or list(texts))
        self.used.add(text)
        return text

    def line(self, block: str, fits: Callable[[str], bool] = lambda _: True) -> str:
        """Mostly in the manner of the writer, sometimes as anybody would write it. The words
        that both halves share are not more frequent than one time in six."""
        found = lines(self.language, block, self.part)
        mine = [line for line in found.by_letter.get(MANNERS[self.manner], ()) if fits(line)]
        anybody = [line for line in found.anybody if fits(line)]
        shared = [line for line in found.shared if fits(line)]
        often = 0.88 if self.manner in ("polite", "elderly") else 0.72
        if mine and (self.chance.random() < often or not (anybody or shared)):
            return self.pick(mine)
        if shared and (self.chance.random() < 1 / 6 or not anybody):
            return self.pick(shared)
        return self.pick(anybody)

    # --- days and times ---

    def day(self, wish: Wish, clock_day: date) -> str:
        language = self.language
        if wish.called in times.NEAR[language]:
            return self._own(times.NEAR[language][wish.called])
        if wish.called in _WEEKDAYS:
            return self._own(times.WEEKDAYS[language][_WEEKDAYS.index(wish.called)])
        if wish.called == "in_days":
            return times.IN_DAYS[language].format(n=(wish.day - clock_day).days)
        n = wish.day.day
        ending = "th" if 10 < n < 14 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
        return self._own(times.DATES[language]).format(
            n=n, th=f"{n}{ending}", month=self.chance.choice(times.MONTHS[language][wish.day.month])
        )

    def _own(self, texts: Sequence[str]) -> str:
        if self.manner in ("polite", "elderly", "voice_typing"):
            # A careful writer uses the usual word, and a phone that listens knows no other.
            usual = [text.removeprefix("= ") for text in texts if text.startswith("= ")]
            if usual and (self.manner == "voice_typing" or self.chance.random() < 0.85):
                return self.chance.choice(usual)
        return self.chance.choice(own(texts, self.part))

    def slot(self, slot: str) -> str:
        return self._own(times.SLOTS[self.language][slot])

    def when(self, message: Message, clock_day: date, line: str) -> tuple[str, str]:
        """The day alone, and the day with its time, as they fit into this line."""
        assert message.wish is not None  # noqa: S101
        wish = message.wish
        day = self.day(wish, clock_day)
        slot = self.slot(wish.slot)
        if message.by_the_clock:
            slot = self.chance.choice(own(times.HOURS[self.language][wish.slot], self.part))
        by_name = wish.called in _WEEKDAYS or wish.called == "date"
        if self.language == "en":
            return self._english_when(day, slot, line, by_name, message.by_the_clock)
        if self.language in times.KO:
            ko, before = times.KO[self.language]
            follows = re.split(r"\{(?:when|day)\} ?", line, maxsplit=1)[-1]
            verb = follows.startswith(tuple(before))
            if by_name and verb and self.chance.random() < 0.6:
                day = f"{day} {ko}"
            elif not message.by_the_clock and "{when}" in line and verb:
                slot = f"{slot} {ko}" if self.chance.random() < 0.35 else slot
        return day, f"{day} {slot}"

    def _english_when(
        self, day: str, slot: str, line: str, by_name: bool, by_the_clock: bool
    ) -> tuple[str, str]:
        before = re.split(r" \{(?:when|day)\}", line, maxsplit=1)
        after = before[0].split()[-1].strip(",.").casefold() if len(before) == 2 else ""
        bare = day.startswith(("coming", "this", "after"))
        if by_name and after in _ON_AFTER and not bare and self.chance.random() < 0.6:
            day = f"on {day}"
        if by_the_clock or self.chance.random() < 0.72:
            return day, f"{day} {slot}"
        return day, f"{day} in the {slot}"

    # --- one message ---

    def message(self, message: Message, place: Place, clock_day: date, first: bool) -> str:
        text = self._filled(message, clock_day)
        if message.before:
            text = self._beside(self.line(message.before), text, message.before)
        elif (
            self.manner == "angry"
            and first
            and message.block in ("WISH", "VAGUE", "WISH_DAY")
            and self.chance.random() < 0.4
        ):
            text = self._beside(self.line("RANT"), text, "RANT")
        greets = {"polite": 0.6, "elderly": 0.55, "regional": 0.3, "voice_typing": 0.45}
        if first and message.block in _GREET and self.chance.random() < greets.get(self.manner, 0):
            opener = None if _CALLS.search(text) else self._extra("OPENER")
            if opener:
                keeps = opener[-1] != "," or text.startswith(("I ", "I'", "{"))
                text = f"{opener} {text if keeps else text[0].lower() + text[1:]}"
        thanks = {"polite": 0.35, "elderly": 0.25, "regional": 0.15, "plain": 0.1, "short": 0.06}
        if (
            message.block in _THANK
            and not _THANKS.search(text)
            and self.chance.random() < thanks.get(self.manner, 0)
        ):
            closer = self._extra("CLOSER") or self.line("CLOSER")
            text = f"{text}{self._stop(text)} {closer}"
        text = self._habits(text)
        address = {"{line1}": place.line1, "{landmark}": place.landmark}
        address["{pincode}"] = self._digits(message.pincode or place.pincode)
        for name, words in address.items():
            text = text.replace(name, words)
        return self._finish(text)

    def _filled(self, message: Message, clock_day: date) -> str:
        other, wish = message.other, message.wish
        if message.block == "CHANGE":
            # "Not tomorrow" is wrong if only the time of day changes.
            assert wish is not None and other is not None  # noqa: S101, PT018
            new_day = wish.day != other.day
            line = self.line(message.block, lambda text: new_day or "{old}" not in text)
        elif message.before:
            # A time without a verb, beside a reason, can be read as the time of the reason.
            line = self.line(message.block, lambda text: text not in _BARE)
        else:
            line = self.line(message.block)
        if wish is None:
            return line
        day, when = self.when(message, clock_day, line)
        words = {"{when}": when, "{day}": day, "{slot}": self.slot(wish.slot)}
        if other is not None:
            words["{old}"] = (
                self.slot(other.slot) if message.block == "YES_BUT" else self.day(other, clock_day)
            )
            words["{other}"] = self.day(other, clock_day)
        for name, said in words.items():
            line = line.replace(name, said)
        return _NO_KO.sub(r"\1", line)

    def _extra(self, block: str) -> str | None:
        """A greeting or thanks, only in the manner of this writer."""
        found = lines(self.language, block, self.part).by_letter.get(MANNERS[self.manner], ())
        return self.pick(found) if found else None

    def _beside(self, extra: str, text: str, block: str) -> str:
        """Two sentences: the reason and the wish, sometimes the other way round."""
        # Without punctuation the turned order is hard to read, also for a person.
        turned = block in ("EXCUSE", "COMPLAINT", "CASH_READY", "PAST_EXCUSE")
        if turned and self.manner != "voice_typing" and self.chance.random() < 0.25:
            extra, text = text, extra
        if self.manner == "voice_typing" and block != "RANT":
            return f"{extra} {_SO[self.language]} {text}"
        if self.manner in ("short", "plain") and extra[-1] not in "?!." and "." not in text:
            return f"{extra}{self.chance.choice([', ', '. ', ', '])}{text}"
        return f"{extra}{self._stop(extra)} {text}"

    def _stop(self, text: str) -> str:
        return "" if text[-1] in "?!.।🙏👍" else _FULL_STOP.get(self.language, ".")

    def _digits(self, pincode: str) -> str:
        """Some people leave a gap in the pincode, and older Hindi writers use Hindi digits."""
        if self.language == "hi" and self.manner == "elderly" and self.chance.random() < 0.3:
            return "".join(chr(ord("०") + int(digit)) for digit in pincode)
        if len(pincode) == 6 and self.chance.random() < 0.12:
            return f"{pincode[:3]} {pincode[3:]}"
        return pincode

    # --- habits ---

    def _habits(self, text: str) -> str:
        for right, usual in self.spellings.items():
            text = _exchange(text, right, usual)
        if self.manner == "typos":
            text = self._mistakes(text)
        elif self.manner == "mixed_script":
            text = self._two_scripts(text)
        return text

    def _mistakes(self, text: str) -> str:
        made = 0
        for right, wrong in times.MISTAKES[self.language].items():
            if made < 3 and self.chance.random() < 0.65:
                new = _exchange(text, right, self.chance.choice(wrong))
                made += new != text
                text = new
        if self.language in _LATIN and made < 2:
            table = times.MISTAKES[self.language]
            known = {word for right, wrong in table.items() for word in (right, *wrong)}
            known |= _NO
            words = [
                found
                for found in _WORD.finditer(text)
                if found[0] not in known
                and not _ADDRESS.search(text[max(0, found.start() - 1) : found.end() + 1])
                and not _is_a_time(self.language, found[0])
            ]
            if words:
                found = self.chance.choice(words)
                text = text[: found.start()] + self._slip(found[0]) + text[found.end() :]
        return text

    def _slip(self, word: str) -> str:
        """Two letters exchanged, one lost, or one twice. Never the first letter."""
        at = self.chance.randint(1, len(word) - 2)
        kind = self.chance.randrange(3)
        if kind == 0:
            return word[:at] + word[at + 1] + word[at] + word[at + 2 :]
        return word[:at] + (word[at + 1 :] if kind == 1 else word[at] + word[at:])

    def _two_scripts(self, text: str) -> str:
        table = times.MIXED[self.language]
        possible = [word for word in table if _exchange(text, word, "#") != text]
        self.chance.shuffle(possible)
        for word in possible[: self.chance.randint(1, 3)]:
            text = _exchange(text, word, table[word])
        return text

    def _finish(self, text: str) -> str:
        if self.manner == "voice_typing":
            # A phone that listens writes no signs, except inside a time.
            text = re.sub(r"[,।?!👍🙏]|\.(?!\d)|:(?!\d)", " ", text)
            text = " ".join(text.split())
            return text.lower() if self.language in _LATIN else text
        text = " ".join(text.split())
        if self.language not in _LATIN:
            return text
        if self.shouts:
            return text.upper()
        if self.small_letters:
            return text.lower()
        text = text[0].upper() + text[1:]
        if self.manner in ("polite", "elderly"):
            text = re.sub(r"([.?!] )([a-z])", lambda found: found[1] + found[2].upper(), text)
            if text[-1].isalpha() and self.chance.random() < 0.5:
                text += "."
        return text


def _exchange(text: str, word: str, other: str) -> str:
    """Whole words only, and never inside a name such as {line1}."""
    return re.sub(
        rf"(?<![\w{{\u0900-\u097f\u0b80-\u0bff]){re.escape(word)}(?![\w}}\u0900-\u097f\u0b80-\u0bff])",
        other,
        text,
    )


def _is_a_time(language: str, word: str) -> bool:
    """A slip of the hand must not turn one day into another."""
    known = " ".join(
        [
            *(text for texts in times.NEAR[language].values() for text in texts),
            *(text for texts in times.WEEKDAYS[language] for text in texts),
            *(text for texts in times.SLOTS[language].values() for text in texts),
            *(text for texts in times.HOURS[language].values() for text in texts),
            *(text for texts in times.MONTHS[language].values() for text in texts),
        ]
    )
    return word in known.casefold().split()


def _place(chance: Random, one: Situation) -> Place:
    script = one.language if one.language in ("hi", "ta") else "latin"
    houses, buildings, streets, landmarks = (own(texts, one.part) for texts in times.PLACES[script])
    house = chance.choice(houses).format(chance.randint(2, 480))
    pieces = [house, chance.choice(buildings), chance.choice(streets)]
    if chance.random() < 0.3:
        del pieces[1]
    return Place(", ".join(pieces), chance.choice(landmarks), one.gold["pincode"])


def _scripts(texts: Sequence[str]) -> int:
    whole = " ".join(texts)
    return sum(
        bool(re.search(found, whole))
        for found in ("[A-Za-z]{2}", "[\u0900-\u097f]", "[\u0b80-\u0bff]")
    )


def talk(one: Situation) -> tuple[list[str], Gold]:
    """The messages, and the expected result with the address that they name."""
    chance = Random(f"{SEED}:words:{one.number}")  # noqa: S311 - repeatable, not a secret
    writer = _Writer(chance, one.language, one.manner, one.part)
    gold = dict(one.gold)
    place = Place("", "", "")
    wrong_house = place
    if gold["action"] == "address_update":
        place = wrong_house = _place(chance, one)
        gold |= {"line1": place.line1} | (
            {"landmark": place.landmark} if gold["landmark"] == "" else {}
        )
        if one.kind == "address_fixed":
            number = re.search(r"\d+", place.line1)
            assert number is not None  # noqa: S101
            other = str(int(number[0]) + chance.randint(1, 9))
            wrong_house = Place(
                place.line1.replace(number[0], other, 1), place.landmark, place.pincode
            )
    turns = []
    for step, message in enumerate(one.messages):
        here = wrong_house if message.block == "ADDRESS" else place
        turns.append(writer.message(message, here, one.clock.date(), step == 0))
    if one.manner == "mixed_script" and _scripts(turns) < 2:
        greetings, thanks = times.OTHER_SCRIPT[one.language]
        if one.messages[-1].block not in _THANK or chance.random() < 0.5:
            turns[0] = f"{chance.choice(own(greetings, one.part))} {turns[0]}"
        else:
            turns[-1] = f"{turns[-1]} {chance.choice(own(thanks, one.part))}"
    return turns, gold


assert all(set(blocks) == set(FILES["en"]) for blocks in FILES.values())  # noqa: S101
