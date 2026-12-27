"""Days that only our own question makes clear: "29", "one day later" and "not Monday".

With "Monday, 28 December" on the screen, "one day later" is Tuesday. Read alone, it is one day
from today, which is Monday again, and a quick "yes" would then book the day they did not want.
What we make of the answer is shown once more before anything is booked.
"""

import re
from collections.abc import Sequence
from datetime import date, timedelta

from secondknock.contracts import TemplateRef
from secondknock.understanding.words import fold, is_time_word, meaning_of, split_words

# After any other question a bare number may be a house.
_ABOUT_A_DAY = frozenset(
    {
        "ask_day",
        "ask_day_slot",
        "ask_payment_or_day",
        "detail_reattempt",
        "open_future",
        "open_general",
        "open_not_reachable",
        "open_other",
        "reminder_slot",
    }
)
_A_FEW = 8

# Up to 12 it may be an hour, or the second part of the day.
_BARE_DAY = re.compile(
    r"(?P<before>(?:(?:oh|ohh|ok|okay|sorry|no|nahi|yes|haan|ha|ji|hi|sir|actually|i|im|we"
    r"|mean|meant|want|need|prefer|make|do|book|try|its|it|is|to|for|please|pls|then|let|lets"
    r"|say|maybe|how|about|and|but|instead|matlab|mera|mujhe|se|aap|theek|hai|illa|illai|sari"
    r"|सॉरी|नहीं|हाँ|हां|मुझे|मतलब|இல்ல|சாரி|சரி) )*)"
    r"(?P<day>1[3-9]|2\d|3[01])(?:st|nd|rd|th)?"
    r"(?: (?:please|pls|plz|sir|ji|ok|okay|is|works|fine|good|best|better|instead"
    r"|then|only|it|for|me|will|do|would|be|kar|kr|karo|kardo|do|dijiye|dena|rakho|rakh|chalega"
    r"|theek|thik|hai|hoga|sahi|par|pe|bhejo|bhej|aana|aao|la|vaanga|vanga|pannunga"
    r"|seri|sari|कर|करो|दो|दीजिए|चलेगा|ठीक|है|भेजो|பண்ணுங்க|வாங்க|சரி))*"
)
_AGREES = frozenset({"ok", "okay", "yes", "haan", "ha", "ji", "sari", "हाँ", "हां", "சரி"})

_ONE = r"(?:one|a|1|ek|oru|एक|ஒரு)"
_ONE_LATER = re.compile(
    rf"(?<!\S)(?:{_ONE} (?:more )?days? (?:later|after|afterwards)(?: (?:that|this))?"
    rf"|{_ONE} more day|(?:the )?(?:very )?next day(?: after)?|(?:the )?following day"
    r"|(?:the )?day after (?:that|this)|(?:the )?day after(?=$| (?:please|pls|then|works|is))"
    rf"|(?:uske |us ke |iske |is ke )?(?:{_ONE} din (?:aur )?(?:baad|bad)|agle din|agla din)"
    r"|(?:उसके |इसके )?(?:एक दिन (?:और )?बाद|अगले दिन|अगला दिन)"
    r"|(?:adhukku |athukku |adhuku )?(?:adutha naal|aduththa naal"
    r"|oru naal (?:kalichu|kazhichu|kalithu|apram|appuram|pinnadi))"
    r"|(?:அதுக்கு |அதற்கு )?(?:அடுத்த நாள்|ஒரு நாள் (?:கழிச்சு|கழித்து|அப்புறம்|பிறகு)))(?!\S)"
    # "One day after tomorrow" says itself from where to count.
    r"(?! (?:tomorrow|today|kal|aaj)(?!\S))"
)
_TWO_LATER = re.compile(r"(?<!\S)(?:two|2) days (?:later|after that|after this)(?!\S)")

_EXCEPT = re.compile(
    r"(?<!\S)(?:except(?: for)?|excluding|other than|apart from|besides|but not)(?: on)?"
    r" (?P<time>\S+)"
)
_EXCEPT_AFTER = re.compile(
    r"(?<!\S)(?P<time>\S+) (?:(?:ke |के )?(?:alawa|alava|ilawa|siva|sivay|अलावा|सिवा|सिवाय)"
    r"|(?:ko |को )?(?:chhod|chod|chhor|chor|छोड़|छोड)(?: ?(?:kar|ke|कर|के))"
    r"|(?:ai |a )?(?:thavira|thavirthu|தவிர|தவிர்த்து))(?!\S)"
)


def with_the_day_meant(text: str, question: Sequence[TemplateRef]) -> str:
    said = " ".join(fold(text).split())
    changed = _EXCEPT.sub(lambda m: _not_that(m, "not {}"), said)
    changed = _EXCEPT_AFTER.sub(lambda m: _not_that(m, "{} nahi,"), changed)
    if len(split_words(said)) <= _A_FEW:
        changed = _beside_the_question(changed, question)
    return text if changed == said else changed


def _beside_the_question(said: str, question: Sequence[TemplateRef]) -> str:
    if shown := _shown_day(question):
        said = _TWO_LATER.sub(_in_words(shown + timedelta(days=2)), said)
        said = _ONE_LATER.sub(_in_words(shown + timedelta(days=1)), said)
    if _ABOUT_A_DAY.isdisjoint(ref.key for ref in question):
        return said
    if bare := _BARE_DAY.fullmatch(re.sub(r"[.,!]+(?= |$)", "", said)):
        agrees = "" if _AGREES.isdisjoint(bare["before"].split()) else "ok "
        return f"{agrees}{bare['day']} tarikh"
    return said


def _not_that(match: re.Match[str], no: str) -> str:
    """ "Except Monday" must not read as a wish for Monday."""
    words = split_words(match["time"])
    if len(words) != 1 or not is_time_word(meaning_of(words[0]) or words[0]):
        return match[0]
    return no.format(match["time"])


def _shown_day(question: Sequence[TemplateRef]) -> date | None:
    for ref in question:
        if ref.key == "detail_reattempt":
            return date.fromisoformat(ref.params["date"])
    return None


def _in_words(day: date) -> str:
    return f"{day.day} {day:%B}".lower()
