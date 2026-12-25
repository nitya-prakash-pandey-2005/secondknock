"""Small repairs of a message before the rules look for a wish in it.

Mostly a comma between the wish and the reason why the customer missed the parcel. "Tomorrow
evening I was at a wedding" has no comma, and its "was" would turn the wish into a story about
the past. "I was at work can you come tomorrow" has the same problem the other way round.

This only helps to find a wish, which is shown to the customer before anything is booked. The
strict look for a yes never sees these repairs.
"""

import re

# --- pictures -------------------------------------------------------------------------

_EMOJI = re.compile("[\u2600-\u26ff\u2700-\u2704\u2706-\u274b\u2753-\u27bf\U0001f300-\U0001faff]+")
# These are answers, see `words.py`.
_ANSWERS = re.compile("[👍👎👌✅❌🆗]")

# --- English --------------------------------------------------------------------------

_DAY = r"(?:tom+or+ow|tmrw|tmrow|tmr|2moro|day after)"
_PART = r"(?:morning|afternoon|evening|noon|night|eve|\d ?[ap]m)"
_ASKING = r"(?:deliver\w*|redeliver\w*|send|bring|come|need|want|book|reschedule|please|pls|plz)"
_THING = (
    r"(?:door ?bell|calling bell|bell|phone|mobile|cell|intercom|lift|elevator|power|current"
    r"|network)"
)
_WHY = r"(?:sorry|as|because|since|coz|cuz|cos|bcoz|bcz|bcos|actually)"
_WHO = r"(?:i|we|he|she|they|my (?:\w+ )?\w+|the \w+|nobody|no one|everyone|all)"
# "Monday evening I was home, nobody came" is a story from the first word on.
_WAITED = r"(?:at home|home|waiting|there|available|free|inside|in the house|told|expecting)"

_EXCUSE = re.compile(
    rf" (?=(?:{_WHY} )?(?:{_WHO} )?(?:was|were|wasnt|werent|had been|had gone|had to|got stuck"
    rf"|got busy|missed|couldnt|didnt hear) (?!{_WAITED}(?!\w))"
    rf"|(?:{_WHY} )?(?:(?:my|the|our) )?{_THING} (?:(?:was|is|got|isnt|wasnt|not) )?"
    r"(?:not|working|ringing|off|switched|dead|silent|on silent|broken|out|discharged)(?!\w))"
)
_ASKS_FOR_A_DAY = re.compile(rf"(?<!\w)(?:{_DAY}|{_PART}|{_ASKING})(?!\w)")

_WISH = re.compile(
    r"(?<!day after) (?=(?:(?:but|so) )?(?:(?:(?:i|we) )?(?:still|do|really) (?:want|need)"
    r"|(?:can|could|will|would) (?:u|you|ya)"
    r"|(?:please|pls|plz|kindly) (?:deliver|redeliver|send|bring|come|book|reschedule|try)"
    r"|(?:(?:i|we) )?(?:want|need) (?:a |the |my )?(?:delivery|redelivery|parcel|package|order)"
    rf"|(?:deliver|redeliver|send it|bring it) |{_DAY} (?:{_PART}|at|in|please|pls)))"
)
_TOLD_BEFORE = re.compile(
    rf"(?<!\w)(?:(?:was|were|wasnt|werent|missed) (?!told)|never (?:refused|said|rejected)"
    rf"|didnt (?:refuse|reject|get)|dont want (?:that|it|this) (?:any ?more|now|then)"
    rf"|{_THING} (?:\w+ )?(?:not|off|dead|silent|broken))"
)

# "Can you send it tomorrow afternoon, I am busy in the morning". Without a time of its own, as in
# "send it tomorrow I am busy", nobody can say which half the day belongs to.
_BUSY_THEN = re.compile(
    rf" (?=(?:{_WHY} )?(?:i|we) (?:am|are|will be|have|got|cant|wont) (?:\w+ ){{1,5}}{_PART}(?!\w))"
)
_ASKED_FOR_THIS_PART = re.compile(rf"(?<!\w){_ASKING}(?!\w).* {_PART}$")
# "Please do it in the afternoon, can you not do the morning?"
_NOT_THEN = re.compile(
    r"(?<=[ ](?:do|दो)) (?=(?:subah|dopahar|shaam|raat|सुबह|दोपहर|शाम|रात) (?:ko |mein |me |को |में )?"
    r"(?:nahi|nahin|nai|mat|नहीं|मत)(?: |$))"
)

# "I will never order from you again" is anger. "I never ordered this" is something else.
_NEVER_AGAIN = re.compile(
    r"(?:(?:i|we) )?(?:(?:will|would|am|shall) )?never (?:going to )?(?:order|buy|shop)(?:ing)?"
    r" (?:\w+ ){0,4}again(?!\w)"
)
_SENT_BACK = re.compile(r"(want|need|get|have) (?:it|this|that|the parcel|my order) sent back")

# --- Hindi and Tamil ------------------------------------------------------------------

_LETTER = r"\w\u0900-\u097f\u0b80-\u0bff"
_START, _END = rf"(?<![{_LETTER}])", rf"(?![{_LETTER}])"

# "Kar do na" is "please do". A "na" that forbids stands before the verb.
_PLEASE = re.compile(
    rf"{_START}(do|karo|bhejo|jao|aao|lao|lo|dijiye|kijiye|dena|aana|lena|karna"
    rf"|दो|करो|भेजो|जाओ|आओ|लाओ|लो|दीजिए|कीजिए|देना|आना) (?:na|ना){_END}"
)
# "Seller ko wapas bhej do": the word between "wapas" and "bhej" hides the return.
_SELLER = (
    r"(?:seller|sellar|selar|sender|company|kampani|dukaan|dukan|shop|unhe|unko|unhi|usko|supplier"
    r"|सेलर|सेलर्स|सेंडर|कंपनी|विक्रेता|दुकान|दुकानदार|उन्हें|उनको)"
)
_BACK_TO_SELLER = re.compile(
    rf"{_START}(wapas|vapas|wapis|vapis|waapas|वापस|वापिस) {_SELLER} (?:ko |को |ke paas |के पास )?"
    rf"(?=(?:bhej|return|kar|de|भेज|रिटर्न|कर|दे){_END})"
    rf"|{_START}{_SELLER} (?:ko |को |ke paas |के पास )"
    rf"(?=(?:wapas|vapas|wapis|vapis|waapas|वापस|वापिस|return|रिटर्न){_END})"
)
# "Phone pe baat karo" is a talk on the phone. PhonePe is an app that pays.
_ON_THE_PHONE = re.compile(
    rf"{_START}(phone|fone|fon) (?:pe|pay) (?=(?:baat|bat|bol|bata|call|ring|ghanti|busy|contact"
    r"|hoon|hun|hu|tha|thi|thoda|milna|mil jao)\w*)"
)
_HINDI_WANTED = re.compile(
    rf"{_START}(karwana|karvana|karana|mangwana|lena|करवाना|कराना|मंगवाना|लेना) (?:tha|था){_END}"
)
_HINDI_ASKED = re.compile(
    r"(?:chahiye|chaiye|chahie|bhej|bhejo|de do|dedo|kar do|kardo|karo|la do|le aao|aa jao|aana"
    r"|karwana|aa jaye"
    r"|चाहिए|चाहिये|भेज|भेजो|दे दो|कर दो|करो|ला दो|ले आओ|आ जाओ|आना|डिलीवर|करवाना|आ जाए)"
)
_HINDI_WHY = r"(?:(?:kyunki|kyuki|क्योंकि|sorry|sry) )?"
_HINDI_EXCUSE = re.compile(
    rf" (?={_HINDI_WHY}(?:(?:mera|mere|hamara|मेरा|मेरे|हमारा) )?"
    r"(?:phone|fone|fon|mobile|ghanti|doorbell|bell|network|फोन|मोबाइल|घंटी|डोरबेल|बेल|नेटवर्क)"
    r" (?:\S+ ){0,3}(?:tha|thi|the|gaya|gayi|hai|था|थी|थे|गया|गई|है)(?:$|[ ,.])"
    rf"|{_HINDI_WHY}(?:main|mai|mein|hum|मैं|मै|हम|बच्चों) (?:\S+ ){{0,6}}"
    r"(?:tha|thi|the|gaya|gayi|था|थी|थे|गया|गई|गयी)(?:$|[ ,.]))"
)
# "They told nobody that it came, now deliver it on Wednesday"
_HINDI_NOW = re.compile(r" (?=(?:ab|अब) (?:ise|isko|ye|yeh|main|mujhe|इसे|इसको|ये|यह|मुझे) )")
_HINDI_PAST = re.compile(rf"{_START}(?:tha|thi|the|aaya|kiya|था|थी|थे|आया|किया|नहीं){_END}")

# "No, no return": the first "no" does not belong to the return.
_TAMIL_NO_RETURN = re.compile(
    rf"{_START}(வேணாம்|வேண்டாம்) (?=(?:ரிட்டர்ன்|கேன்சல்|திருப்பி)[{_LETTER}]* (?:அனுப்ப |பண்ண )?"
    r"(?:வேணாம்|வேண்டாம்|பண்ணாதீங்க|அனுப்பாதீங்க))"
)
_TAMIL_ASKED = re.compile(
    r"(?:கிழமை|திங்கள்|செவ்வாய்|புதன்|வியாழன்|வெள்ளி|சனி|நாளை|காலை|மதிய|சாய|மாலை|இன்னை|வேணும்"
    r"|அனுப்ப|குடுங்க|வாங்க)"
)
_TAMIL_EXCUSE = re.compile(
    rf" (?=(?:(?:கதவு|டோர்|வீட்டு|என்|என்னோட) ?)?(?:பெல்|காலிங்பெல்|போன்|ஃபோன்|மொபைல்|லிஃப்ட்){_END})"
)
_TAMIL_RANGE = re.compile(
    r"(\d{1,2}) ?(?:மணிக்கும்|மணியிலிருந்து|மணிலிருந்து|மணில இருந்து|லிருந்து|ல இருந்து)"
    r" (\d{1,2}) ?(?:மணிக்கும்|மணிக்குள்ள|மணிக்குள்|க்குள்ள|க்குள்|மணி வரை|வரைக்கும்|வரை)"
    r"(?: (?:நடுவுல|இடையில|உள்ள))?"
)


def talk_on_the_phone(folded: str) -> str:
    return _ON_THE_PHONE.sub(r"\1 par ", folded)


def plainer(folded: str) -> str:
    folded = _EMOJI.sub(lambda match: match[0] if _ANSWERS.search(match[0]) else " , ", folded)
    folded = _NEVER_AGAIN.sub(" , ", folded)
    folded = _SENT_BACK.sub("send it back", folded)
    folded = _PLEASE.sub(r"\1", folded)
    folded = _BACK_TO_SELLER.sub(lambda match: f"{match[1]} " if match[1] else "", folded)
    folded = talk_on_the_phone(folded)
    folded = _HINDI_WANTED.sub(r"\1 ,", folded)
    folded = _TAMIL_NO_RETURN.sub(r"\1 , ", folded)
    folded = _TAMIL_RANGE.sub(r"\1 to \2 மணி", folded)
    folded = _cut(_BUSY_THEN, _ASKED_FOR_THIS_PART, folded)
    folded = _NOT_THEN.sub(" , ", folded)
    folded = _cut(_WISH, _TOLD_BEFORE, folded)
    folded = _cut(_EXCUSE, _ASKS_FOR_A_DAY, folded)
    folded = _cut(_HINDI_NOW, _HINDI_PAST, folded)
    folded = _cut(_TAMIL_EXCUSE, _TAMIL_ASKED, folded)
    return _cut(_HINDI_EXCUSE, _HINDI_ASKED, folded)


def _cut(where: re.Pattern[str], after: re.Pattern[str], folded: str) -> str:
    """Put a comma at each `where` if this part of the sentence has an `after` before it."""

    def comma(match: re.Match[str]) -> str:
        part = re.split(r"[.,!?;\n।]", match.string[: match.start()])[-1]
        return " , " if after.search(part) else match[0]

    return where.sub(comma, folded)
