"""Is the yes in a message a plain yes?

A yes books a delivery, so it counts only if nothing beside it limits, delays, questions or
contradicts it. The list below holds what is known to be harmless. Every other word turns
the yes into "please ask me again", even if we have never seen that word before.
"""

import re
import unicodedata
from itertools import pairwise

from secondknock.understanding.optout import asks_to_stop, is_opt_out
from secondknock.understanding.words import (
    fold,
    folded_set,
    is_time_word,
    meaning_of,
    split_words,
    typed_sentences,
)

# --- what is harmless beside a yes ----------------------------------------------------


def _phrases(text: str) -> frozenset[tuple[str, ...]]:
    """One phrase between two bars or on a line of its own."""
    lines = text.strip().replace("\n", "|").split("|")
    return frozenset(tuple(split_words(fold(phrase))) for phrase in lines)


_YES_MEANINGS = folded_set("yes correct sure fine good")
# These count as "fine" elsewhere, but beside a yes they are a wish or a limit.
_NOT_HARMLESS = folded_set("work better best possible preferable sariya சரியா")
POLITE = folded_set(
    """please pls plz plss kindly sir madam maam mam bro dear thanks thank thx thankyou ty bye
    you hi hello hey ji jee bhai bhaiya bhaiyya yaar kripya shukriya dhanyavad dhanyawad
    dhanyavaad dhanyawaad namaste जी भाई भैया यार कृपया धन्यवाद शुक्रिया नमस्ते सर मैडम प्लीज
    anna akka nandri vanakkam ayya amma அண்ணா அக்கா நன்றி வணக்கம் சார் ஐயா அம்மா ப்ளீஸ்"""
)
SMALL = folded_set(
    """in on at ko को में mein la
    the my it its this that thats is are for me very so much all everything details also and
    parcel package order delivery address correctly
    hai hain h he ho hi to toh bhi ye yeh yahi wahi woh sab bilkul pakka zaroor zarur jarur
    mera meri
    है हैं ही भी तो यह ये यही वही वो सब पक्का जरूर मेरा मेरी पार्सल पता एड्रेस ऑर्डर pata saman
    thaan than irukku iruku idhu ithu ellam mugavari தான் இருக்கு இருக்கிறது இது எல்லாம் பார்சல்
    முகவரி ஆர்டர்"""
)
# Used by `agreement.py` too, like SMALL.
KNOWN_PHRASES = _phrases(
    """
    go ahead|please do|do it|do that|book it|book that|confirm it|please confirm|please book
    i confirm|i agree|you can|you may|you can come|of course|sounds good|looks good|no problem
    no problems|no issue|no issues|no worries|100 percent|send it|bring it|deliver it|come
    please come|for the help|for your help|same|same address
    send|deliver|bring|you can deliver|you can send
    i want it|i need it|i want the parcel
    i will be home|i will be at home|i will be there|i will be available|i am home|i am at home
    i am available|will be home|will be at home|will be there|will be available|ill be home
    ill be there|ill be at home|ill be available|im home|im at home|im available
    cash ready|cash is ready|i have cash|i have the cash|i will pay cash|will pay cash|cash
    kar do|kar de|kar dena|kar dijiye|kardo|kardena|kar dijiyega|kijiye|book kar do|book karo
    confirm karo|bhej do|bhej dena|bhej dijiye|bhejo|bhejdo|bhijwa do|bhijwa dijiye|le aao|le aana
    aa jao|aa jana|aa jaiye|aajao|aajana|aao|aaiye|deliver karo|deliver kar do|deliver kar dena
    ghar pe hoon|ghar par hoon|ghar pe hu|ghar par hu|main ghar pe hoon|main ghar par hoon
    main ghar pe rahunga|main ghar par rahunga|main ghar pe rahungi|main ghar par rahungi
    ghar pe rahunga|ghar par rahunga|ghar pe rahungi|ghar par rahungi|ghar pe milunga
    main milunga|main milungi|milunga|milungi|cash ready hai|cash taiyar hai|cash de dunga
    cash ready rakhunga|cash ready rakhungi
    koi baat nahi|koi dikkat nahi|koi problem nahi|koi issue nahi|mujhe chahiye|chahiye
    कर दो|कर देना|कर दीजिए|कर दीजिये|कीजिए|भेज दो|भेज देना|भेज दीजिए|भेजो|आ जाओ|आ जाना|आ जाइए|ले आओ
    बुक कर दो|कन्फर्म कर दो|मैं घर पर हूं|मैं घर पे हूं|घर पर हूं|मैं घर पर रहूंगा|मैं घर पर रहूंगी
    घर पर रहूंगा|घर पर रहूंगी|कैश तैयार है|कोई बात नहीं|कोई दिक्कत नहीं|मुझे चाहिए|चाहिए
    pannunga|pannidunga|anuppunga|anuppidunga|vaanga|vanga|kondu vaanga|seiyunga|seiyungal
    book pannunga|confirm pannunga|sariya irukku|sariya iruku|sariyaa irukku|veetla iruppen
    naan veetla iruppen|veetla iruken|naan veetla iruken|problem illa|venum|enakku venum
    பண்ணுங்க|பண்ணுங்கள்|செய்யுங்க|செய்யுங்கள்|அனுப்புங்க|அனுப்புங்கள்|வாங்க|வாருங்கள்|கொண்டு வாங்க
    கொண்டு வாருங்கள்|சரியா இருக்கு|சரியாக இருக்கிறது|சரியாக உள்ளது|வீட்டில் இருப்பேன்|வேண்டும்
    நான் வீட்டில் இருப்பேன்|வீட்டில் இருக்கிறேன்|நான் வீட்டில் இருக்கிறேன்
    பிரச்சனை இல்லை
    """
)
_LONGEST_PHRASE = max(map(len, KNOWN_PHRASES))
# "Is it correct" is a question, also without a question mark.
_ASKS = folded_set("is are am can could will would shall should may do does did has have was were")
# "Book it already 😤" is in a hurry. A picture of doubt or anger, such as 🙄, is not here.
_HARMLESS_SIGNS = frozenset(
    "👍👌✅🆗🙏🙂😊😀😃😄☺❤✔✓👏🤝💯🏻🏼🏽🏾🏿"
    "😁😅😇🤗🥳🥰😍😌😎🤩😉😤🙌🙋🙆✌👋💪🤞✨🎉🎁🌟⭐💖💙💚💛💜🧡"
    "🏠🏡📦🚚🛵🚀📱📞💵💰💳📍🗓📅⏰🕐🌅🌄🌇🌆🌙🌞☀"
)

# "Ji" is a yes as the first word. After another one it is a courtesy: "hello ji", "Sharma ji ka
# parcel". Beside a real yes nothing is lost: "haan ji" is still a "haan".
_POLITE_JI = re.compile(r"(?<=\S)([\s,.!।]+)(?:ji|jee|jii|जी)(?![\w\u0900-\u0963])")


def without_a_polite_ji(text: str) -> str:
    return _POLITE_JI.sub(r"\1", fold(text))


# After we asked "shall we send it back?", "yes, cancel it" says the same thing twice.
_RETURNING = folded_set("cancel return back send dena")
_RETURNING_PHRASES = _phrases(
    """
    i dont want it|dont want it|i dont want the parcel|i do not want it|send it back|take it back
    nahi chahiye|mujhe nahi chahiye|le jao|le jaiye|wapas le jao|wapas bhej do|wapas kar do
    radd kar do
    नहीं चाहिए|मुझे नहीं चाहिए|ले जाओ|वापस ले जाओ|वापस भेज दो|रद्द कर दो
    venam|vendam|enakku venam|enakku vendam|thiruppi anuppunga|வேண்டாம்|வேணாம்|எனக்கு வேண்டாம்
    திருப்பி அனுப்புங்க|திருப்பி அனுப்புங்கள்|ரத்து செய்யுங்கள்
    """
)
_PAYING = folded_set("online upi link pay prepaid")
_PAYING_SMALL = folded_set("se से by with via will i kar dunga dungi karunga karungi karna de")


_I_SEE = folded_set("accha acha achha achchha अच्छा")
_BESIDE_I_SEE = folded_set("ji sir bhai जी सर भाई")


# People leave out the question mark. "Sure" is a yes, and this is a doubt.
_DOUBTS_US = re.compile(r"(?<!\w)(?:are|r) (?:you|u) (?:really )?sure(?!\w)")


def doubts_us(text: str) -> bool:
    """True for "ok, are you sure"."""
    return bool(_DOUBTS_US.search(fold(text)))


def only_sees(text: str) -> bool:
    """True for "accha", which is "I see". "Accha, theek hai" agrees."""
    words = set(split_words(fold(text)))
    return not words.isdisjoint(_I_SEE) and words <= _I_SEE | _BESIDE_I_SEE


def is_plain_yes(text: str, *, has_time: bool, returns: bool, pays_online: bool) -> bool:
    """`text` holds a yes. True if everything else in it is harmless.

    The three flags say what else was understood in the message. The decision compares those
    details with what we asked, so here they are no doubt.
    """
    if doubts_us(text) or has_doubtful_sign(text) or only_sees(text):
        return False
    if not _but_is_answered(text, has_time):
        return False
    for part in typed_sentences(text):
        if asks_to_stop(part):
            continue
        if part.question or _asks(part.words) or only_if(part.words):
            return False
        if not _is_covered(part.words, returns, pays_online):
            return False
    return True


def has_doubtful_sign(text: str) -> bool:
    return any(
        unicodedata.category(char) == "So" and char not in _HARMLESS_SIGNS for char in fold(text)
    )


def _but_is_answered(text: str, has_time: bool) -> bool:
    """True for "yes but in the evening", which names the change. False for "yes but".

    "Yes but stop messaging me" limits nothing either: it is a yes and a STOP.
    """
    words = split_words(fold(text))
    buts = [i for i, word in enumerate(words) if meaning_of(word) in ("but", "else")]
    if not buts:
        return True
    after = " ".join(words[buts[-1] + 1 :])
    return bool(after) and (has_time or is_opt_out(after))


_THEN = ("to", "toh", "तो")
# Verbs after which "to" means "then": "rahunga to", "hu to", "hoga to".
_VERB_ENDINGS = tuple(
    folded_set(
        """unga ungi enge engi ega egi oga ogi hu hun hoon ho hai hain hua
        ूंगा ूंगी ेंगे ेंगी ेगा ेगी ोगा ोगी हूं हो है हैं हुआ"""
    )
)


def only_if(words: tuple[str, ...]) -> bool:
    """True for "ghar pe rahunga to bhej do": send it only if I am at home.

    "Haan to" and "ye to sahi hai" set no condition, because no verb stands before the "to".
    """
    return any(word in _THEN and before.endswith(_VERB_ENDINGS) for before, word in pairwise(words))


def _asks(words: tuple[str, ...]) -> bool:
    return words[0] in _ASKS and _phrase_at(words, 0, KNOWN_PHRASES) < 2


def _phrase_at(words: tuple[str, ...], i: int, phrases: frozenset[tuple[str, ...]]) -> int:
    """Return how many words the longest known phrase at `i` has, or 0."""
    for size in range(min(_LONGEST_PHRASE, len(words) - i), 0, -1):
        if words[i : i + size] in phrases:
            return size
    return 0


def _is_covered(words: tuple[str, ...], returns: bool, pays_online: bool) -> bool:
    phrases = KNOWN_PHRASES | _RETURNING_PHRASES if returns else KNOWN_PHRASES
    i = 0
    while i < len(words):
        size = _phrase_at(words, i, phrases)
        if size == 0:
            if not _is_harmless(words[i], returns, pays_online):
                return False
            size = 1
        i += size
    return True


def _is_harmless(word: str, returns: bool, pays_online: bool) -> bool:
    if word in POLITE | SMALL:
        return True
    meaning = meaning_of(word) or ""
    if meaning in _YES_MEANINGS:
        return word not in _NOT_HARMLESS
    if is_time_word(word) or is_time_word(meaning):
        # "Yes, after 6" is a narrower wish than the evening slot, so it is asked again.
        return not meaning.startswith("hour_")
    if returns and meaning in _RETURNING:
        return True
    return pays_online and (meaning in _PAYING or word in _PAYING_SMALL)


# --- a yes that is one only as the whole message --------------------------------------

_SHORT_YES = _phrases(
    """
    y|ya|yaa|i agree|agree|of course
    go ahead|do it|do that|please do|book it|book that|kar do|kar de|kardo|kar dena|kardena
    kar dijiye|kar dijiyega|kijiye|book kar do|book karo|haan kar do
    जी|कर दो|कर देना|कर दीजिए|कर दीजिये|कीजिए|बुक कर दो
    pannunga|pannidunga|seiyunga|seiyungal|book pannunga|apdiye pannunga|ama pannunga
    பண்ணுங்க|பண்ணுங்கள்|பண்ணிடுங்க|செய்யுங்க|செய்யுங்கள்|செய்யவும்
    அப்படியே பண்ணுங்க
    புக் பண்ணுங்க
    """
)
JI = folded_set("ji jee जी")
_BESIDE_SHORT_YES = folded_set(
    "please pls plz sir madam bro bhai bhaiya yaar thanks भाई सर anna akka அண்ணா சார்"
)


def is_short_yes(text: str) -> bool:
    """True for "ji", "y" or "go ahead". Inside a longer message they mean something else."""
    parts = typed_sentences(text)
    if not parts or any(part.question for part in parts) or has_doubtful_sign(text):
        return False
    words = tuple(word for part in parts for word in part.words)
    if words[0] in JI and set(words) <= JI | _BESIDE_SHORT_YES:
        return True
    return words in _SHORT_YES or (
        tuple(word for word in words if word not in _BESIDE_SHORT_YES | JI) in _SHORT_YES
    )
