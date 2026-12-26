"""Find calendar dates and clock times in a message, and put one plain word in their place.

"23/12, after 6 pm" becomes "calendar23120000 , slotevening". The rules then read dates and
hours like any other word. All functions take text that `fold` has cleaned.

`is_time` says whether a spelling names a day or a part of the day. It is a parameter because
the word lists are in `words.py`, which uses this module.
"""

import re
from collections.abc import Callable
from datetime import date

from secondknock.understanding import vocabulary

type IsTime = Callable[[str], bool]


def _word_set(text: str) -> frozenset[str]:
    return frozenset(text.split())


# Python's \w leaves out the vowel signs of Hindi and Tamil. The Hindi full stop is no letter.
_LETTER = r"\w\u0900-\u0963\u0966-\u097f\u0b80-\u0bff"
_START = rf"(?<![{_LETTER}/.:-])"
_END = rf"(?![{_LETTER}])"

MONTHS = {
    spelling: int(number)
    for number, _, spellings in (
        line.partition(":") for line in vocabulary.MONTHS.strip().splitlines()
    )
    for spelling in spellings.split()
}

# --- calendar dates -------------------------------------------------------------------

_CALENDAR_WORD = re.compile(r"calendar(\d\d)(\d\d)(\d{4})")
_MONTH = "|".join(sorted(map(re.escape, MONTHS), key=len, reverse=True))
# "ஜனவரிய" and "ஜனவரியில" are "in January".
_IN_THE_MONTH = r"(?:யிலே|யில|ய|ல)?"
_ORDINAL = r"(?:st|nd|rd|th|ஆம்|ம்)"
DATE_WORD = (
    rf"(?:(?:tarikh|taarikh|tareekh|tareek|date|thethi|thedhi|theethi|तारीख){_END}"
    r"|தேதி[\u0b80-\u0bff]*)"
)
# "3/4 baje" is an hour, and "2/3 days" is a number of days.
_NOT_A_DATE = (
    r"(?! ?(?:(?:am|pm|a\.m|p\.m|oclock|o clock|baje|bje|बजे|மணி|mani|din|days?|दिन|naal|நாள்"
    rf"|hours?|ghante|minutes?|mins?|times?|baar|log|people|floor|bhk|percent){_END}|%|[:.]\d))"
)
_DATE_FORMS = [
    re.compile(pattern)
    for pattern in (
        # 2026-12-23
        rf"{_START}(?P<y>20\d\d)-(?P<m>\d\d)-(?P<d>\d\d){_END}",
        # 23 December, 23rd of Dec 2026. "After 5 may I come?" is not about May.
        rf"{_START}(?P<d>\d{{1,2}}) ?{_ORDINAL}?(?: of)?[ ,.-]{{0,2}}(?P<m>{_MONTH}){_IN_THE_MONTH}"
        rf"{_END}(?! (?:i|we|you|be|come){_END})(?:[ ,]{{1,2}}(?P<y>20\d\d){_END})?",
        # December 23
        rf"{_START}(?P<m>{_MONTH})[ ,.]{{0,2}}(?P<d>\d{{1,2}}) ?{_ORDINAL}?{_END}{_NOT_A_DATE}"
        rf"(?:,? (?P<y>20\d\d){_END})?",
        # 23/12 and 23/12/2026, but not "at home 24/7"
        rf"{_START}(?!24/7{_END})(?P<d>\d{{1,2}})/(?P<m>\d{{1,2}})"
        rf"(?:/(?P<y>(?:20)?\d\d))?{_END}(?!/){_NOT_A_DATE}",
        # 23-12-2026 and 5.1.2027
        rf"{_START}(?P<d>\d{{1,2}})[-.](?P<m>\d{{1,2}})[-.](?P<y>(?:20)?\d\d){_END}",
        # 23-12. Below 13 it may be a range of hours, such as "10-12".
        rf"{_START}(?P<d>1[3-9]|2\d|3[01])(?:-(?P<m>0?[1-9]|1[0-2])){_END}{_NOT_A_DATE}",
        # 23 tarikh, 23 தேதி
        rf"{_START}(?P<d>\d{{1,2}}) ?{_ORDINAL}? ?{DATE_WORD}",
        # tarikh 23
        rf"{_START}{DATE_WORD} (?P<d>\d{{1,2}}){_ORDINAL}?{_END}{_NOT_A_DATE}",
        # 23 ko
        rf"{_START}(?P<d>\d{{1,2}})(?= (?:ko|को){_END})",
    )
]
# "23rd", "on 23" and "23 evening". The words around it decide: "2nd floor" is not a day.
_DAY_ALONE = re.compile(
    rf"{_START}(?P<on>on the |on |the )?(?P<d>\d{{1,2}})(?P<ordinal>{_ORDINAL})?{_END}{_NOT_A_DATE}"
)


# "நாளைக்கு அடுத்த நாள்" and "naalaikku appuram": the day next to tomorrow.
_NEXT_TO_TOMORROW = re.compile(
    rf"{_START}(?:naa?la[iy]+(?:k?k[iu])?|நாளை(?:க்கு|க்கி)?) "
    rf"(?:adutha naal|aduththa naal|adutthanaal|அடுத்த நாள்|அடுத்த நாளு|அடுத்தநாள்"
    rf"|appuram|appram|apram|apparam|அப்புறம்|அப்பறம்|பிறகு){_END}"
    # "Kal ke baad" alone is "after tomorrow" or "since yesterday". With "wala din" it is a day.
    rf"|{_START}(?:kal ke (?:baad (?:wala|wale|waala|ka|ke)|agle|dusre) din"
    rf"|कल के (?:बाद (?:वाला|वाले|का|के)|अगले|दूसरे) दिन){_END}"
)


def days_in_words(folded: str) -> str:
    return _NEXT_TO_TOMORROW.sub("day after tomorrow", folded)


def is_calendar(word: str) -> bool:
    return _CALENDAR_WORD.fullmatch(word) is not None


def calendar_parts(word: str) -> tuple[int, int | None, int | None]:
    """Return day, month and year. None means that the customer did not say it."""
    match = _CALENDAR_WORD.fullmatch(word)
    if match is None:
        raise ValueError("not a calendar word")
    day, month, year = map(int, match.groups())
    return day, month or None, year or None


def dates_as_words(folded: str, is_time: IsTime) -> str:
    for form in _DATE_FORMS:
        folded = form.sub(_calendar_word, folded)

    def alone(match: re.Match[str]) -> str:
        after = match.string[match.end() :]
        said_as_day = match["ordinal"] or (match["on"] or "").startswith("on")
        # "23 evening" is a day, but "5 evening" may be an hour.
        before_slot = int(match["d"]) > 12 and is_time(_first_word(after))
        if before_slot or (said_as_day and _nothing_counted(after, is_time)):
            return _calendar_word(match)
        return match[0]

    return _DAY_ALONE.sub(alone, folded)


def _calendar_word(match: re.Match[str]) -> str:
    said = match.groupdict()
    day = int(said["d"])
    month = said.get("m") or "0"
    month_number = MONTHS[month] if month in MONTHS else int(month)
    year = int(said.get("y") or 0)
    if 0 < year < 100:
        year += 2000
    try:
        # 2000 had a 29 February, and January has 31 days.
        date(year or 2000, month_number or 1, day)
    except ValueError:
        return match[0]
    return f" calendar{day:02}{month_number:02}{year:04} "


# --- clock times ----------------------------------------------------------------------

_HOUR = r"\d{1,2}(?:[:.]\d\d)?"
_UNIT = r"(?:a\.?m\.?|p\.?m\.?|baje|bje|bajay|oclock|o clock|बजे|மணிக்குப்|மணிக்கு|மணி|manikk?u|mani)"
_TO = r" ?(?:-|–|to|se|से|முதல்|muthal|mudhal) ?"
_UNTIL = frozenset({"before", "by", "till", "until", "untill"})
_FROM = frozenset({"after", "post", "past", "from"})
_UNTIL_AFTER = r"(?:se|ke|से|के) (?:pehle|pahle|pehele|phle|पहले)|tak|तक|munnadi|முன்|முன்னாடி"
_FROM_AFTER = (
    r"(?:ke |के )?(?:baad|बाद)|onwards?|(?:ku )?(?:mela|mele|appuram|apram)|மேல்|மேல|மேலே"
    r"|பிறகு|அப்புறம்|அப்பறம்"
    # "4 மணி முதல் 6 மணி வரை" is a range, and there this word adds nothing.
    r"|(?P<range_end>வரை|varai)"
)
_CLOCK = re.compile(
    rf"(?<!\w)(?:(?P<before>{'|'.join(sorted(_UNTIL | _FROM))}) )?"
    rf"(?:(?P<first>{_HOUR}) ?{_UNIT}?{_TO})?(?P<last>{_HOUR}) ?(?P<unit>{_UNIT})(?!\w)"
    rf"(?: (?:(?P<until>{_UNTIL_AFTER})|(?P<since>{_FROM_AFTER})){_END})?"
)

# People leave out "pm" or "baje". These forms get a "baje", so that _CLOCK can read them.
_BETWEEN = re.compile(
    rf"(?<!\w)(?:between|from) ({_HOUR}) ?{_UNIT}? ?(?:and|to|&|-|–) ?"
    rf"({_HOUR})(?: ?({_UNIT}))?(?!\w)"
)
# "11 manikkulla" is one word for "before 11".
_WITHIN = re.compile(r"(manikk?u|மணிக்கு) ?(?:ll?a|kull?a|ull?a|ulle|ள்ளே|ள்ள|ள்|ள்ளயே|உள்ள|உள்ளே)(?!\w)")
_IN_BETWEEN = re.compile(
    rf"{_START}({_HOUR}) ?{_UNIT}? ?(?:aur|और|se|से|to|-) ?({_HOUR})(?: ?({_UNIT}))?"
    rf" (?:ke|के) (?:beech|bich|बीच){_END}"
)
_BARE_HOUR = re.compile(
    rf"{_START}(?P<word>after|before|by|till|until|from|around|at) (?P<hour>{_HOUR})"
    r"(?![\w/:%-])(?!\.\d)"
)
# "tomorrow 4-6". Only beside a day: elsewhere "4-6" can be anything.
_BARE_RANGE = re.compile(rf"{_START}(?P<first>{_HOUR}){_TO}(?P<last>{_HOUR}){_END}(?![:/%-])")
_BARE_KE_BAAD = re.compile(
    rf"{_START}(\d{{1,2}})(?= (?:(?:ke|के) (?:baad|pehle|pahle|बाद|पहले)"
    rf"|(?:se|से) (?:pehle|pahle|phle|पहले)){_END})"
)
# In "dopahar 12 se pehle" the noon only says which twelve is meant.
_NOON_TWELVE = re.compile(
    rf"{_START}(?:dopahar|dophar|dopehar|दोपहर|noon|madhiyam|மதியம்) (?:ko |को )?"
    rf"(?=12(?:[:.]00)? ?{_UNIT}? ?(?:{_UNTIL_AFTER}){_END})"
)
_TWELVE_NOON = re.compile(rf"{_START}12 ?noon{_END}")
_AFTER_A_TIME = _word_set(
    """please pls plz only in on at around is are would will works ok okay fine good best better
    suits or and but if ko को ke के hai है sir bhai ji for till until"""
)

_DAY_STARTS, _DAY_ENDS = 5, 21
# "7 to 9" and "8 to 9" are said of a morning too.
_MAY_BE_MORNING = 7


def _first_word(text: str) -> str:
    word = re.match(rf" *([{_LETTER}]+)", text)
    return word[1] if word else ""


def _nothing_counted(after: str, is_time: IsTime) -> bool:
    """False for "after 5 days" and "2nd floor": the number belongs to the next word."""
    word = _first_word(after)
    return not word or is_time(word) or word in _AFTER_A_TIME


def _with_unit(folded: str, is_time: IsTime) -> str:
    def between(match: re.Match[str]) -> str:
        first, last, unit = match.groups()
        after = match.string[match.end() :]
        if unit is None and not (_is_hour(last) and _nothing_counted(after, is_time)):
            return match[0]
        return f"{first} to {last} {unit or 'baje'}"

    def in_between(match: re.Match[str]) -> str:
        first, last, unit = match.groups()
        return f"{first} to {last} {unit or 'baje'}" if _is_hour(last) else match[0]

    def beside_a_day(match: re.Match[str]) -> str:
        after = match.string[match.end() :]
        before = match.string[: match.start()].split()[-1:]
        beside = is_time(_first_word(after)) or any(map(is_time, before))
        hours = _is_hour(match["first"]) and _is_hour(match["last"])
        if not (beside and hours and _nothing_counted(after, is_time)):
            return match[0]
        return f"{match['first']} to {match['last']} baje"

    def bare(match: re.Match[str]) -> str:
        after = match.string[match.end() :]
        if not _is_hour(match["hour"]) or not _nothing_counted(after, is_time):
            return match[0]
        if match["word"] == "at":
            # "At 12, Rose Villa" is a house. "Tomorrow at 5" and "at 5 tomorrow" are hours.
            before = match.string[: match.start()].split()[-1:]
            if not (is_time(_first_word(after)) or any(map(is_time, before))):
                return match[0]
        return f"{match['word']} {match['hour']} baje"

    folded = _NOON_TWELVE.sub("", _TWELVE_NOON.sub("12 pm", folded))
    folded = _WITHIN.sub(r"\1 munnadi", folded)
    folded = _BETWEEN.sub(between, folded)
    folded = _IN_BETWEEN.sub(in_between, folded)
    folded = _BARE_RANGE.sub(beside_a_day, folded)
    folded = _BARE_HOUR.sub(bare, folded)
    return _BARE_KE_BAAD.sub(lambda m: f"{m[1]} baje" if _is_hour(m[1]) else m[0], folded)


def _is_hour(text: str) -> bool:
    return 1 <= _number(text) <= 12


def _number(hour: str) -> int:
    return int(re.split(r"[:.]", hour)[0])


def _slot_words(match: re.Match[str]) -> str:
    unit, last = match["unit"], _number(match["last"])

    def hour24(hour: int) -> int:
        if unit.startswith("p") or (not unit.startswith("a") and 1 <= hour <= 8):
            return hour if hour >= 12 else hour + 12
        return hour

    end = hour24(last)
    hours = [end]
    if match["first"]:
        first = _number(match["first"])
        # "11 to 1 pm" starts in the morning although only the end says pm.
        start = first if first > last or first >= 9 else hour24(first)
        if start > end and first < _MAY_BE_MORNING:
            # "Shaam 4 se 9 baje": nobody means nine in the morning.
            end += 12
        hours = list(range(start, end)) or [start, end - 1]
    elif match["before"] in _UNTIL or match["until"]:
        hours = list(range(_DAY_STARTS, end)) or [end - 1]
    elif match["before"] in _FROM or (match["since"] and not match["range_end"]):
        hours = list(range(end, _DAY_ENDS)) or [end]
    # Hours in two slots give two words, and then only the slot has to be asked.
    return f" {' or '.join(dict.fromkeys(map(_slot_word, hours)))} "


def _slot_word(hour: int) -> str:
    if not _DAY_STARTS <= hour < _DAY_ENDS:
        return "night"
    return "slotmorning" if hour < 12 else "slotafternoon" if hour < 16 else "slotevening"


def hours_as_slots(folded: str, is_time: IsTime) -> str:
    return _CLOCK.sub(_slot_words, _with_unit(folded, is_time))


def without_hours(folded: str, is_time: IsTime) -> str:
    """Remove clock times, so the digits left over can be checked for addresses."""
    return _CLOCK.sub(" ", _with_unit(folded, is_time))
