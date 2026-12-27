"""Sentences that are a STOP from the first word to the last.

`optout.py` finds a STOP inside other words, so it must be careful and misses many ways to say
it. Here the whole sentence has to be "messages" and a refusal, or "my number" and "delete it".
Nothing else may be left over, so "no messages at night" and "don't message my wife" never match.
"""

import re

from secondknock.understanding.words import fold, folded_set


def _any(text: str) -> str:
    """One of the words or phrases between the bars, longest first."""
    phrases = {" ".join(fold(phrase).split()) for phrase in text.replace("\n", "|").split("|")}
    phrases.discard("")
    return f"(?:{'|'.join(re.escape(p) for p in sorted(phrases, key=len, reverse=True))})"


# These change nothing: "please", "from now on", "your", "to me", "sir".
_SMALL = folded_set(
    """please pls plz kindly just ok okay sir madam bro any all these those this your me again ever
    anymore now more of the further future in type kind aise ऐसे maadhiri madhiri mathiri மாதிரி
    ab aage se dobara dubara phir kripya bhai bhaiya yaar ji mujhe mujhko mereko muje hume
    mujhse mujse humse hamse मुझसे हमसे ennai enna ennaiya engala என்னை என்ன என்னைய எங்களை
    humko ye yeh
    yaha idhar aap aapke aapka apke aapki tum log itne itna koi bhi sab saare hai h hain apni apne
    अब आगे से दोबारा दुबारा फिर कृपया प्लीज प्लीज़ भाई भैया यार जी मुझे मुझको हमें हमको ये यह
    आप आपके
    आपका इतने इतना कोई भी सब सारे है हैं अपनी अपने
    இனிமே இனிமேல் இனி தயவுசெய்து தயவு செய்து ப்ளீஸ் இந்த எந்த உங்க உங்கள் எனக்கு சார் அண்ணா ஒரு
    கூட எல்லாம் எல்லா
    inime inimel ini indha intha endha entha unga ungal enaku enakku oru kooda anna
    ellam ella podhum podum போதும் dhayavu senju or thanks
    dhanyavaad dhanyawad dhanyavad shukriya nandri thank
    धन्यवाद शुक्रिया நன்றி idhoda ithoda இதோட இத்தோட இதோடு
    aapse request vinti nivedan आपसे निवेदन विनती रिक्वेस्ट tum tumhare tumhara tera tere aapki
    तुम तुम्हारे तुम्हारा तेरे आपकी enakku engaluku எங்களுக்கு
    abe are arre oye pa da di dinamum daily அட பா டா டி தினமும் अबे अरे ओए
    baar bar roz roj faltu faaltu बार रोज रोज़ फालतू फ़ालतू
    marubadi marubadiyum thirumba thirumbavum summa edhuvum ethuvum
    மறுபடி மறுபடியும் திரும்ப திரும்பவும் சும்மா எதுவும்"""
)

_MESSAGE = (
    r"(?:"
    + _any(
        # Not "update" alone: "update nahi chahiye" can be about the address.
        """message|messages|msg|msgs|mesg|mssg|messege|messeges|massage|massages|sms|smses|spam|स्पैम
        text|texts|whatsapp|whatsap|watsapp|whatsapps|sandesh|notification|notifications|reminder
        reminders|updates|alerts
        मैसेज|मेसेज|मैसेजेस|मेसेजेस|मैसेजों|संदेश|संदेशे|सन्देश|एसएमएस|व्हाट्सएप|व्हाट्सऐप|वॉट्सऐप
        वॉट्सएप|वाट्सएप|नोटिफिकेशन|रिमाइंडर
        எஸ்எம்எஸ்|வாட்ஸ்அப்|வாட்ஸ்அப்ல|வாட்சப்|வாட்ஸப்|குறுஞ்செய்தி|குறுஞ்செய்திகள்|செய்தி|செய்திகள்
        நோட்டிபிகேஷன்"""
    )
    + r"|மெ[சஸ][ேெ]ஜ\S*|mess?age(?:um|ah|a|lam)|msg(?:um|ah|a))"
)
# "Msg wsg" and "call or message". A call alone is no message.
_BESIDE_MESSAGE = _any(
    """call|calls|phone|ya|or|and|aur|wsg|vsg|vessage|wessage|वैसेज|कॉल|फोन|या|और|கால்|போன்
    pe|par|पर|पे|la|ல"""
)
_MESSAGES = rf"(?:{_BESIDE_MESSAGE} )*{_MESSAGE}(?: (?:{_BESIDE_MESSAGE}|{_MESSAGE}))*"

# "Don't contact me" covers messages too.
_CONTACT = (
    _any(
        """contact|contacts|contect|kontact|sampark|samparak|smpark|संपर्क|सम्पर्क|कॉन्टैक्ट|कांटेक्ट
        कॉन्टेक्ट|कॉंटैक्ट|thodarbu|thodarpu|todarbu|thodarbhu|தொடர்பு|தொடர்பை|காண்டாக்ட்"""
    )
    + "(?: (?:me|करने की|karne ki))?"
)
_TAMIL_NO_CONTACT = (
    r"(?:கொள்ள ?(?:வேண்டாம்|வேணாம்|வேண்டா|கூடாது)|கொள்ளக்கூடாது|கொள்ளா(?:தீர்கள்|தீங்க|தீங்கள்|தே)"
    r"|பண்ணா(?:தீங்க|தீர்கள்|தே)|பண்ண ?(?:வேண்டாம்|வேணாம்)"
    r"|(?:kol+a+|pan+a+)(?:dh|th|d|t)(?:(?:i+|ee|ei)nga(?:l)?|(?:ee|i)rgal|a|e|ey)"
    r"|(?:kol+a|pan+a) ?(?:ve+n+d?a+m?(?:nga)?|kooda+(?:dh|th)u))"
)

_SEND = _any("bhejna|karna|aana|dena|भेजना|करना|आना|देना|भेजने|करने|आने|bhejne|karne|aane")
_HINDI_DONT = (
    _any("mat|mt|matt|na|मत|न|ना")
    + " "
    + _any(
        """bhejna|bhejo|bheje|bhejein|bhejen|bhejiye|bhejiyega|bheja karo|bheja kare|bheja karein
        kiya kare|kiya karein|भेजा करें|भेजा करे|भेजा कीजिए|किया करें|किया करे
        karna|karo|kare
        karein|karen
        kariye|kariyega|kijiye|kijiyega|kiya karo|dena|dalna|daalna|dalo|daalo|aane do|aaye
        भेजना|भेजो|भेजे|भेजें|भेजिए|भेजिये|भेजिएगा|भेजा करो|करना|करो|करे|करें|करिए|करिये|कीजिए
        कीजिये|कीजिएगा|किया करो|देना|डालना|डालो|डालिए|आने दो|आए"""
    )
)
_HINDI_NOT_WANTED = (
    _any("nahi|nahin|nhi|nai|नहीं|नही")
    + " "
    + _any(
        """chahiye|chahie|chaiye|chahiyen|mangta|aana chahiye|aane chahiye|aani chahiye|bhejna|karna
        bhejna chahiye|चाहिए|चाहिये|आना चाहिए|आने चाहिए|आनी चाहिए|भेजना|करना|भेजना चाहिए"""
    )
)
_END = _any(
    """karo|kar do|kardo|kar de|kar dena|karna|karein|karen|kare|kijiye|kar dijiye|kar dein|karwa do
    करो|कर दो|कर दे|कर देना|करना|करें|करे|कीजिए|कीजिये|कर दीजिए|कर दीजिये|कर दें|करवा दो
    kar|कर|hona chahiye|hone chahiye|ho jana chahiye|होना चाहिए|होने चाहिए|हो जाना चाहिए"""
)
_HINDI_STOP = (
    rf"{_SEND} {_any('chhod do|chod do|chhodo|chodo|chhod dijiye|छोड़ दो|छोड़ो|छोड़ दीजिए')}|"
    rf"(?:{_SEND} )?(?:{_any('band|bandh|bund|bas|stop|off|cancel|बंद|बन्द|बस|स्टॉप|ऑफ|कैंसल')}"
    rf" {_END}|कैंसिल {_END}|"
    + _any("rok do|roko|rokiye|rok dijiye|rok dena|रोक दो|रोको|रोकिए|रोकिये|रोक दीजिए|रोक देना")
    + ")"
)
_HINDI_NO_NEED = (
    rf"(?:{_SEND} )?(?:ki|की) {_any('zarurat|jarurat|zaroorat|jaroorat|जरूरत|ज़रूरत')} "
    + _any("nahi|nahin|nhi|नहीं|नही")
)
_TAMIL_NO = _any("வேண்டாம்|வேணாம்|வேணாங்க|வேண்டாங்க|வேண்டா|கூடாது")
_TAMIL_DONT = (
    rf"(?:(?:அனுப்ப|பண்ண|போட|வர|செய்ய)(?:க்)? ?)?{_TAMIL_NO}"
    r"|வரக்கூடாது|தேவை ?(?:இல்ல\S*|யில்ல\S*)|(?:அனுப்பா|பண்ணா|போடா|செய்யா)(?:தீங்க|தீர்கள்|தீங்கள்|தே|த|திங்க)"
)
_TAMIL_STOP = (
    # "Sending", as in "stop sending": அனுப்புறத, பண்றதை, போடறத
    r"(?:அனுப்பு?|பண்|போடு?|வர்)\S*(?:த|தை) (?:விடுங்க|விட்டுடுங்க|விட்டுருங்க)"
    r"|(?:(?:அனுப்பு?|பண்|போடு?|வர்)\S*(?:த|தை) )?"
    r"(?:நிறுத்து(?:ங்க|ங்கள்)?|நிறுத்தி(?:டுங்க|ருங்க|விடுங்கள்)|நிறுத்தவும்"
    r"|ஸ்டாப் (?:பண்ணுங்க|பண்ணிடுங்க))"
)
_ROMAN_TAMIL_DONT = (
    r"(?:(?:an+u+p+a|pan+a|poda|vara) ?)?(?:ve+n+d?a+m?(?:nga)?|kooda+(?:dh|th)u|kuda+(?:dh|th)u)"
    r"|the+vai(?:yi| i)l+a\w*"
    r"|(?:an+u+p+|pan+|pod+|seyy?)a+(?:dh|th|d|t)(?:(?:i+|ee|ei)nga(?:l)?|a|e|ey)"
)
_ROMAN_TAMIL_STOP = (
    r"(?:an+u+p+u*ra(?:dh|th)a|pan+ura(?:dh|th)a|pan+ra(?:dh|th)a) (?:vidunga|vittudunga|vittrunga)"
    r"|(?:(?:an+u+p+u*ra(?:dh|th)a|pan+u?ra(?:dh|th)a|podra(?:dh|th)a) )?"
    r"(?:nirut+h?(?:unga|ungal|u|idunga|irunga)|stop (?:pannunga|pannidunga|pannirunga))"
)
_REFUSAL = "|".join(
    (
        _HINDI_DONT,
        _HINDI_NOT_WANTED,
        _HINDI_STOP,
        _HINDI_NO_NEED,
        _TAMIL_DONT,
        _TAMIL_STOP,
        _ROMAN_TAMIL_DONT,
        _ROMAN_TAMIL_STOP,
    )
)
# "On this number" changes nothing beside "no more messages".
_ON_THIS_NUMBER = (
    r"(?:(?:is|mere|iss|इस|मेरे|indha|en|இந்த|என்) (?:number|nambar|नंबर|नम्बर|நம்பர்)"
    r"(?: (?:par|pe|per|se|ko|पर|पे|से|को))?|(?:on|to|from) (?:this|my) number"
    r"|(?:indha|இந்த) (?:numberukku|numberku|நம்பருக்கு)) "
)
_ENGLISH = _any(
    # Not "no": "no message" mostly means that none came.
    """stop|stop sending|quit|quit sending|cease|cease sending|dont send|never send
    i dont want|enough"""
)
_WRITING_TO_ME = r"(?:quit|cease|no more) (?:messaging|texting|spamming|contacting|writing)"

_NUMBER = (
    _any("my|mera|mere|mra|is|en|ennoda|indha|intha|இந்த|मेरा|मेरे|इस|என்|என்னோட|என்னுடைய")
    + " (?:"
    + _any("phone|mobile|whatsapp|मोबाइल|फोन|व्हाट्सएप|மொபைல்|போன்")
    + " )?"
    + _any(
        """number|numbers|no|num|nambar|numbar|contact|contact number|numbera|numberai
        numbarai|nambara
        नंबर|नम्बर|நம்பர்|நம்பரை|நம்பர|எண்ணை|எண்"""
    )
    + "(?: (?:ko|को|ah|ai|a))?"
)
# Without the "se", which is one of the small words.
_LIST = _any(
    """list|list me|record|records|data|रिकॉर्ड|डेटा|system|database|group|ग्रुप|लिस्ट|लिस्ट में|सूची|सिस्टम
        list la irundhu|        list la irundu|listla irundhu|listla irundu|listla|லிஸ்ட்ல இருந்து
        லிஸ்ட்லேர்ந்து|லிஸ்ட்ல|பட்டியலில் இருந்து|பட்டியலிலிருந்து"""
)
_THIS_LIST = _any("is|iss|apni|apne|इस|अपनी|indha|unga|உங்க|இந்த")
_MY_NAME = _any(
    """mera naam|mera nam|naam|मेरा नाम|नाम|my name|en peyar|en per|என் பேர்|என் பெயர்
    என் பேரை|என் பெயரை"""
)
_DELETE = _any(
    """hata do|hatao|hata de|hata dena|hata dijiye|hataiye|hata dein|nikal do|nikaal do|nikal dena
    nikaal dena|nikalo|nikaalo|nikal dijiye|nikaal dijiye|हटा दो|हटाओ|हटा दे|हटा देना|हटा दीजिए
    हटाइए|हटाइये|हटाएं|हटाये|हटा दीजिये|हटवा दो|हटवा दीजिए|मिटा दो|मिटा दीजिए|मिटाएं
    hataiye|hataye|hatayein|hataen|hata dijiyega|hatwa do|mita do|mita dijiye
    हटा दें|निकाल दो|निकाल देना|निकालो|निकाल दीजिए|निकाल दें
    eduthudunga|eduthrunga|eduthirunga|edunga|neekkunga|neekidunga|neekkidunga|thookidunga
    எடுத்துடுங்க|எடுத்திடுங்க|எடுத்திருங்க|எடுங்க|நீக்குங்க|நீக்குங்கள்|நீக்கிடுங்க|நீக்கவும்
    நீக்கி விடுங்கள்|தூக்கிடுங்க"""
)
_DELETE_WITH_ENGLISH = (
    _any("delete|remove|block|unsubscribe|डिलीट|रिमूव|ब्लॉक|டெலிட்|டெலீட்|ரிமூவ்|பிளாக்")
    + " (?:"
    + _END
    + "|"
    + _any("pannunga|pannidunga|pannirunga|panunga|பண்ணுங்க|பண்ணிடுங்க|பண்ணிருங்க")
    + ")"
)
_MINE = _any(
    "number|my number|my no|my contact|my phone number|my mobile number|my whatsapp number"
    "|my name|me"
)
_OFF_THE_LIST = r"(?: from (?:list|system|records|database|contacts))?"

_STOPS = re.compile(
    "|".join(
        f"(?:{whole})"
        for whole in (
            # Also twice: "msg mat karo band karo"
            rf"(?:{_ON_THIS_NUMBER})?{_MESSAGES} (?:{_REFUSAL})(?: (?:{_REFUSAL}))?",
            rf"(?:{_REFUSAL}) {_MESSAGES}",
            # "Band karo msg bhejna". Not "cancel karo, msg karna", which asks for a message.
            rf"{_any('band|bandh|bas|stop|बंद|बस|स्टॉप')} {_END} {_MESSAGES}"
            rf" {_any('bhejna|karna|भेजना|करना')}",
            rf"{_ENGLISH} {_MESSAGES}",
            _WRITING_TO_ME,
            rf"{_TAMIL_STOP}|{_ROMAN_TAMIL_STOP}",
            rf"{_CONTACT} (?:{_HINDI_DONT}|{_HINDI_STOP}|{_HINDI_NO_NEED}|{_TAMIL_NO_CONTACT})",
            rf"(?:{_LIST} )?{_NUMBER}(?: {_LIST})? (?:{_DELETE}|{_DELETE_WITH_ENGLISH})"
            rf"(?: {_LIST})?",
            # "Number delete karo. Bas.": whose number, if not their own. "Number nikalo aur call
            # karo" means "look the number up".
            rf"(?!\S+ (?:nika|निका))(?:number|nambar|नंबर|नम्बर|நம்பர்|நம்பரை|நம்பர)(?: {_LIST})?"
            rf" (?:{_DELETE}|{_DELETE_WITH_ENGLISH})(?: {_any('mera|mere|मेरा|मेरे')})?",
            # "Take me off the list". The "me" is one of the small words.
            rf"(?:{_THIS_LIST} )?{_LIST} (?:{_DELETE}|{_DELETE_WITH_ENGLISH})(?: {_MY_NAME})?",
            rf"{_MY_NAME} (?:{_THIS_LIST} )?{_LIST} (?:{_DELETE}|{_DELETE_WITH_ENGLISH})",
            rf"(?:{_THIS_LIST} )?{_LIST} {_MY_NAME} (?:{_DELETE}|{_DELETE_WITH_ENGLISH})",
            rf"(?:remove|delete|unsubscribe|block) {_MINE}{_OFF_THE_LIST}",
            rf"take {_MINE} off(?: list)?",
            # "Block kar do". A block of flats has no verb.
            rf"(?:block|ब्लॉक|பிளாக்) (?:{_END}|{_any('pannunga|pannidunga|பண்ணுங்க|பண்ணிடுங்க')})",
            rf"(?:i want to )?opt (?:{_MINE} )?out",
        )
    )
)
# "Don't write again". Without the "again" it may be about what the driver writes down.
_NOT_AGAIN = re.compile(
    r"(?:"
    + _any("mujhe|mujhko|hume|please|plz|pls|kripya|मुझे|कृपया|ab|अब")
    + " )*"
    + _any(
        "dobara|dubara|dobaara|phir|fir|phir se|fir se|kabhi|phir kabhi|दोबारा|दुबारा|फिर|फिर से|कभी"
    )
    + " (?:mujhe |मुझे )?"
    + _any("mat|na|मत|न|ना")
    + " "
    + _any("likhna|likho|likhiye|likhiyega|likhe|likhein|लिखना|लिखो|लिखिए|लिखिएगा|लिखें")
)
# "Don't bother me", also "by sending messages again and again".
_BOTHER = _any(
    """pareshan|paresan|preshan|pareshaan|tang|disturb|distrub|disturbance|dikkat|परेशान|तंग|डिस्टर्ब
    thollai|tholla|thontharavu|thondharavu|thondaravu|thonthiravu|தொந்தரவு|தொல்லை|டிஸ்டர்ப்"""
)
_BY_WRITING = rf"(?:(?:baar baar|bar bar|बार बार) )?{_MESSAGES} " + _any(
    "karke|kar ke|kar kar ke|bhej ke|bhejke|bhej kar|bhejkar|करके|कर के|भेज के|भेजकर|भेज कर"
)
_TAMIL_DONT_GIVE = r"(?:(?:கொடு|குடு)(?:க்)?கா(?:தீங்க|தீர்கள்|தே)|ku?o?dukk?a(?:dh|th)(?:ee|i)nga)"
_PEACE = re.compile(
    "|".join(
        f"(?:{whole})"
        for whole in (
            rf"(?:{_BY_WRITING} )?{_BOTHER} (?:{_HINDI_DONT}|{_HINDI_STOP})",
            rf"{_BOTHER} (?:{_TAMIL_DONT}|{_ROMAN_TAMIL_DONT}|{_TAMIL_DONT_GIVE})",
            r"(?:dont|never|stop) (?:bother|disturb|trouble|pester|harass|irritate|annoy)(?:ing)?",
            r"leave alone",
            # "Iske baad chup raho"
            r"(?:chup|chupchap|shant|चुप|चुपचाप|शांत) (?:raho|rahiye|rahna|rehna|rahein|ho jao"
            r"|ho jaiye|baitho|रहो|रहिए|रहना|रहें|हो जाओ|हो जाइए|बैठो)",
            r"(?:be|stay|keep|remain) (?:quiet|silent)",
        )
    )
)


_NO_MESSAGE = re.compile(
    rf"no (?:messages|msgs|texts)|{_MESSAGES} {_any('nahi|nahin|nhi|नहीं|नही')}"
)


def names_no_message(words: tuple[str, ...]) -> bool:
    """ "No message". Whether none came or none shall come, the words around it tell."""
    said = " ".join(word for word in words if word not in _SMALL)
    return _NO_MESSAGE.fullmatch(said) is not None


def wants_peace(words: tuple[str, ...]) -> bool:
    """ "Leave me alone" and nothing else. Alone it is anger, and after a yes it is a STOP."""
    return _PEACE.fullmatch(" ".join(word for word in words if word not in _SMALL)) is not None


# "Me" is small beside "don't message", but it is what "remove me" is about.
_SMALL_BESIDE_ME = _SMALL - {"me"}


def is_a_stop(words: tuple[str, ...]) -> bool:
    """`words` is one sentence, with "do not" written as "dont"."""
    return _NOT_AGAIN.fullmatch(" ".join(words)) is not None or any(
        _STOPS.fullmatch(" ".join(word for word in words if word not in small)) is not None
        for small in (_SMALL, _SMALL_BESIDE_ME)
    )


_CALL = re.compile(
    r"(?:"
    + _any(
        "just|only|please|pls|bas|sirf|seedha|directly|mujhe|mujhko|better|बस|सिर्फ|सीधा|मुझे|ennai|enaku|எனக்கு"
    )
    + " )*(?:"
    + _any("give a call|give me a call|call me|phone me|ring me")
    + "|(?:"
    + _any("call|phone|कॉल|फोन|கால்|போன்")
    + " "
    + _any(
        """karo|karna|kar lo|kar lena|kar dena|kar do|kijiye|kariye|kare|karein|करो|करना|कर लो
        कर लेना|कर देना|कर दो|कीजिए|करिए|करें|pannunga|panunga|pannu|பண்ணுங்க|பண்ணு|பண்ணுங்கள்"""
    )
    + "))(?: "
    + _any("instead|only|please|pls|na|sir|bhai|directly|when you come|before coming|bas|बस|sirf")
    + ")*"
)


def wants_a_call(words: tuple[str, ...]) -> bool:
    """ "Call me instead" and nothing else."""
    return _CALL.fullmatch(" ".join(words)) is not None
