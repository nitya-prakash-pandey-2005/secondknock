"""Numbers that are written as words, as people do when they speak to the keyboard."""

import re

from secondknock.understanding.sounds import hindi_key, tamil_key
from secondknock.understanding.times import DATE_WORD, MONTHS

_ENGLISH = "zero one two three four five six seven eight nine ten eleven twelve"
_HINDI = """0:shunya shuny sunya zero|1:ek|2:do|3:teen|4:chaar|5:paanch
|6:chhe chhah chhai छः|7:saat|8:aath|9:nau|10:das dus|11:gyarah|12:baarah"""
_TAMIL = """0:poojyam zero saibar saiber|1:onnu ondru onru oru|2:rendu irandu|3:moonu moondru
|4:naalu naangu|5:anju ainthu aindhu|6:aaru|7:ezhu|8:ettu|9:ombodhu onbadhu ombadhu
|10:pathu paththu|11:padhinonnu padhinondru padhinoru|12:pannendu pannirendu pannirandu"""


def _numbers(table: str) -> dict[str, int]:
    numbers = {}
    for entry in table.replace("\n", " ").split("|"):
        digits, _, words = entry.partition(":")
        numbers.update(dict.fromkeys(words.split(), int(digits)))
    return numbers


_BY_WORD = {word: number for number, word in enumerate(_ENGLISH.split())}
_BY_HINDI = {hindi_key(word): number for word, number in _numbers(_HINDI).items()}
_BY_TAMIL = {tamil_key(word): number for word, number in _numbers(_TAMIL).items()}
# "Aararai mani" is half past six.
_HALF_PAST_IN_TAMIL = {
    f"{key[:-1]}{half}": number for key, number in _BY_TAMIL.items() for half in ("arai", "ara")
}


def number_of(word: str) -> int | None:
    """0 to 12, or None. `word` is folded."""
    if word in _BY_WORD:
        return _BY_WORD[word]
    if any("\u0b80" <= char <= "\u0bff" for char in word):
        return _BY_TAMIL.get(tamil_key(word))
    found = _BY_HINDI.get(hindi_key(word))
    return _BY_TAMIL.get(tamil_key(word)) if found is None else found


_HOUR_WORDS = frozenset(
    ["baje", "bje", "बजे", "manikku", "mani", "மணிக்கு", "மணி", "மணிக்குள்ள", "pm", "am", "oclock"]
)
_WORD = re.compile(r"[^\s,.!?;:|।()\"-]+")
_BETWEEN_NUMBERS = re.compile(r" ?(?:-|–|se|से|to| ) ?")


def hours_in_digits(folded: str) -> str:
    """ "Paanch chhe baje" becomes "5 se 6 baje". Other number words stay."""
    words = list(_WORD.finditer(folded))
    result = folded
    for i in range(len(words) - 1, 0, -1):
        if words[i].group() not in _HOUR_WORDS:
            continue
        last = words[i - 1]
        hour = number_of(last.group()) or _HALF_PAST_IN_TAMIL.get(tamil_key(last.group()))
        if not hour:
            continue
        start, spelled = last.start(), str(hour)
        first = words[i - 2] if i > 1 else None
        if first is not None and _BETWEEN_NUMBERS.fullmatch(folded[first.end() : last.start()]):
            first_hour = number_of(first.group())
            if first_hour:
                start, spelled = first.start(), f"{first_hour} se {hour}"
        result = result[:start] + spelled + result[last.end() :]
    return result


# --- days of the month ----------------------------------------------------------------

_LARGE_HINDI = """13:terah|14:chaudah|15:pandrah pandra|16:solah|17:satrah|18:atharah athara
|19:unnis|20:bees|21:ikkis|22:bais baais|23:teis|24:chaubis|25:pachis pachees|26:chhabbis
|27:sattais|28:atthais|29:untis unatis|30:tees|31:ikattis ikatis"""
_LARGE_TAMIL = """13:padhimoonu|14:padhinaalu|15:padhinanju|16:padhinaaru|17:padhinezhu
|18:padhinettu|19:pathombodhu|20:irubadhu|30:muppadhu"""
_ORDINALS = """first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth
thirteenth fourteenth fifteenth sixteenth seventeenth eighteenth nineteenth twentieth"""
_TENS_OF_A_MONTH = {"twenty": 20, "thirty": 30, "twentieth": 20, "thirtieth": 30}
_TENS_OF_A_MONTH_IN_TAMIL = {tamil_key("irubathi"): 20, tamil_key("muppathi"): 30}
_LARGE_BY_HINDI = {hindi_key(word): number for word, number in _numbers(_LARGE_HINDI).items()}
_LARGE_BY_TAMIL = {tamil_key(word): number for word, number in _numbers(_LARGE_TAMIL).items()}
_BY_ORDINAL = {word: number for number, word in enumerate(_ORDINALS.split(), 1)}
# "ஆறாம் தேதி" and "aaravadhu thethi". The last "u" of the number gives way to the ending.
_BY_TAMIL_ORDINAL = {
    f"{key[:-1]}{ending}": number
    for key, number in (_BY_TAMIL | _LARGE_BY_TAMIL).items()
    if key.endswith("u")
    for ending in ("am", "avatu")
}
_A_DATE_WORD = re.compile(DATE_WORD)
_LONGEST_MONTH = 31


def _day_number(word: str) -> int | None:
    return (
        number_of(word)
        or _BY_ORDINAL.get(word)
        or _TENS_OF_A_MONTH.get(word)
        or (int(_LARGE[word]) if word in _LARGE else None)
        or _LARGE_BY_HINDI.get(hindi_key(word))
        or _LARGE_BY_TAMIL.get(tamil_key(word))
        or _BY_TAMIL_ORDINAL.get(tamil_key(word))
    )


def dates_in_digits(folded: str) -> str:
    """ "Chhe tarikh" becomes "6 tarikh", and "january the sixth" becomes "january the 6th"."""
    words = list(_WORD.finditer(folded))
    result = folded
    i = len(words)
    while i > 0:
        i -= 1
        said, end = words[i].group(), words[i].end()
        day = _day_number(said)
        if day is None or not _names_a_day(words, i):
            continue
        if day < 10 and (tens := _tens_before(words, i)):
            i, day = i - 1, tens + day
        ordinal = "th" if said in _BY_ORDINAL or said.endswith("tieth") else ""
        if day <= _LONGEST_MONTH:
            result = f"{result[: words[i].start()]}{day}{ordinal}{result[end:]}"
    return result


def _tens_before(words: list[re.Match[str]], at: int) -> int:
    before = words[at - 1].group() if at else ""
    return _TENS_OF_A_MONTH.get(before) or _TENS_OF_A_MONTH_IN_TAMIL.get(tamil_key(before)) or 0


def _names_a_day(words: list[re.Match[str]], at: int) -> bool:
    """A number beside a month or beside "tarikh". "Second floor" and "ek baar" are no dates."""
    said = [word.group() for word in words]
    after = [word for word in said[at + 1 : at + 3] if word != "of"][:1]
    before = [word for word in said[max(0, at - 3) : at] if word not in ("the", *_TENS_OF_A_MONTH)]
    # "Ek date batao" is "name a date", and "do" is mostly "give".
    is_vague = number_of(said[at]) in (1, 2)
    if any(_A_DATE_WORD.fullmatch(w) and not (w == "date" and is_vague) for w in after):
        return True
    if any(word in _SURE_MONTHS for word in after):
        return True
    if said[at] in _BY_ORDINAL and said[max(0, at - 2) : at] == ["on", "the"]:
        return True
    return before[-1:] != [] and before[-1] in _SURE_MONTHS and not is_vague


# "May" is mostly another word.
_SURE_MONTHS = frozenset(MONTHS) - {"may", "mar", "march"}


# --- digits one by one ----------------------------------------------------------------

_TEENS = "thirteen fourteen fifteen sixteen seventeen eighteen nineteen"
_TENS = "twenty thirty forty fifty sixty seventy eighty ninety"
_LARGE = {word: str(number) for number, word in enumerate(_TEENS.split(), 13)}
_ROUND = {word: str(number) for number, word in enumerate(_TENS.split(), 2)}
_REPEATS = {"double": 2, "triple": 3, "dabal": 2, "डबल": 2, "டபுள்": 2}
_FEWEST_SPOKEN = 4


def digits_in_figures(text: str) -> str:
    """ "Pin five six double zero three eight" becomes "Pin 560038".

    Only a long row of digits is changed. "Gali number teen" stays as the customer wrote it.
    """
    result = text
    words = list(_WORD.finditer(text))
    for row in reversed(_rows_of_digits(words)):
        figures = _figures([word.group().casefold() for word in row])
        if len(row) >= _FEWEST_SPOKEN and figures:
            result = result[: row[0].start()] + figures + result[row[-1].end() :]
    return result


def _rows_of_digits(words: list[re.Match[str]]) -> list[list[re.Match[str]]]:
    rows: list[list[re.Match[str]]] = [[]]
    for match in words:
        word = match.group().casefold()
        if word in _REPEATS or word in _LARGE or word in _ROUND or _one_digit(word):
            rows[-1].append(match)
        elif rows[-1]:
            rows.append([])
    return [row for row in rows if row]


def _one_digit(word: str) -> str | None:
    if len(word) == 1 and word.isdigit():
        return word
    number = number_of(word)
    return str(number) if number is not None and number < 10 else None


def _figures(words: list[str]) -> str | None:
    figures, repeat, tens = "", 1, ""
    for word in words:
        if word in _REPEATS:
            repeat = _REPEATS[word]
            continue
        digit = _one_digit(word)
        if tens and digit and digit != "0":
            figures, tens = figures + tens + digit, ""
            continue
        figures, tens = figures + (tens + "0" if tens else ""), ""
        if word in _ROUND:
            tens = _ROUND[word]
        else:
            figures += (_LARGE.get(word) or digit or "") * repeat
        repeat = 1
    return figures + (tens + "0" if tens else "") or None
