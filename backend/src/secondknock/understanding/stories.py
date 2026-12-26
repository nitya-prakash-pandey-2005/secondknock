"""What people tell us instead of a day: "I have it already", "I moved", "my wife will take it".

The strict rules look for a yes, a day or an address and find none of them here. Each story is a
handful of phrases in the five ways our customers write. A story starts no write. It hands the
chat to a person, asks for another address, or offers a day that the customer still confirms.
"""

import re
from datetime import date, timedelta
from enum import Enum, auto

from secondknock.understanding.words import fold, is_time_word, meanings, split_words


class Story(Enum):
    HAS_IT = auto()
    # A person must change the number, look at the item or hear the complaint.
    FOR_A_PERSON = auto()
    ANOTHER_PLACE = auto()
    WRONG_NUMBER = auto()
    SOMEONE_ELSE_TAKES_IT = auto()
    NEVER_CAME = auto()


# In these patterns `~` stands for up to three words, `-` for at most one, and `+` for any ending.
# A space stands between two words. Every pattern matches whole words only.


def _any(patterns: str) -> re.Pattern[str]:
    found = " ".join(patterns.split()).split(" | ")
    whole = "|".join(f"(?:{_expand(pattern)})" for pattern in found)
    return re.compile(f"(?<!\\S)(?:{whole})(?!\\S)")


_UP_TO_THREE = r"(?: (?!%s)\S+){0,3}? "
_AT_MOST_ONE = r"(?: \S+)?? "
# "Office mein hoon, shaam ko aana": who is there now does not want the parcel there.
_THEY_ARE_THERE = (
    "(?:hoon|hu|hun|hai|rahunga|rahungi|rahta|rahti|हूं|है|रहूंगा|रहूंगी|irukk|iruk|irup|இருக்|இருப்)"
)


def _expand(pattern: str) -> str:
    words = pattern.replace(" ~ ", "~").replace(" - ", "`")
    words = words.replace("+", r"\S*")
    return words.replace("~", _UP_TO_THREE % _THEY_ARE_THERE).replace("`", _AT_MOST_ONE)


_THING = "(?:parcel|package|order|product|item|delivery|courier|saman|samaan|parsal|it)"
_CAME = "(?:gaya|gya|gaye|gayi|gyi|chuka|chuki|chuke|liya|li)"
_TAMIL_CAME = "(?:aachu|achu|aayiduchu|ayiduchu|aagiduchu|agiduchu|aagiruchu|aayiruchu)"
_HAS_IT = _any(
    rf"""(?:already|have|has|was|were|been|got|is|just|i|we) ~ (?:received|delivered)
    | (?:already|have|just|ive) - (?:received|delivered|got) (?:it|the|my) + | ive ~ received
    | {_THING} ~ (?:received|delivered) | received - (?:already|yesterday|today)
    | (?:received|delivered) (?:it|already|yesterday|the {_THING}|my {_THING})
    | i have (?:it|the parcel|my parcel) (?:already|with me|now) | already have it
    | (?:reached|collected) (?:me|us|it|the {_THING}|my {_THING}) | already ~ with (?:me|us)
    | (?:maine|mene|humne|hamne) ~ le (?:liya|li) | already ~ (?:vandh|vanth)(?:u|aa|a)[a-z]*chu
    | (?:mil|mill) {_CAME}
    | (?:receive|recieve|recive|received|deliver|delivered|delivery) (?:ho|kar|kr) {_CAME}
    | {_THING} ~ (?:pahunch|pohoch|pahuch|pohuch|aa|le) {_CAME}
    | (?:i|we) got (?:the|my|our) {_THING} | got it (?:already|yesterday)
    | (?:already|i have|we have) got (?:it|the {_THING}|my {_THING})
    | (?:delivered|received) hai | mere (?:paas|pass) (?:hai|aa {_CAME})
    | मिल (?:गया|गयी|गई|गए|चुका|चुकी) | {{THING}} ~ (?:आ गया|आ चुका|ले लिया|पहुंच गया)
    | (?:रिसीव|डिलीवर|डिलिवर|डिलीवरी|डिलिवरी) (?:हो|कर) (?:गया|गई|गयी|लिया|ली|चुका|चुकी)
    | (?:kid|ked|kit)aa?i?cc?h[iu]?(?:du|ru)+ | (?:kid|ked|kit)aa?i?cc?haa?chu
    | {_THING} ~ (?:vandhuduchu|vanthuduchu|vandhuruchu|vanthuruchu|vandhaachu|vanthachu|vandhachu)
    | (?:vaangi|vangi|vaangit|vangit)(?:ten|tten|ttom|tom|yachu|yaachu) | receive panni+
    | deliver(?:y)? {_TAMIL_CAME}
    | (?:கிடைச்சிடுச்சு|கிடைச்சிருச்சு|கிடைச்சுடுச்சு|கிடைச்சுருச்சு|கிடைச்சாச்சு|கிடைத்துவிட்டது)
    | (?:கிடைத்தது|வாங்கிட்டேன்|வாங்கிட்டோம்|வாங்கியாச்சு|வாங்கிக்கிட்டேன்|பெற்றுக்கொண்டேன்)
    | (?:பார்சல|ஆர்டர|டெலிவரி|பொருள)+ ~ (?:வந்துடுச்சு|வந்துருச்சு|வந்திடுச்சு|வந்தாச்சு)
    | (?:பார்சல|ஆர்டர|டெலிவரி|பொருள)+ ~ (?:வந்துவிட்டது|ஆயிடுச்சு|ஆகிடுச்சு|ஆயிருச்சு)
    """.replace("{THING}", "(?:पार्सल|ऑर्डर|सामान|डिलीवरी)")
)
_A_MESSAGE = """(?:message|messages|msg|msgs|sms|call|calls|otp|link|mail|email|notification|text)
    | (?:refund|money|payment|address|bill|मैसेज|लिंक|कॉल|मेसेज|மெசேஜ்|லிங்க்)"""
# "I got your message", "link mil gaya", "will I receive it?", "it was to be delivered yesterday"
_NOT_THE_PARCEL = _any(
    rf"""{_A_MESSAGE}
    | (?:will|shall|if|when|once|until|till|unless|before|supposed|should|expected|promised|be|why)
    | (?:want|need|get|please|like|prefer|can|could|would|tomorrow|attempted)
    | (?:agar|jab|jaise|kab|अगर|जब|कब|dusra|doosra|another|வேற|vera)"""
)
_NOT = _any(
    """(?:not|no|never|dont|didnt|havent|hasnt|wont|cant|isnt|wasnt|yet|without|nothing|nobody)
    | (?:nahi|nahin|nhi|nai|mat|na|bina|नहीं|नही|मत|ना|न|बिना)
    | (?:illa|illai|illaye|innum|vendaam|venaam|vendam|venam|இல்ல|இல்லை|இல்லாம|இன்னும்|வேண்டாம்)"""
)

_PHONE = "(?:phone|mobile|contact|whatsapp)"
_MY_NUMBER = f"(?:my|our|mera|mere|meri|en|enoda|{_PHONE})"
_IS_NEW = "(?:changed|change|different|new|wrong|galat|naya|badal+|badla|maari+|maathi+|maathunga)"
# To offer a return here would let a stranger send back the parcel of somebody else.
_WRONG_NUMBER = _any(
    """(?:wrong|galat|thappu|thappana|thappaana|raang) (?:number|no|num|person)
    | number ~ not (?:mine|my)
    | (?:गलत|रॉन्ग|राँग) नंबर | (?:தப்பு|தப்பான|ராங்) நம்பர+"""
)
_IS_DAMAGED = (
    "(?:damage|damaged|broken|defective|torn|tampered|leaking|leaked|expired|opened|kharab)"
)
_FIRST = "(?:pehle|pahle|phle|paise dene se pehle|पहले)"
_BUT_NO_HOUSE = "(?<!house )(?<!flat )(?<!gali )(?<!makaan )(?<!makan )(?<!plot )"
# May a neighbour or a guard take it? The courier has no field for that, so a person answers.
_NEXT_DOOR = "(?:neighbour|neighbor|neighbours|neighbors|padosi|watchman|guard|security)"
_FOR_A_PERSON = _any(
    rf"""{_MY_NUMBER} (?:{_PHONE} )?(?:number|no|num) ~ {_IS_NEW}
    | (?:new|naya|pudhu|puthu) - (?:phone|mobile|contact|whatsapp) (?:number|no)
    | (?:update|change|note|save) ~ (?:number|no|num)
    | (?:other|alternate|different|new|dusre|dusra|doosre|doosra) (?:number|no|num)
    | (?:my|mera) (?:new|naya) number | naya number (?:hai|le|lo|note) +
    | (?:मेरा|फोन|मोबाइल) ~ नंबर ~ (?:बदल+|चेंज|नया) | नया - नंबर
    | {_BUT_NO_HOUSE}(?:number|no|num) (?:change|badal)+ | नंबर (?:बदल|चेंज)+
    | (?:என்|என்னோட|போன்|மொபைல்) ~ நம்பர+ ~ (?:மாறி+|மாத்தி+|மாத்து+|புதுசு) | புது நம்பர+
    | (?:rude|rudely|misbehav+|shouted|shouting|unprofessional|complain|complaint|complaints)
    | bad (?:behaviour|behavior) | abused me
    | self - (?:pickup|pick up|collect|collection)
    | (?:collect|pick|pickup|take) ~ from ~ (?:hub|warehouse|branch|depot)
    | (?:hub|warehouse|branch|depot) (?:se|la|le) ~ (?:le|lunga|lungi|collect|pick|utha|eduthuk+)
    | (?:spoke|spoken|talk|talked|behaved|behave) ~ (?:badly|rude|rudely)
    | (?:badt?ameezi|badtamizi|batameezi|shikayat|shikaayat|gaali|gaaliyan|gaaliyaan|गाली|गालियां)
    | (?:बदतमीजी|शिकायत|कंप्लेंट|कंप्लेन|कम्प्लेंट) | (?:pugaar|pukaar|mariyaa?dhai illa+)
    | (?:புகார்|கம்ப்ளெயின்ட்|கம்ப்ளைண்ட்|கம்ப்ளெயிண்ட்)+ | மரியாதை இல்லா+
    | (?:is|was|came|arrived|found) {_IS_DAMAGED} | (?:maal|saman|samaan) ~ {_IS_DAMAGED}
    | size ~ (?:galat|wrong|small|big|chhota|chota|bada|change|exchange|badal+)
    | (?:{_IS_DAMAGED}|wrong) (?:item|product|piece|parcel|package)
    | (?:item|product|piece|parcel|package|packet|box|seal|it) ~ {_IS_DAMAGED}
    | (?:exchange|replacement|replace) | open (?:box|delivery)
    | (?:open|check|see|inspect|try) ~ before (?:i )?(?:pay|paying|payment|taking|accepting)
    | (?:open|inspect|check it|try it) ~ first | {_FIRST} - (?:check|khol|try)+
    | (?:toot|tut|phat|fat)(?:a|i|aa|ee)? - (?:hua|hui|gaya|gayi|hai|tha|thi)
    | (?:टूटा|टूटी|फटा|फटी) +
    | (?:khol|khul|check|dekh) (?:ke|kar|kr|karke|kar ke) ~ (?:dekh+|paise|payment|lung+|pay+)
    | (?:kholke|kholkar|khulwakar|khulwake) ~ (?:dekh+|paise|payment|lung+|pay+)
    | {_NEXT_DOOR} ~ (?:take|collect|receive|accept|le leg+|lega|legi|le leng+|vaanguv+)
    | (?:खोल|चेक|देख) (?:के|कर|करके) ~ (?:देख+|पैसे|पेमेंट|लूंग+) | खोलकर +
    | (?:एक्सचेंज|रिप्लेस+) | (?:udanj|odanj|odainj|udaindh)+ | (?:உடைஞ்|உடைந்)+
    | (?:எக்ஸ்சேஞ்ச்|எக்சேஞ்ச்)+ | (?:thirandhu|open panni) paa+ | (?:திறந்து|ஓபன் பண்ணி) பா+
    """
)
_KIN = """(?:wife|husband|mother|mom|mum|father|dad|brother|sister|son|daughter|parents|family
roommate|flatmate|maid|uncle|aunt|cousin|friend|biwi|patni|pati|mummy|mumma|papa|behen
behan|didi|beta|beti|gharwale|ghar wale|chacha|dadi|nani|bhabhi)""".replace("\n", "|")
_AN_OFFICE = "(?:office|ofis|offis|shop|dukaan|dukan|work|workplace|hostel|college|clinic)"
_OTHER = "(?:another|different|new|other|alternate|alternative)"
_ANOTHER_PLACE = _any(
    rf"""(?:deliver|send|bring|ship|drop|forward|redirect|give) ~ (?:to|at|in) - {_AN_OFFICE}
    | (?:come|coming) (?:to|at) (?:my|our|the) {_AN_OFFICE}
    | {_AN_OFFICE} (?:ke |wale )?(?:address|adress|pate) (?:pe|par|pr|mein|me) ~ (?:bhej|de|la)+
    | {_OTHER} - (?:address|adress|place|location|house|flat|city)
    | changed (?:my|our) (?:address|house|home|flat)
    | (?:left|vacated) (?:that|the|my|our) (?:house|home|flat|place|address|room)
    | (?:main|mai|mein|hum) ab ~ (?:reh|rah)(?:ta|ti|te) | (?:मैं|हम) अब ~ रह(?:ता|ती|ते)
    | ghar (?:chhod|chod)+ | घर छो+
    | (?:i|we|ive|weve) (?:\S+ )?(?:moved|shifted|relocated) | (?:moved|shifted|relocated) to
    | {_AN_OFFICE} (?:pe|par|pr|per|mein|me|mai) ~ (?:bhej|deliver|dena|dedo|laana|lao|aana|aao)+
    | {_AN_OFFICE} (?:pe|par|pr|per|mein|me|mai) ~ de do | bhej+ - {_AN_OFFICE} (?:pe|par|mein|me)
    | {_AN_OFFICE} room ~ (?:bhej|deliver|dena|dedo|laana|lao)+
    | (?:ऑफिस|दफ्तर|दुकान|हॉस्टल|कॉलेज) के (?:पते|एड्रेस) (?:पर|पे)
    | {_AN_OFFICE} bhej+ | (?:to|at) (?:my |a )?{_KIN}s? (?:house|home|place|flat)
    | (?:{_KIN}|dost|bhai|maa) ke (?:ghar|yahan|yaha) ~ (?:bhej|deliver|dena|dedo|de)+
    | (?:ऑफिस|दफ्तर|दुकान|हॉस्टल|कॉलेज) भेज+
    | (?:dusr|doosr|dusar|nay|naey|alag)+ (?:address|adress|pate|pata|ghar|jagah|location|flat)
    | (?:ghar|makaan|makan|flat|address|pata) - (?:badal|change|shift|chenj)+
    | (?:shift|move) (?:ho|kar|kr) +
    | (?:ऑफिस|दफ्तर|दुकान|हॉस्टल|कॉलेज) (?:में|पर|पे) ~ (?:भेज|डिलीवर|देना|लाना|लाओ|आना|आओ)+
    | (?:ऑफिस|दफ्तर|दुकान|हॉस्टल|कॉलेज) (?:में|पर|पे) ~ (?:दे|ला) + | शिफ्ट (?:हो|कर) +
    | (?:दूसर|दुसर|नए|नये|नया|अलग)+ (?:पते|पता|एड्रेस|घर|जगह|मकान) | घर - (?:बदल|शिफ्ट|चेंज)+
    | (?:पता|एड्रेस) - (?:बदल|चेंज)+
    | (?:office|aapees|aafees|kadai|hostel|college)(?:ukku|kku|ku|la)? ~ (?:anupp|kondu|deliver)+
    | (?:office|aapees|aafees|kadai|hostel|college)(?:ukku|kku|ku|la)? ~ (?:kudu|kodu|vaanga)+
    | (?:vera|vaera|veru|pudhu|puthu|innoru) (?:address|adress|edam|idam|edath|idath|veed|veet)+
    | (?:veedu|address|mugavari|idam|edam) - (?:maari|maaritt|maathi|maatha|maathu|shift)+
    | shift (?:aagi|aayi|panni)+
    | (?:ஆபீஸ்|ஆஃபீஸ்|ஆபிஸ்|அலுவலக|கடை|ஹாஸ்டல்|காலேஜ்)+ ~ (?:அனுப்|கொண்டு|டெலிவரி|குடு|கொடு|வாங்க)+
    | (?:வேற|வேறு|புது|புதிய|இன்னொரு) (?:அட்ரஸ|அட்ரெஸ|முகவரி|இடத|இடம|வீடு|வீட்ட)+
    | (?:வீடு|முகவரி|அட்ரஸ்|இடம்) - (?:மாறி|மாத்தி|மாத்த|மாத்து|மாற்ற|ஷிப்ட்|ஷிஃப்ட்)+
    """
)
# "I certainly do not want it delivered", "I did not get your call"
_NOT_THIS_PARCEL = _any(rf"{_A_MESSAGE} | (?:want|wants|need|needs|like|if|will|until|till)")
_LEFT_THE_PLACE = _any(
    """(?:dont|not|no longer) (?:live|stay|living|staying) - (?:there|here|anymore|any more)
    | (?:wahan|vahan|wahaan|yahan|waha|yaha) (?:ab |pe |par )?(?:nahi|nahin|nhi) (?:reh|rah)+
    | (?:वहां|यहां) (?:अब |पर )?(?:नहीं|नही) रह+
    | (?:anga|inga|andha veetla|அங்க|இங்க) (?:ippo |இப்போ )?(?:illa|illai|இல்ல|இல்லை)"""
)
# "Dusri jagah se le liya", "I bought it from another place"
_FROM = _any(
    """from | (?:jagah|jaga|dukaan|dukan|shop|जगह|दुकान) se | (?:जगह|दुकान) से
    | (?:edathu|idathu|kadai)+la (?:vaang|vang)+ | (?:இடத்துல|கடைல|கடையில) வாங்+"""
)
_SOMEONE = "(?:someone|somebody|anyone|anybody)"
_HINDI_KIN = (
    "(?:पत्नी|पति|मम्मी|मां|माँ|पापा|पिता|पिताजी|भाई|बहन|बेटा|बेटे|बेटी|वाइफ|भाभी|दादी|घरवाले|घरवालों|घर वाले)"
)
_TAMIL_KIN = "(?:amma|appa|akka|thambi|thangachi|wife|husband|manaivi|kanavar|paiyan|ponnu)"
_SOMEONE_ELSE_TAKES_IT = _any(
    rf"""(?:{_KIN}|{_SOMEONE}) ~ (?:take|collect|receive|accept|there|home|pick)
    | (?:give|hand|handover|deliver) ~ to (?:my |our )?{_KIN}
    | (?:give|hand|handover|deliver)+ ~ {_KIN}
    | {_KIN} ~ (?:le leg+|le leng+|lega|legi|lenge|lengi|receive kar+)
    | {_KIN} ~ (?:rahega|rahegi|rahenge|hoga|hogi|honge|hai|hain)
    | (?:{_KIN}|maa|bhai) ko (?:de +|dena|dedo|pakda+) | maa le leg+ | bhai le leg+
    | (?:mera|mere) bhai ~ (?:le leg+|lega|rahega|hoga)
    | ghar (?:pe|par|mein|me) koi ~ (?:rahega|hoga)
    | {_HINDI_KIN} ~ (?:ले लें?ग+|लेगा|लेगी|रहेंगे|रहेगी|रहेगा)
    | घर (?:पर|पे|में) {_HINDI_KIN} (?:है|हैं|होंगे|होंगी|होगा|होगी)
    | (?:veetla|veetula|veettula) (?:yaara|yara|yaaraa)(?:vadhu|vathu|chum) iruppa+
    | {_HINDI_KIN} को (?:दे +|देना|दीजिए|दीजिएगा)
    | घर (?:पर|पे|में) कोई ~ (?:रहेगा|होगा)
    | {_TAMIL_KIN} - (?:kitta|kitte|kita) (?:kudu|kodu|thaa)+
    | {_TAMIL_KIN} ~ (?:vaanguv|vaangip|vangip|vaangik|iruppa)+
    | (?:அம்மா|அப்பா|அக்கா|தம்பி|தங்கச்சி|மனைவி|கணவர்|பையன்|பொண்ணு) - கிட்ட (?:குடு|கொடு|தா)+
    | (?:அம்மா|அப்பா|அக்கா|தம்பி|தங்கச்சி|மனைவி|கணவர்|பையன்|பொண்ணு) ~ (?:வாங்குவ|வாங்கிப்|வாங்கிக்|இருப்ப)+
    | (?:வீட்ல|வீட்டுல|வீட்டில்) யாராவது (?:இருப்ப|வாங்குவ)+
    """
)
_NEVER_CAME = _any(
    """(?:not|didnt|havent|hasnt|never) ~ (?:received|receive|got|get|arrived|delivered)
    | (?:not|didnt|havent|hasnt|never) ~ (?:come|reached)
    | (?:nobody|no one|none) ~ (?:gave|delivered|brought|came)
    | waiting for (?:the |my |this )?(?:parcel|order|package|delivery|courier)
    | (?:nahi|nahin|nhi) - (?:mila|mili|aaya|aayi|pahuncha|pahunchi) | (?:mila|aaya) (?:nahi|nhi)
    | (?:नहीं|नही) - (?:मिला|मिली|आया|आयी|आई|पहुंचा) | (?:मिला|आया) (?:नहीं|नही)
    | (?:kid|ked)aikk?a(?:la|lai|lae|laye|villai) | vara(?:la|lai|lae|laye|villai)
    | (?:கிடைக்கல|கிடைக்கலை|கிடைக்கவில்லை|வரல|வரலை|வரவில்லை)"""
)
_CLAUSES = re.compile(r"[,.;:!?\n]+|(?<!\S)(?:but|lekin|par abhi|लेकिन|ஆனா|ஆனால்|aana)(?!\S)")


_ASKS = re.compile(
    r"^(?:is|are|was|were|did|do|does|has|can|could|will|would)(?!\S)|(?<!\S)(?:kya|क्या)(?!\S)"
)
# The "na" in "koi na koi" is no "not".
_SOMEBODY = re.compile(r"(koi|कोई) (?:na|ना|न) (?:koi|कोई)")


def _clauses(text: str) -> list[str]:
    whole = _SOMEBODY.sub(r"\1", fold(text))
    return [" ".join(split_words(part)) for part in _CLAUSES.split(whole)]


def _is_for_a_person(clause: str) -> bool:
    found = _FOR_A_PERSON.search(clause)
    if found is None:
        return False
    # "Damage nahi hai" is fine. "It was damaged so I did not take it" is not.
    next_word = clause[found.end() :].split()[:1]
    return not _NOT.search(" ".join([clause[: found.end()], *next_word]))


def what_they_tell(text: str) -> Story | None:
    clauses = _clauses(text)
    if any(map(_WRONG_NUMBER.search, clauses)):
        return Story.WRONG_NUMBER
    asks = "?" in text or any(map(_ASKS.search, clauses))
    if not asks and any(
        _HAS_IT.search(c) and not (_NOT.search(c) or _NOT_THE_PARCEL.search(c)) for c in clauses
    ):
        return Story.HAS_IT
    if any(map(_LEFT_THE_PLACE.search, clauses)) or any(
        _ANOTHER_PLACE.search(c) and not (_NOT.search(c) or _FROM.search(c)) for c in clauses
    ):
        return Story.ANOTHER_PLACE
    if any(map(_is_for_a_person, clauses)):
        return Story.FOR_A_PERSON
    if any(_SOMEONE_ELSE_TAKES_IT.search(c) and not _NOT.search(c) for c in clauses):
        # "Can someone else collect it?" is a question that we have no rule for.
        return Story.FOR_A_PERSON if asks else Story.SOMEONE_ELSE_TAKES_IT
    if not asks and any(_NEVER_CAME.search(c) and not _NOT_THIS_PARCEL.search(c) for c in clauses):
        return Story.NEVER_CAME
    return None


# --- a day that is far away --------------------------------------------------------------

_NUMBERS = {
    word: number
    for number, words in {
        1: "a an one ek oru एक ஒரு",
        2: "two do rendu couple दो ரெண்டு இரண்டு",
        3: "three teen moonu तीन மூணு மூன்று",
        4: "four chaar char naalu चार நாலு நான்கு",
        5: "five paanch panch anju पांच அஞ்சு ஐந்து",
        6: "six chhe che aaru छह ஆறு",
        7: "seven saat ezhu सात ஏழு",
        8: "eight aath ettu आठ எட்டு",
        10: "ten das dus pathu patthu दस பத்து",
        15: "fifteen pandrah padhinanju पंद्रह பதினஞ்சு",
    }.items()
    for word in words.split()
}
_NUMBER = rf"(?:\d{{1,2}}|{'|'.join(_NUMBERS)})"
_DAYS, _WEEKS, _MONTHS = (
    "(?:day|days|din|दिन|naal|naalu|naalukku|நாள்|நாளு|நாட்கள்)",
    "(?:week|weeks|hafte|hafta|hafton|हफ्ते|हफ्ता|सप्ताह|vaaram|varam|வாரம்|வாரத்துக்கு)",
    "(?:month|months|mahine|mahina|महीने|महीना|maasam|masam|மாசம்|மாதம்)",
)
_AFTER = (
    "(?:baad|later|kazhichu|kazichu|aprom|appuram|piragu|pinnadi|बाद|கழிச்சு|கழித்து|அப்புறம்|பிறகு)"
)
_NEXT = "(?:next|coming|agle|agla|adutha|aduththa|अगले|अगला|அடுத்த)"
_WAITS = [
    (re.compile(rf"(?<!\S)(?:after|in) (?:a )?({_NUMBER}) (?:of )?{unit}(?!\S)"), days)
    for unit, days in ((_DAYS, 1), (_WEEKS, 7), (_MONTHS, 30))
] + [
    (re.compile(rf"(?<!\S)({_NUMBER}) {unit} (?:ke |के )?{_AFTER}(?!\S)"), days)
    for unit, days in ((_DAYS, 1), (_WEEKS, 7), (_MONTHS, 30))
]
_NEXT_WEEK = re.compile(rf"(?<!\S){_NEXT} {_WEEKS}(?!\S)")
_NEXT_MONTH = re.compile(rf"(?<!\S){_NEXT} {_MONTHS}(?!\S)")
_WEEKEND = re.compile(r"(?<!\S)(?:weekend|weekends|வீக்கெண்ட்|वीकेंड)(?!\S)")
_SATURDAY = 5
_ELSEWHERE = (
    "(?:bahar|baahar|gaon|gaanv|veliyoor|veliya|oorla|oorukku|बाहर|गांव|வெளியூர்|வெளிய|ஊர்ல|ஊருக்கு)"
)
_NOT_THEN = _any(
    """(?:not|cant|wont|dont|away|travelling|traveling|out|busy|nahi|nahin|nhi|bahar|नहीं|बाहर)
    | (?:illa|illai|mudiyaadhu|mudiyathu|veliya|veliyoor|oorla|இல்ல|இல்லை|முடியாது|வெளியூர்|வெளிய)"""
)


_GONE = "(?:away|out|travelling|traveling|busy|not|going|gone)"
_SOME = r"(?:\S+ ){0,3}?"
_AWAY_FOR = [
    (re.compile(pattern.replace("UNIT", unit)), days)
    for unit, days in ((_DAYS, 1), (_WEEKS, 7), (_MONTHS, 30))
    for pattern in (
        rf"(?<!\S){_GONE} {_SOME}for ({_NUMBER}) UNIT(?!\S)",
        rf"(?<!\S)({_NUMBER}) UNIT (?:(?:ke|tak|के|तक) (?:liye |लिए )?)?{_SOME}{_ELSEWHERE}",
    )
]


def far_day(text: str, today: date) -> date | None:
    """ "Next week", "10 din baad", "on the weekend". The courier may not come so late, and then
    the customer gets the last day that is possible to choose."""
    for words in _clauses(text):
        for pattern, days in _AWAY_FOR:
            if found := pattern.search(words):
                return _days_from(today, found[1], days)
        if _NOT_THEN.search(words):
            continue
        for pattern, days in _WAITS:
            if found := pattern.search(words):
                return _days_from(today, found[1], days)
        if _NEXT_WEEK.search(words):
            return today + timedelta(days=7 - today.weekday())
        if _NEXT_MONTH.search(words):
            return today + timedelta(days=30)
        if _WEEKEND.search(words):
            return today + timedelta(days=max(_SATURDAY - today.weekday(), 0))
    return None


def _days_from(today: date, said: str, days: int) -> date | None:
    number = int(said) if said.isdigit() else _NUMBERS[said]
    return today + timedelta(days=number * days) if number else None


# --- one of two days, and an absence with an end ------------------------------------------

_OR = frozenset(split_words(fold("or ya either illana alladhu illati या இல்லனா அல்லது இல்லாட்டி")))
_AWAY = _any(
    """(?:out|away|travelling|traveling|travel|station|town|village|busy|unavailable|not|wont|back)
    | (?:bahar|baahar|gaon|gaanv|nahi|nahin|nhi|safar|बाहर|गांव|नहीं|सफर)
    | (?:veliya|veliyoor|oorla|oorukku|illa|illai|irukka+|வெளியூர்|வெளிய|ஊர்ல|ஊருக்கு|இல்ல|இருக்க+)"""
)


_TELLS_US_LATER = _any(
    """(?:will|ll|shall) (?:tell|confirm|inform|let) | let (?:you|u) know | not (?:sure|decided)
    | (?:bata|bol) (?:dunga|dungi|denge|deta|deti|doonga|doongi) | bata(?:unga|ungi|enge)
    | (?:बता|बोल) (?:दूंगा|दूंगी|देंगे|दूँगा|दूँगी) | बताऊंगा | बताऊंगी | बताएंगे
    | (?:solren|solluren|solrom|solreno|solluvom) | (?:சொல்றேன்|சொல்லுறேன்|சொல்றோம்|சொல்கிறேன்)"""
)


def leaves_us_the_choice(text: str) -> bool:
    """ "Thursday or Friday": either is fine for them. Not if they still have to decide."""
    clauses = list(_clauses(text))
    if "?" in text or any(map(_TELLS_US_LATER.search, clauses)):
        return False
    for words in map(str.split, clauses):
        for at in (i for i, word in enumerate(words) if word in _OR):
            if _has_time(words[max(at - 3, 0) : at]) and _has_time(words[at + 1 : at + 4]):
                return True
    return False


def _has_time(words: list[str]) -> bool:
    return any(map(is_time_word, meanings(words)))


def is_away(text: str) -> bool:
    """ "Out of town till Friday". "Send it by Friday" has no such word."""
    return any(map(_AWAY.search, _clauses(text)))
