"""Answers that are short because our own question says the rest.

"3-5" after "which part of the day?" is a time, and anywhere else it can be anything. So a whole
message is written out in full before the rules read it. Nothing in here is a yes, and what we
make of an answer is still shown to the customer before anything is booked.
"""

import re
from collections.abc import Sequence

from secondknock.contracts import TemplateRef
from secondknock.understanding.words import fold, split_words


def _table(source: str) -> dict[str, str]:
    """`meaning: answer | answer`. A meaning is a message that the rules can read."""
    found = {}
    for line in source.strip().splitlines():
        meaning, answers = line.split(":", 1)
        for answer in answers.split("|"):
            found[_plain(answer)] = meaning.strip()
    return found


def _plain(text: str) -> str:
    return " ".join(split_words(fold(text).replace("'", "")))


_PART_OF_THE_DAY = _table(
    """
    morning: 1st half | first half | forenoon | early | early slot | first slot | subah wala
    afternoon: 2nd half | second half | lunch time | lunch ke time | lunch break | post lunch
    afternoon: lunch ke baad | lunch time me | dopahar wala
    evening: after office | after office hours | after work | office ke baad | kaam ke baad | late
    evening: late slot | last slot | office se aane ke baad | shaam wala | ऑफिस के बाद
    anytime: any | anything | anything is fine | any is fine | whole day | whole day available
    anytime: full day | full day available | all day | available all day | home all day
    anytime: i am home all day | i am available whole day | jo bhi ho | jo bhi | koi bhi
    anytime: koi bhi chalega | koi bhi time | koi sa bhi | koi bhi slot | jab aap chaho
    anytime: jab aap chahe | jab chaho | din bhar | din bhar ghar pe hu | poora din | pura din
    anytime: poora din ghar pe hu | pura din ghar pe hu | poora din ghar par hu | sab chalega
    anytime: eppo venumna | eppo venumna vaanga | eppo vena vaanga | eppo vena | full ah free
    anytime: कोई भी | कोई भी चलेगा | पूरा दिन | दिन भर | पूरा दिन घर पर हूँ | जब आप चाहें
    anytime: எப்போ வேணும்னாலும் | எப்ப வேணும்னாலும் | எப்போ வேணா வாங்க | எப்ப வேணா வாங்க
    """
)
_DAY = _table(
    """
    anytime: daily | roz | everyday | every day | any date | koi sa bhi din | रोज
    tomorrow: tomo | tomm | tmrow | tommorrow | next day | agle din
    monday: next monday | agle monday | coming monday | is monday
    tuesday: next tuesday | agle tuesday | coming tuesday | is tuesday
    wednesday: next wednesday | agle wednesday | coming wednesday | is wednesday
    thursday: next thursday | agle thursday | coming thursday | is thursday
    friday: next friday | agle friday | coming friday | is friday
    saturday: next saturday | agle saturday | coming saturday | is saturday
    """
)
_NOT_WANTED = _table(
    """
    cancel the order: ordered by mistake | i ordered by mistake | order by mistake
    cancel the order: galti se order ho gaya | galti se order kar diya | duplicate order
    cancel the order: double order | ordered twice | do baar order ho gaya | already bought
    cancel the order: already bought it | already bought one | no longer needed | not needed now
    cancel the order: ab zaroorat nahi | ab zaroorat nahi hai | zaroorat nahi hai | bought elsewhere
    cancel the order: गलती से ऑर्डर हो गया | अब ज़रूरत नहीं है | thappa order pannitten
    """
)
_SAME_ADDRESS = _table(
    """
    address is correct: same | same address | same hai | address same hai | address is same
    address is correct: same address only | wahi address | wahi hai | wahi pata | address wahi hai
    address is correct: pata wahi hai | no change | no change in address
    address is correct: address me koi change nahi
    address is correct: वही पता | वही है | वही एड्रेस | पता वही है | adhe address | adhe address dhan
    address is correct: அதே அட்ரஸ் | அதே முகவரி
    """
)
_BY_QUESTION: tuple[tuple[frozenset[str], dict[str, str]], ...] = (
    (frozenset({"ask_slot", "ask_day_slot"}), _PART_OF_THE_DAY),
    (frozenset({"ask_day", "ask_day_slot"}), _DAY),
    (frozenset({"open_refused", "ask_deliver_or_return"}), _NOT_WANTED),
    (
        frozenset({"open_address", "open_address_house", "open_address_landmark", "ask_address"}),
        _SAME_ADDRESS,
    ),
)

_HOURS = re.compile(
    r"(?:between |from )?(\d{1,2})(?:[:.]00)? ?(?:-|–|to|and|se|aur|से|और) ?(\d{1,2})(?:[:.]00)?"
    r"(?: (?:ke beech|ke bich|tak|ke beech me|के बीच|तक))?"
)
_DATE = re.compile(r"(\d{1,2})(?: (?:ko|tarikh|tareekh|tarikh ko|को|तारीख))?")


def in_full(text: str, question: Sequence[TemplateRef]) -> str:
    """ "3-5" as "3 se 5 baje" if we have asked for a time. Any other message as it is."""
    asked = {ref.key for ref in question}
    said = _plain(text)
    for keys, table in _BY_QUESTION:
        if said in table and not keys.isdisjoint(asked):
            return table[said]
    short = fold(text).strip(" .!")
    if "ask_slot" in asked and (hours := _HOURS.fullmatch(short)):
        first, last = (int(hour) for hour in hours.groups())
        if 1 <= first <= 12 and 1 <= last <= 12:
            return f"{first} se {last} baje"
    if "ask_day" in asked and (day := _DATE.fullmatch(short)) and 1 <= int(day[1]) <= 31:
        return f"{int(day[1])}th"
    return text
