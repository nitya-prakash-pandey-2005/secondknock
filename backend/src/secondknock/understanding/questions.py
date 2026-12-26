"""Find an ordinary question that we can answer with a fixed, true sentence.

A question is found only if every word around it is known to belong to it. "Who are you?" is
one of ours, but "who placed this order?" is not, and then a person or the LLM must read it.
"""

import re
from dataclasses import dataclass

from secondknock.contracts import Question
from secondknock.understanding.words import (
    Typed,
    fold,
    folded_set,
    meaning_of,
    split_words,
    typed_sentences,
)
from secondknock.understanding.yes import JI, POLITE

# --- word lists -----------------------------------------------------------------------

_YES = folded_set("yes fine correct")
# Small words that may stand in any question.
_SMALL = folded_set(
    """is are was the a an my our your this that it its do does did i me we you u to for of on
    in at by with will would can could should have has be now abhi tell know want just also there
    kya hai hain h ho hu hun he hi to toh bhi na ye yeh yah woh wo vo ka ki ke ko se mera meri
    mere mujhe hum tum tumhara aap aapka batao bataiye bata do dijiye ab
    तुम है हैं हो ही भी तो यह ये वह वो का की के को से मेरा मेरी मेरे मुझे हम आप अब क्या बताओ बताइए
    बता दो दीजिए
    enakku ennoda en idhu ithu adhu indha andha oru sollunga irukku iruku ku la um neenga
    எனக்கு என் என்னோட இது அது இந்த அந்த ஒரு சொல்லுங்க சொல்லுங்கள் இருக்கு இருக்கிறது நீங்க
    நீங்கள்"""
)
# Every word for parcel, order or delivery, in every language, is read as "parcel".
_PARCEL = folded_set("parcel")
_WHAT = folded_set(
    """what whats which kya kaunsa konsa kaunsi konsi kaunse konse kis kaun enna entha
    क्या कौनसा कौनसी कौनसे किस कौन என்ன எந்த"""
)
_WHO = folded_set("who whos kaun kon yaaru yaru कौन யார் யாரு")
_TALKING = folded_set(
    """speaking messaging texting calling from here am bol bolo bola raha rahe rahi pesuringa
    बोल रहा रहे रही பேசுறீங்க"""
)
_MACHINE = folded_set("scam fraud fake bot robot real genuine human ai machine person computer")
_THIS_ONE = folded_set("you u this it aap ye yeh yah neenga idhu आप यह ये நீங்க இது scam fraud bot")
_COMPANY = folded_set("company name naam kampani peyar नाम कंपनी பெயர்")
_SELLER = folded_set(
    """seller brand company shop store website dukan dukaan kadai kampani
    सेलर विक्रेता ब्रांड कंपनी दुकान वेबसाइट செல்லர் விற்பனையாளர் பிராண்ட் கம்பெனி கடை நிறுவனம்"""
)
_WHO_SENT = _WHO | folded_set("kisne किसने yaaru")
_WHOSE = folded_set("whose kiska kiski किसका किसकी yaaroda யாரோட")
_SENT = folded_set(
    """from sent sending sender bheja bheji bheje bhejne भेजा भेजी भेजे भेजने
    anuppinaanga anuppinanga anupinanga anuppunanga anuppichanga anuppinadhu
    அனுப்பினாங்க அனுப்பியது அனுப்பினது அனுப்பினார்கள்"""
)
_WHERE = folded_set("where kahan kaha kidhar कहां कहाँ enga engey எங்க எங்கே எங்கிருந்து engirundhu")
_OUT_OF = folded_set("from se से irundhu irundu erundhu இருந்து எங்கிருந்து engirundhu")
_CAME = folded_set("came coming aaya aayi aya ayi आया आई vandhuchu vandhirukku வந்துச்சு வந்திருக்கு")
_DAY = folded_set("today tomorrow aaj kal आज कल inniku naalaikku இன்னைக்கு நாளைக்கு நாளை")
_WHEN = folded_set(
    """when kab कब eppo eppodhu eppoludhu எப்போ எப்போது எப்பொழுது
    where kahan kaha kidhar कहां enga engey எங்கே எங்க"""
)
_COMING = folded_set(
    """come coming arrive arriving reach reached deliver delivered delivering bring get getting
    receive aayega aayegi ayega aaega aayenge aaoge aa aane aana raha rahi milega milegi
    pahunchega pahuchega
    आएगा आएगी आयेगा आएंगे आ आने आना रहा रही मिलेगा मिलेगी पहुंचेगा
    varum varuvanga varuvaanga varuvar varuveenga varuvinga kidaikkum varudhu
    வரும் வருவாங்க வருவார்கள் வருவீங்க வருவார் கிடைக்கும் வருது"""
)
_PEOPLE = folded_set(
    """he she they driver boy guy agent man person executive fellow someone anyone
    anybody partner koi wale wala
    वाला वाले कोई ड्राइवर avar avanga yaaravadhu அவர் அவங்க யாராவது டிரைவர்"""
)
_CALL = folded_set("call calls phone ring कॉल फोन கால் போன்")
_KAREGA = folded_set("karega karegi karenge karoge करेगा करेंगे करोगे")
_WILL_CALL = _KAREGA | folded_set(
    """will can could would aayega आएगा pannuvaara pannuvara pannuvangala pannuvaangala
    pannuveengala varuma பண்ணுவாரா பண்ணுவாங்களா பண்ணுவீங்களா வருமா"""
)
_BEFORE = folded_set("before pehle pahle phle पहले munnadi munnaadi முன் முன்னாடி")
# "Call karke aana" and "call when you reach" ask for the same call.
_ON_THE_WAY = _BEFORE | folded_set("karke करके when once")
_CALL_BESIDE = (
    _PEOPLE
    | _COMING
    | _BEFORE
    | _PARCEL
    | _DAY
    | folded_set(
        """karke karna karo kar kare dena once first ek baar when kab what time pannunga panni
        pannitu vara करके करना करो कर देना एक बार कब பண்ணுங்க பண்ணிட்டு வர"""
    )
)
_HOURS = folded_set(
    """time timing timings baje bje samay waqt slot slots बजे समय टाइम वक्त mani manikku neram
    மணிக்கு மணி நேரம் டைம்"""
)
_WHICH_HOUR = _WHAT | folded_set("exact exactly kitne कितने ethanai ethana எத்தனை")
_HOUR_BESIDE = (
    _COMING
    | _PEOPLE
    | _PARCEL
    | _DAY
    | folded_set("exact exactly available tak तक kitne कितने hoga होगा")
)
_HOW = folded_set("how kitna kitne कितना कितने ethana evlo எத்தனை எவ்வளவு")
_LONG = folded_set("long longer days din time दिन समय naal நாள்")
_LASTS = folded_set(
    """many much more take takes baad lagega lagenge lagegi लगेगा लगेंगे बाद aagum ஆகும்"""
)
_WHICH_DAY = folded_set("day date din tarikh दिन तारीख naal நாள் தேதி")
_HOW_MUCH = folded_set(
    """kitna kitne kitni कितना कितने कितनी evlo evvalavu evalavu evalo எவ்வளவு எவ்ளோ
    amount price cost total rakam रकम தொகை விலை"""
)
_MONEY = folded_set(
    """how much amount price cost total cash money pay paying payment cod rupees rs final bill
    need keep ready paisa paise dena dene deni kar karna rakhu rakhna what kitna kitne
    पैसे पैसा रुपये देना देने देनी करना पेमेंट कैश रकम कितना कितने
    panam kaasu kudukkanum tharanum kattanum enna பணம் காசு கொடுக்கணும் கொடுக்க வேண்டும்
    தரணும் கட்டணும் என்ன தொகை விலை எவ்வளவு"""
)
_PAY = folded_set("pay payment cash cod पेमेंट कैश")
_SOMETHING = folded_set("anything something any kuch कुछ")
_BOOKED = folded_set(
    "confirm confirmed book booked booking scheduled fixed done कन्फर्म बुक கன்ஃபர்ம் உறுதி புக்"
)
_BOOKED_BESIDE = _PARCEL | folded_set(
    """been date slot time still yet already everything hua hui gaya gayi hogaya हुआ हुई गया गई
    aacha aachaa aayiducha ஆச்சா ஆயிடுச்சா"""
)
_INSIDE = folded_set("inside isme ismein usme इसमें इसमे इस उसमें idhula ulla உள்ள உள்ளே இதுல இதில்")
_CONTENTS_BESIDE = folded_set(
    "me mein mai andar में अंदर sa si सा सी contents content kind type for from"
)
_THANKS = folded_set(
    """thanks thank thx thankyou ty shukriya dhanyavad dhanyawad dhanyavaad dhanyawaad शुक्रिया
    धन्यवाद nandri நன்றி"""
)
_THANKS_BESIDE = POLITE | folded_set(
    """much very a lot many u for the your help update info reply all bahut bohot बहुत romba
    mikka ரொம்ப மிக்க"""
)


# A greeting and "haan, boliye" want to hear who we are and what it is about.
_HELLO = folded_set(
    """hi hii hiii hie hello helo hallo hlo hllo hey heya hola namaste namaskar namaskaram pranam
    vanakkam salam salaam adaab नमस्ते नमस्कार प्रणाम हेलो हैलो हाय सलाम
    வணக்கம் ஹலோ ஹாய்"""
)
_GREETS = re.compile(
    r"(?<!\w)(?:very )?(?:good|gud|gd|shubh|शुभ|गुड) ?(?:morning|mrng|afternoon|evening|evng|prabhat"
    r"|मॉर्निंग|इवनिंग|ईवनिंग|आफ्टरनून|प्रभात)(?!\w)"
    r"|(?<!\w)(?:ram ram|radhe radhe|jai (?:shri|shree|sri) (?:ram|krishna)|राम राम|राधे राधे)(?!\w)"
)
_GO_ON = folded_set(
    """bolo boliye boliyega kahiye kahiyega batao bataiye bataiyega speaking sollunga sollungal
    बोलो बोलिए बोलिये कहिए कहिये बताओ बताइए बताइये சொல்லுங்க சொல்லுங்கள்"""
)
_GO_ON_IN_ENGLISH = frozenset({("tell",), ("go", "on"), ("im", "listening")})
_TITLES = folded_set(
    """sir madam maam mam bro dear ji jee bhai bhaiya bhaiyya yaar anna akka ayya amma there team
    जी भाई भैया सर मैडम அண்ணா அக்கா சார் ஐயா மேடம்"""
)
_WITH_GO_ON = _YES | folded_set("haan han ha haa aama ama hmm हाँ हां ஆமா ஆமாம் ji जी main mai me मैं")


# "Call me", as the whole message.
_CALL_ME = _CALL | folded_set("callback कॉलबैक")
_BESIDE_CALL_ME = (
    _TITLES
    | POLITE
    | folded_set(
        """me us back once ek baar please can could you u want need a mujhe mujhko hume humko hame
        kar karo kro karna karke karwa do dena dijiye dijiyega lo lena kijiye kijiyega pe par on to
        pannunga panna sollunga oru thadava enakku ennakku pannu
        मुझे हमें एक बार कर करो करना कर दो देना दीजिए लो कीजिए कीजिएगा पर पे
        பண்ணுங்க பண்ண சொல்லுங்க ஒரு தடவை எனக்கு"""
    )
)

# "Driver ka number do". We have none to give, and cannot promise that they call.
_DRIVER = folded_set(
    """driver drivers rider riders deliveryboy boy boys guy person ड्राइवर राइडर बॉय
    டிரைவர் டெலிவரிபாய்"""
)
_NUMBER = folded_set("number numbers nmbr nambar contact नंबर नम्बर நம்பர்")
_BESIDE_NUMBER = _BESIDE_CALL_ME | folded_set(
    """give send share tell get have i what whats is the his of for phone mobile s delivery
    ka ke ki chahiye milega bhejo bhej bata batao bataiye
    का के की चाहिए मिलेगा भेजो बताओ बताइए फोन मोबाइल डिलीवरी kudunga anuppunga குடுங்க அனுப்புங்க"""
)


def _wants_a_call(words: set[str]) -> bool:
    if _DRIVER & words and _NUMBER & words:
        return words <= _DRIVER | _NUMBER | _BESIDE_NUMBER
    return not _CALL_ME.isdisjoint(words) and words <= _CALL_ME | _BESIDE_CALL_ME


def _greets(text: str) -> bool:
    """True if the whole message is "hello ji", or "haan, boliye".

    "Hello, yes" is a yes, so a yes may stand only beside the "go on".
    """
    folded = fold(text)
    greeting = _GREETS.sub(" ", folded)
    words = tuple(split_words(greeting.replace("'", "")))
    left = set(words) - _HELLO - _TITLES
    greets = greeting != folded or not _HELLO.isdisjoint(words)
    if not left:
        # "Sir ji" calls us. "Ji" and "ji sir" are a yes.
        return greets or (len(words) > 0 and words[0] in _TITLES - JI)
    said = tuple(
        w for w in words if w in left and w not in _WITH_GO_ON and meaning_of(w) not in _YES
    )
    return said in _GO_ON_IN_ENGLISH or (bool(said) and _GO_ON.issuperset(said))


# --- the questions --------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class _Pattern:
    """One way to ask. A sentence fits if it has a word of every group and no strange word."""

    question: Question
    groups: tuple[frozenset[str], ...]
    beside: frozenset[str] = frozenset()
    # "Confirmed" is a question only with a question mark, a "kya" or an "is it".
    needs_mark: bool = False


# Where two patterns fit, the first one wins: "what time will he call" is about the call.
_PATTERNS = (
    _Pattern(Question.WHO, (_WHO,), _TALKING),
    _Pattern(Question.WHO, (_MACHINE, _THIS_ONE), folded_set("or automated"), needs_mark=True),
    _Pattern(Question.WHO, (_COMPANY, _WHAT), _TALKING | _PARCEL),
    # The answer to "who are you" also says whose parcel it is.
    _Pattern(Question.WHO, (_WHAT | _WHO_SENT, _SELLER), _TALKING | _PARCEL | _SENT | _CAME),
    _Pattern(Question.WHO, (_WHO_SENT, _SENT), _TALKING | _PARCEL),
    _Pattern(Question.WHO, (_WHOSE, _PARCEL)),
    _Pattern(Question.WHO, (_WHERE, _OUT_OF), _PARCEL | _CAME | _TALKING),
    _Pattern(Question.WHO, (_COMPANY,), needs_mark=True),
    _Pattern(Question.CALL, (_CALL, _WILL_CALL), _CALL_BESIDE, needs_mark=True),
    _Pattern(Question.CALL, (_CALL, _ON_THE_WAY, _COMING | _PARCEL), _CALL_BESIDE),
    _Pattern(Question.EXACT_TIME, (_HOURS, _WHICH_HOUR), _HOUR_BESIDE),
    _Pattern(Question.STATUS, (_HOW, _LONG), _LASTS | _PARCEL | _COMING),
    _Pattern(Question.STATUS, (_WHAT, _WHICH_DAY), _PARCEL | _COMING | _PEOPLE),
    _Pattern(Question.STATUS, (_WHEN,), _COMING | _PARCEL | _PEOPLE | _DAY | {"tak", "तक"}),
    _Pattern(Question.STATUS, (_BOOKED,), _BOOKED_BESIDE, needs_mark=True),
    _Pattern(Question.STATUS, (folded_set("status"),), _PARCEL | _WHAT | {"update"}),
    _Pattern(Question.STATUS, (folded_set("happened hua हुआ"), _WHAT, _PARCEL)),
    _Pattern(Question.AMOUNT, (folded_set("how"), folded_set("much")), _MONEY | _PARCEL),
    _Pattern(Question.AMOUNT, (_HOW_MUCH,), _MONEY | _PARCEL),
    _Pattern(Question.AMOUNT, (_PAY,), _MONEY | _PARCEL | _SOMETHING, needs_mark=True),
    _Pattern(Question.CONTENTS, (_WHAT, _PARCEL | _INSIDE), _CONTENTS_BESIDE),
)
_STARTS = folded_set("is are will can could would do does did has have kya क्या")
_ENDS = folded_set("kya क्या")
_TAMIL_ENDS = ("aara", "vara", "angala", "engala", "aacha", "ாரா", "ாங்களா", "ீங்களா", "ச்சா")
# "Yaar" is "who" in Tamil and "mate" in Hindi, so it counts only in these.
_WHO_PHRASES = frozenset(
    tuple(phrase.split())
    for phrase in (
        "what is this",
        "what is this about",
        "whats this",
        "yeh kya hai",
        "ye kya hai",
        "यह क्या है",
        "ये क्या है",
        "yaar neenga",
        "neenga yaar",
        "yaar idhu",
        "idhu yaar",
        "yaar pesuringa",
    )
)


def find_question(text: str) -> Question | None:
    """Return the first question that we can answer."""
    parts = typed_sentences(text)
    said = {word for part in parts for word in part.words}
    if said & _THANKS and said <= _THANKS_BESIDE:
        return Question.THANKS
    if _greets(text):
        return Question.WHO
    if _wants_a_call(said):
        return Question.CALL
    return next((found for part in parts if (found := _question_in(part))), None)


def _question_in(part: Typed) -> Question | None:
    if part.words in _WHO_PHRASES:
        return Question.WHO
    words = tuple("parcel" if _is_parcel(word) else word for word in part.words)
    return next((p.question for p in _PATTERNS if _fits(words, part.question, p)), None)


def _is_parcel(word: str) -> bool:
    return meaning_of(word) in ("parcel", "order")


def _fits(words: tuple[str, ...], marked: bool, pattern: _Pattern) -> bool:
    if any(group.isdisjoint(words) for group in pattern.groups):
        return False
    if pattern.needs_mark and not (marked or _sounds_like_question(words)):
        return False
    known = _SMALL.union(POLITE, pattern.beside, *pattern.groups)
    return all(word in known or meaning_of(word) in _YES for word in words)


def _sounds_like_question(words: tuple[str, ...]) -> bool:
    first = next((word for word in words if word not in POLITE), "")
    return (
        first in _STARTS
        or words[-1] in _ENDS
        or not _KAREGA.isdisjoint(words)
        or any(word.endswith(_TAMIL_ENDS) for word in words)
    )
