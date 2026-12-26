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
    afternoon: lunch | lunch ke baad | lunch time me | dopahar wala
    evening: after office | after office hours | after work | office ke baad | kaam ke baad | late
    evening: late slot | last slot | office se aane ke baad | shaam wala | ऑफिस के बाद
    anytime: any | anything | anything is fine | any is fine | whole day | whole day available
    anytime: full day | full day available | all day | available all day | home all day
    anytime: i am home all day | i am available whole day | jo bhi ho | jo bhi | koi bhi
    anytime: koi bhi chalega | koi bhi time | koi sa bhi | koi bhi slot | jab aap chaho
    anytime: kuch bhi | kuch bhi chalega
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
    address is correct: same as before | same as earlier | purana wala | pehle wala
    address is correct: same | same address | same hai | address same hai | address is same
    address is correct: same address only | wahi address | wahi hai | wahi pata | address wahi hai
    address is correct: pata wahi hai | no change | no change in address
    address is correct: address me koi change nahi
    address is correct: वही पता | वही है | वही एड्रेस | पता वही है | adhe address
    address is correct: adhe address dhan
    address is correct: அதே அட்ரஸ் | அதே முகவரி
    """
)
# They want to send something else first, or to hear which address we have. We name none.
_ADDRESS_FOLLOWS = _table(
    """
    my address is wrong: maps link | map link | google map link | google maps link | location link
    my address is wrong: location bheju | location share karu | should i send location | location
    my address is wrong: abhi bhejta hu | abhi bhejti hu | bhejta hu | sending now | sending it now
    my address is wrong: which address you have | which address do you have | address kya hai
    my address is wrong: what address do you have | what address you have | what is the address
    my address is wrong: kaunsa address hai | konsa address hai | aapke paas kaunsa address hai
    """
)
# They want another day than the one we talk about, and do not say which.
_ANOTHER_TIME = _table(
    """
    not tomorrow: change | change it | change time | change the time | change day | change the day
    not tomorrow: change date | change the date | change slot | change the slot | time change
    not tomorrow: date change
    not tomorrow: time change karo | time change kar do | time change karna hai | time badal do
    not tomorrow: date change karo | date change kar do | date change karna hai | din badal do
    not tomorrow: different time | different day | another time | another day | another date
    not tomorrow: other day
    not tomorrow: other time | some other day | some other time | any other day | koi aur din
    not tomorrow: koi aur time
    not tomorrow: kisi aur din | koi dusra din | koi doosra din | doosre din | dusre din
    not tomorrow: aur kisi din
    not tomorrow: vera naal | vera time | टाइम बदल दो | दिन बदल दो | कोई और दिन | किसी और दिन
    not tomorrow: வேற நாள் | வேற டைம் | வேறு நாள்
    """
)
_NO_RETURN = _table(
    """
    wait: no need | not necessary | zaroorat nahi | jarurat nahi | koi zaroorat nahi
    no: keep it | i will keep it | ill keep it | rakhna hai | mujhe rakhna hai | rakh lunga
    no: by mistake | mistake | my mistake | said by mistake | typed by mistake | oops | wrong button
    no: galti se bola | galti se likha | galti se likh diya | galti ho gayi | गलती से लिखा
    """
)
_NOT_ONLINE = (
    "not online | no online | no online payment | online nahi | online nahi karna"
    " | online nahi karunga | online nahi karungi | online payment nahi | online payment nahi karna"
    " | online payment nahi karunga | online payment nahi karungi | i dont want to pay online"
    " | dont want to pay online | i dont want online payment | dont want online payment"
    " | i will not pay online | i wont pay online | i cant pay online | cancel online payment"
    " | cancel the online payment | online payment cancel karo | cancel payment | dont send link"
    " | dont send the link | link mat bhejo | dont want link | never mind | online venam"
    " | online vendam | ऑनलाइन नहीं | ऑनलाइन नहीं करना | ஆன்லைன் வேண்டாம்"
)
_NO_LINK = _table(
    """
    talk to agent: link nahi aaya | link nahi mila | link abhi tak nahi aaya | no link
    talk to agent: link not received | link not working | link nahi chal raha
    talk to agent: link not yet received
    talk to agent: i didnt get the link | didnt get link | did not get the link | link didnt come
    talk to agent: link varala | link vandhu illa | लिंक नहीं आया | लिंक नहीं मिला | லிங்க் வரல
    """
)
_HOW_TO_PAY = _table(
    """
    upi id?: how | how to pay | how do i pay | how will i pay | how can i pay | is it safe
    upi id?: kaise | kaise karu | kaise karna hai | kaise pay karu | kaise pay karna hai
    upi id?: eppadi | eppadi pay pannanum | कैसे | कैसे करना है | எப்படி
    """
)
# The first and the second thing that the question offers.
_DELIVER_OR_RETURN = _table(
    """
    deliver it: 1 | first | first one | 1st | 1st one | option 1 | pehla | pehla wala | पहला
    return it: 2 | second | second one | 2nd | 2nd one | option 2 | dusra | doosra | dusra wala
    return it: दूसरा | wapas | vapas | wapas lo | wapas le lo | वापस
    """
)
_ONLINE_OR_CASH = _table(
    """
    pay online: 1 | first | first one | 1st | 1st one | option 1 | pehla | pehla wala | पहला
    cash: 2 | second | second one | 2nd | 2nd one | option 2 | dusra | doosra | dusra wala
    cash: दूसरा
    """
)
_FOR_THE_ADDRESS = frozenset(
    {"open_address", "open_address_house", "open_address_landmark", "ask_address"}
)
_BY_QUESTION: tuple[tuple[frozenset[str], dict[str, str]], ...] = (
    (frozenset({"ask_slot", "ask_day_slot"}), _PART_OF_THE_DAY),
    (frozenset({"ask_day", "ask_day_slot"}), _DAY),
    (frozenset({"open_refused", "ask_deliver_or_return"}), _NOT_WANTED),
    (frozenset({"open_refused", "ask_deliver_or_return"}), _DELIVER_OR_RETURN),
    (frozenset({"open_cod", "ask_payment_or_day"}), _ONLINE_OR_CASH),
    (frozenset({"open_cod", "ask_payment_or_day"}), _table(f"cash: {_NOT_ONLINE}")),
    (frozenset({"detail_prepaid"}), _table(f"no: {_NOT_ONLINE}")),
    (_FOR_THE_ADDRESS, _SAME_ADDRESS),
    (_FOR_THE_ADDRESS, _ADDRESS_FOLLOWS),
    (
        frozenset({"detail_reattempt", "ask_slot", "done_reattempt", "already_booked"}),
        _ANOTHER_TIME,
    ),
    (frozenset({"detail_return", "done_return", "return_already_sent"}), _NO_RETURN),
    (frozenset({"detail_prepaid", "done_prepaid"}), _HOW_TO_PAY),
    (frozenset({"done_prepaid"}), _NO_LINK),
)

# "Cancel" and "I don't want it" ask for a return. "Cancel the return" and "I don't want to
# return it" take it back, and there the same words must never count as a yes.
_CANCEL = r"(?:cancel|cancle|cansel|cancell?ed|stop|कैंसिल|कैंसल|केंसल|கேன்சல்)"
_RETURN = r"(?:return|returns|returning|रिटर्न|ரிட்டர்ன்|ரிட்டன்)"
_DO = (
    r"(?: (?:karo|kar do|kardo|krdo|kr do|kar dijiye|kar dena|karna hai|karna|karwa do|pannunga"
    r"|pannidunga|करो|कर दो|कर दीजिए|करना है|பண்ணுங்க|பண்ணிடுங்க))?"
)
_NO_MORE_RETURN = re.compile(
    r"(?<!\w)(?:"
    rf"(?<!dont )(?<!don't )(?<!don’t )(?<!not ){_CANCEL}(?: (?:the|this|that|my|your))? {_RETURN}"
    rf"(?: (?:request|order|process))?{_DO}(?! (?:it|the|my|this))"
    rf"|{_RETURN}(?: (?:request|order|process|ko|ka|wala|ah|को|ஐ))* {_CANCEL}{_DO}"
    r"(?! (?:mat|nahi|nahin|nhi|na|मत|नहीं))"
    r"|(?:don['’]?t|do not|didn['’]?t|did not|never) (?:want|need|wish|wanna|ask|asked|say|said)"
    r"(?:(?: (?:to|for|a|the|any|you))* (?:return|returning|send (?:it )?back)"
    r"|(?: (?:it|this|that|to|be))+ (?:returned|sent back))(?: (?:it|this))?"
    r"|(?:return|ரிட்டர்ன்|ரிட்டன்) (?:ah )?(?:venam|vendam|vendaam|venda|pannadhinga|pannathinga"
    r"|pannadheenga|pannatheenga|வேண்டாம்|வேணாம்|பண்ணாதீங்க|பண்ண வேண்டாம்)"
    r")(?!\w)",
    re.IGNORECASE,
)

_HOURS = re.compile(
    r"(?:between |from )?(\d{1,2})(?:[:.]00)? ?(?:-|–|to|and|se|aur|से|और) ?(\d{1,2})(?:[:.]00)?"
    r"(?: (?:ke beech|ke bich|tak|ke beech me|के बीच|तक))?"
)
# From four on: "2" could also be the second part of the day.
_HOUR = re.compile(r"[4-9]|1[0-2]")
_DATE = re.compile(r"(\d{1,2})(?: (?:ko|tarikh|tareekh|tarikh ko|को|तारीख))?")


def in_full(text: str, question: Sequence[TemplateRef]) -> str:
    """ "3-5" as "3 se 5 baje" if we have asked for a time.

    "Cancel the return" means the same after every question. Any other message stays as it is.
    """
    text = _NO_MORE_RETURN.sub("return mat karo", text)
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
    if "ask_slot" in asked and _HOUR.fullmatch(short):
        return f"{short} baje"
    if "ask_day" in asked and (day := _DATE.fullmatch(short)) and 1 <= int(day[1]) <= 31:
        return f"{int(day[1])}th"
    return text
