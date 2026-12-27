""" "Only the pincode is wrong", "the rest is the same" and "there is no landmark".

Whoever says so wants to correct a part of the address and keep what the courier has. Nothing is
saved from this alone: the customer still has to confirm the new part.
"""

import re

from secondknock.contracts import AddressPart
from secondknock.understanding.words import fold


def _any(text: str) -> str:
    phrases = {" ".join(fold(phrase).split()) for phrase in text.replace("\n", "|").split("|")}
    phrases.discard("")
    return f"(?:{'|'.join(re.escape(p) for p in sorted(phrases, key=len, reverse=True))})"


_START, _END = r"(?<!\S)", r"(?!\S)"
_REST = _any(
    """rest|remaining|everything else|all else|all other details|other details|other things
    baaki|baki|bakki|बाकी|matha|mattha|matta|matra|mathadhu|mathathu|matradhu|mathadhellam
    mathathellam|meethi|meedhi|midhi|meethi ellam
    மத்த|மத்தது|மத்ததெல்லாம்|மத்ததுலாம்|மத்ததுல்லாம்|மற்ற|மற்றது|மற்றதெல்லாம்|மற்றவை|மீதி|மீதம்"""
)
_SAME = _any(
    """same|correct|right|fine|ok|okay|unchanged|as it is|as is|good|perfect|theek|thik|teek|sahi
    wahi|vahi|same to same|sem|सेम|सही|वही|वैसा ही|वैसे ही|ठीक|waisa hi|waise hi|vaisa hi|vaise hi
    adhe|athe|adhey|adhethaan|adhedhan|sari|seri|appadiye|apdiye|appadiyae|crct|crt
    அதே|அதேதான்|அதே தான்|சரி|சரிதான்|சரியா|சரியாக|சேம்|அப்படியே|கரெக்ட்|கரெக்டா"""
)
_PARTS = {
    AddressPart.PINCODE: _any(
        """pincode|pin code|pin|pin no|pin number|zip code|पिनकोड|पिन कोड|पिन
        பின்கோடு|பின் கோடு|பின்"""
    ),
    AddressPart.HOUSE: _any(
        """house number|house no|flat number|flat no|door number|door no|makaan number|makan number
        ghar ka number|ghar number|ghar ka no|veetu number|veettu number|veetu no
        मकान नंबर|घर का नंबर|घर नंबर|फ्लैट नंबर|मकान का नंबर
        வீட்டு நம்பர்|வீட்டு எண்|ஃப்ளாட் நம்பர்|பிளாட் நம்பர்|டோர் நம்பர்|கதவு எண்"""
    ),
    AddressPart.LANDMARK: _any("landmark|land mark|लैंडमार्क|லேண்ட்மார்க்|லேண்ட் மார்க்"),
}
_PART = f"(?:{'|'.join(_PARTS.values())})"
_ONLY = _any("only|just|sirf|bas|keval|सिर्फ|बस|केवल")
_WRONG = _any(
    """wrong|incorrect|mistake|change|changed|changes|update|updated|different
    galat|galath|badal|badalna|badlo|badal do|badla|badalni
    गलत|बदल|बदलना|बदलो|बदला|चेंज|अपडेट
    thappu|thappa|tappu|thapu|maathu|maathunga|maatunga|mathunga|maathanum|maathidunga
    தப்பு|தப்பா|தவறு|மாத்து|மாத்துங்க|மாத்தணும்|மாத்திடுங்க|மாற்று|மாற்றுங்க|மாற்றுங்கள்|மாற்றவும்
    மாற்றணும்|சேஞ்ச்"""
)
_NOT_CORRECT = re.compile(
    _any(
        """not correct|not right|sahi nahi|sahi nahin|theek nahi|theek nahin|thik nahi|correct nahi
        सही नहीं|ठीक नहीं|correct illa|sari illa|sariya illa|சரி இல்ல|சரி இல்லை|சரியா இல்ல
        சரியாக இல்லை|கரெக்ட் இல்ல"""
    )
)
_CORRECT_IT = _any("change|correct|fix|update")
_ADDRESS = _any("address|adress|addres|pata|एड्रेस|एड्रैस|पता|அட்ரஸ்|அட்ரெஸ்|முகவரி|street|road")
_WHOLE_ADDRESS = _any("address|adress|addres|pata|एड्रेस|एड्रैस|पता|அட்ரஸ்|அட்ரெஸ்|முகவரி")
_NOT = _any(
    """not|never|nahi|nahin|nai|nhi|isn't|isnt|no|illa|illai|illaye|नहीं|नही|नहि|இல்ல|இல்லை
    இல்லையே"""
)


def _within(words: int) -> str:
    return rf"(?:\s+\S+){{0,{words}}}?\s+"


def _whole(*patterns: str) -> re.Pattern[str]:
    return re.compile("|".join(f"{_START}(?:{pattern}){_END}" for pattern in patterns))


# "Address theek karo" asks for a change, and "right next to the temple" is a place.
_IS_NO_PRAISE = (
    r"(?!\s+(?:kar\S*|kr\S*|कर\S*|pann\S*|பண்ண\S*|it|to|next|opposite|behind|near|beside|at|side"
    r"|before|after|across|between|above|below|in)(?!\S))"
)
# "The rest of the address is fine", "baaki sab same hai", "மத்ததெல்லாம் சரி", "same pincode",
# and "the address is right, but add a landmark".
_THE_REST_IS_SAME = _whole(
    rf"{_WHOLE_ADDRESS}{_within(2)}{_SAME}{_IS_NO_PRAISE}",
    rf"same\s+{_WHOLE_ADDRESS}",
    rf"{_REST}(?!\s+house){_within(4)}{_SAME}",
    rf"{_PART}{_within(2)}{_SAME}",
    rf"same\s+{_PART}",
)
# "Pincode is right, but the house number is wrong" names only one wrong part.
_A_RIGHT_PART = _whole(rf"{_PART}(?:\s+(?!(?:{_NOT}|{_WRONG}){_END})\S+){{0,2}}?\s+{_SAME}")
_ONE_PART_IS_WRONG = _whole(
    # "Pincode galat hai", "bas pincode change karna hai", "pincode mattum thappu"
    rf"{_PART}{_within(3)}{_WRONG}",
    rf"{_WRONG}{_within(1)}{_PART}",
    # "Just correct the pincode"
    rf"{_ONLY}\s+{_CORRECT_IT}{_within(1)}{_PART}",
    # "Same address, only the pincode is 400069"
    rf"(?:{_SAME}\s+{_ADDRESS}|{_ADDRESS}{_within(1)}{_SAME}){_within(2)}{_ONLY}"
    rf"{_within(2)}{_PART}",
)
_BREAKS = re.compile(r"[,;:()\-–—]+")
_SENTENCES = re.compile(r"[.!?।\n]+")
_NO_LANDMARK = _whole(
    rf"{_NOT}{_within(1)}{_PARTS[AddressPart.LANDMARK]}",
    rf"{_PARTS[AddressPart.LANDMARK]}{_within(2)}{_NOT}",
)
_IS_NOT, _IS_WRONG, _A_PART = _whole(_NOT), _whole(_WRONG), _whole(_PART)
_WORDS_AFTER = 2


def names_the_wrong_part(text: str) -> AddressPart | None:
    """None too if they name two: "the house number and the pincode are wrong"."""
    for whole in _sentences(text):
        sentence = _A_RIGHT_PART.sub(" ", whole)
        parts = _A_PART.findall(sentence)
        if len(parts) == 1 and any(
            not _IS_NOT.search(near) for near in _with_what_follows(_ONE_PART_IS_WRONG, sentence)
        ):
            return next(part for part, names in _PARTS.items() if re.fullmatch(names, parts[0]))
    return None


def says_the_rest_is_right(text: str) -> bool:
    # "The rest is not correct" and "baaki sab sahi nahi hai" say the opposite.
    return any(
        not (_IS_NOT.search(near) or _IS_WRONG.search(near))
        for sentence in _sentences(text)
        for near in _with_what_follows(_THE_REST_IS_SAME, sentence)
    )


def has_no_landmark(text: str) -> bool:
    return any(
        not _IS_WRONG.search(near)
        for sentence in _sentences(text)
        for near in _with_what_follows(_NO_LANDMARK, sentence)
    )


def _sentences(text: str) -> list[str]:
    return [
        _NOT_CORRECT.sub("wrong", " ".join(_BREAKS.sub(" ", sentence).split()))
        for sentence in _SENTENCES.split(fold(text))
    ]


def _with_what_follows(pattern: re.Pattern[str], sentence: str) -> list[str]:
    return [
        f"{found.group()} {' '.join(sentence[found.end() :].split()[:_WORDS_AFTER])}"
        for found in pattern.finditer(sentence)
    ]
