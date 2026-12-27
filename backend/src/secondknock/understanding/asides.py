"""Messages that ask for nothing: "wait, I will tell you later", "I am out of station".

They count only if the whole message says so. "Busy now, bring it in the evening" has a wish, and
"don't wait" is something else, so one word that is not in the lists below ends it. A day belongs
to the promise and not to the parcel only beside a word for telling: "kal bataunga".
"""

import re

from secondknock.contracts import Aside
from secondknock.understanding.indic_forms import after_work
from secondknock.understanding.who_ordered import says_somebody_else_did, says_who_ordered
from secondknock.understanding.words import (
    TIME_WORDS,
    fold,
    folded_set,
    meaning_of,
    split_words,
)

# Phrases with a "no" or a "give" in them. They become one word, so that no list needs a bare
# "not", and "don't wait" stays out.
_PHRASES = tuple(
    (re.compile(rf"(?<!\S)(?:{pattern})(?!\S)"), f" {word} ")
    for word, pattern in (
        ("later", r"some other time|some time later|after some time|in some time|in a while"),
        ("hold", r"hold on|hang on"),
        ("unsure", r"not sure|(?:dont|do not|didnt) know|(?:havent|have not|not) decided"),
        ("unsure", r"maybe|may be|perhaps|shayad|let me see|शायद"),
        ("unsure", r"no idea|cant (?:say|tell)(?: (?:now|yet))?|let us see|lets see"),
        ("unsure", r"(?:pata|malum|maloom|maalum) (?:nahi|nahin|nhi|nai)"),
        ("unsure", r"(?:nahi|nahin|nhi|nai) (?:pata|malum|maloom|maalum)"),
        ("unsure", r"(?:पता|मालूम) (?:नहीं|नही)|(?:नहीं|नही) (?:पता|मालूम)"),
        ("later", r"not (?:right )?now|not yet"),
        # "Abhi nahi chahiye" is about the parcel.
        ("later", r"(?:abhi|अभी) (?:nahi|nahin|nhi|nai|नहीं|नही)(?! (?:chahiye|चाहिए))"),
        ("tell", r"(?:let|lets) (?:you|u) know|get back(?: to (?:you|u))?|come back to (?:you|u)"),
        ("check", r"let me|i (?:have|need) to|i must|have to"),
        (
            "minute",
            r"give me (?:a|a few|some|one|two|five|ten|\d+) (?:min(?:ute)?s?|moment|sec(?:ond)?s?)",
        ),
        ("minute", r"(?:need|give me|give|want) (?:(?:some|a little|little|more|a bit of) )?time"),
        (
            "minute",
            r"(?:thoda|thodi|kuch|kuchh|aur|थोड़ा|थोडा|कुछ|और) (?:time|waqt|samay|टाइम|वक्त|समय)",
        ),
        # They wait for the parcel, and do not ask us to wait.
        (
            "waiting-for-it",
            r"(?:wait|intezaar|intezar|intjar) (?:karunga|karungi|karenge|karta|karti|rahega|hai"
            r"|kar raha|kar rahi|kar rahe|kr raha|kr rahi|krunga|krungi)",
        ),
        ("minute", r"(?:konjam|koncham|கொஞ்சம்) (?:time|neram|டைம்|நேரம்)"),
    )
)

# Any of these alone makes the message a "not now".
_WAIT = folded_set(
    """
    wait hold later unsure minute minutes min mins moment second seconds sec secs
    think thinking check checking busy driving meeting
    ruko rukiye rukiyega ruk rukna rukein thehro thahro theharo thahriye thahar
    minat mint sochne sochna sochta sochti sochte sochenge sochunga sochungi soch
    puchna poochna puchhna poochhna
    रुको रुकिए रुकिये रुक रुकना ठहरो ठहरिए मिनट मिनिट सेकंड सोचने सोचना सोचता सोचती सोचेंगे सोच
    पूछना बिजी व्यस्त मीटिंग
    irunga iru nillunga nimisham nimidam nimisam yosikanum yosikkanum yosichu yosikiren
    yosikkiren kekanum kekkanum theriyala theriyalai theriyadhu theriyathu velaiya velaila
    இருங்க இருங்கள் நில்லுங்க நிமிஷம் நிமிடம் யோசிக்கணும் யோசிச்சு யோசிக்கிறேன் கேக்கணும்
    கேட்கணும் தெரியல தெரியலை தெரியாது பிஸி பிஸியா மீட்டிங்
    """
)
# "I will tell you" in one word. "Batao" is no such word: it asks us.
_I_TELL = folded_set(
    """
    batata batati batate btata btati bataunga bataungi btaunga batayenge batadunga
    bolta bolunga bolungi bolte dekhta dekhti dekhte dekhenge dekhunga dekhungi
    बताता बताती बताते बताऊंगा बताऊंगी बताएंगे बताएँगे बोलता बोलूंगा देखता देखते देखेंगे
    solren solluren sollren solgiren solgren solven solluven sollrom paakren paakuren paakalam
    சொல்றேன் சொல்கிறேன் சொல்லுறேன் சொல்வேன் சொல்லுவேன் பாக்கறேன் பார்க்கிறேன் பாக்கலாம்
    """
)
# "Confirm" alone is a yes. It is a promise only beside "will", or beside "later".
_MAY_TELL = folded_set("tell inform confirm reply message msg text update bata bol बता बोल")
_WILL = folded_set("will shall dunga dungi denge deta deti dete karunga karungi दूंगा दूंगी देंगे देता देती")
# Who is asked, and small words.
_BESIDE = folded_set(
    """
    i im am me my you u we us it a an the one two five ten few just only bit so and then to at in
    with by on for of some more will shall ill ok okay okk k yes haan han haa ha hmm hm mm oh
    please pls plz sorry sir madam maam now right still yet today while time once after first
    ask asking wife husband mother father mom mum dad parents family brother sister home house
    office work someone everyone going need want have not_sure but lekin magar
    mai main mein me mera meri mere hum ham hame mujhe zara thoda thodi thode der ek 1 2 5 10 15
    20 30 do dijiye de dedo chahiye lagega padega padegi abhi aabhi baad badme bad ji bhai bhaiya
    yaar acha accha achha theek thik hu hun hoon hoo h hai hain ho raha rahi rahe hua ke ki ka ko
    kar karke kr krke karta karti karte karunga karungi karenge lun lu loon leta leti lete se pe
    par puch pooch puchh poochh puchke puchkar poochkar sochke sochkar dekh dekhke dekhkar
    ghar gharwalo gharwalon walo walon biwi patni pati mummy mumma maa papa beta sab unse usse
    office kaam gaadi gadi chala chalate jaldi dunga dungi denge deta deti dete ghante ghanta
    hour hours baat
    मैं मे में मेरी मेरे हम मुझे ज़रा जरा थोड़ा थोड़ी थोड़े देर एक दो दीजिए दे चाहिए लगेगा पड़ेगा
    अभी बाद जी भाई यार अच्छा ठीक हूँ हूं हैं है हो रहा रही रहे के की का को कर करके करता करती से पे पर
    पूछ पूछकर पूछके सोचकर सोचके देख देखकर घर वालों बीवी पत्नी पति मम्मी मां माँ पापा सब उनसे
    ऑफिस काम गाड़ी चला दूंगा दूंगी देंगे देता देती घंटे घंटा हाँ हां प्लीज सर मैडम बात
    naan na nan enga en oru konjam koncham konjo ippo ipo ippa apram apuram appuram aprom piragu
    pinnadi seri sari sir anna akka thambi ah aa la le ku iruken irukken irukkiren irukkom pannunga
    pannuren panren pannitu pannittu panni kettu kettutu veetla veettula vela velai amma appa
    kitta kudunga venum vandi otti otitu
    நான் என் ஒரு கொஞ்சம் இப்போ இப்ப அப்புறம் அப்பறம் பிறகு பின்னாடி சரி அண்ணா அக்கா இருக்கேன்
    இருக்கிறேன் பண்ணுங்க பண்றேன் பண்ணி கேட்டு வீட்ல வீட்டுல வேலை வேலைல அம்மா அப்பா கிட்ட குடுங்க
    கொடுங்க வேணும் வண்டி ஆமா dhaan dhan than thaan தான்
    """
)
# When they will tell us. Beside "wait" alone this may be a wish: "wait, tomorrow evening".
_WHEN = folded_set(
    """
    soon tomorrow tonight morning afternoon evening night noon by until till
    kal parso aaj subah dopahar shaam sham shyam raat tak
    कल परसों आज सुबह दोपहर शाम रात तक
    naalaikku nalaikku naalaiku nalaiku naalai innaikku innaiku kaalaila kalaila saayangalam
    sayangalam saayandhram madhiyam
    நாளைக்கு நாளை இன்னைக்கு இன்று காலைல சாயங்காலம் மதியம்
    """
)
# "Later" alone, and "in a while" in Hindi and Tamil.
_LATER = folded_set("baad badme बाद apram apuram appuram aprom piragu அப்புறம் அப்பறம் பிறகு")
_WITH_A_DAY = folded_set("hi din tarikh baje tarikhko only")
_LONGEST = 14


_NOW = r"(?:abhi|now|right now|currently|at the moment|ippo|ippa|अभी|இப்போ|இப்ப)"
_SOFTLY = (
    r"(?:sorry|actually|sir|madam|bhai|bhaiya|ji|ok|okay|hi|hello|no|nahi|haan|yes|i think|but"
    r"|oh|so|because|acha|accha|achha|arre|are|kyunki|kyuki|अच्छा|अरे|क्योंकि"
    r"|सॉरी|सर|भाई|जी|नहीं|हाँ|हां)"
)
_ME = (
    r"(?:i am|i m|im|we are|am|i will be|main|mai|mein|me|mei|hum|ham|hum log|naan|nan|na|naanga"
    r"|मैं|मै|हम|हम लोग|நான்|நாங்க|நாங்கள்)(?: (?:to|तो))?"
)
_BE = r"(?:hu|hun|hoon|hoo|h|hai|hain|hua hu|hua hoon|हूँ|हूं|हैं|है)"
_IN = r"(?:me|mein|mai|main|m|pe|par|p|में|मे|पर|पे)"
_SOMEWHERE = (
    r"(?:office|offc|ofc|work|hospital|college|school|market|class|village|native|hometown|kaam"
    r"|duty|shaadi|shadi|gaon|gaav|gaanv|gao|safar|train|bazaar|bazar|dukaan"
    r"|ऑफिस|ऑफ़िस|आफिस|दफ्तर|काम|हॉस्पिटल|अस्पताल|गांव|गाँव|शादी|बाजार|ट्रेन|सफर)"
)
_HOME_IN_HINDI = rf"(?:(?:ghar|घर) {_IN})"
_HOME_IN_TAMIL = r"(?:veetla|veettula|veetula|veettla|வீட்ல|வீட்டுல|வீட்டில்)"
_NONE_IN_HINDI = r"(?:nahi|nahin|nhi|nai|नहीं|नही)"
_NONE_IN_TAMIL = r"(?:illa|illai|ille|illaye|illeenga|illanga|இல்ல|இல்லை|இல்லைங்க|இல்லங்க)"
_I_AM_IN_TAMIL = r"(?:iruken|irukken|irukkiren|irukkom|irukom|irukenga|இருக்கேன்|இருக்கிறேன்|இருக்கோம்)"


def _whole(*ways: str) -> re.Pattern[str]:
    before, after = rf"(?:(?:{_SOFTLY}|{_NOW}) )*", rf"(?: (?:{_SOFTLY}|{_NOW}))*"
    return re.compile(rf"{before}(?:{'|'.join(ways)}){after}")


_AWAY = _whole(
    rf"(?:{_ME} )?(?:{_NOW} )?(?:not (?:at |in )?(?:my )?(?:home|house|town|city|available|there)"
    r"|out of (?:station|town|city)|outside|away(?: from home)?|travelling|traveling"
    r"|on (?:a )?(?:leave|vacation|holiday|trip))",
    rf"{_ME} (?:{_NOW} )?(?:out|(?:at|in) (?:the |my |a )?{_SOMEWHERE})",
    r"(?:(?:i|we) )?(?:will not|wont|cant|cannot) be (?:at )?(?:home|there|available)"
    r"|(?:nobody|no one|noone) will be (?:at )?(?:home|there|available)",
    rf"(?:{_ME} )?{_HOME_IN_HINDI} (?:(?:koi|कोई) )?{_NONE_IN_HINDI}"
    r" (?:rahunga|rahungi|rahenge|hounga|hoga|honge|milunga|milungi|रहूंगा|रहूंगी|रहेंगे|होगा)",
    # The day that we showed does not suit them.
    r"(?:(?:i|we) )?(?:cant|cannot|can not)(?: (?:do it|make it))?(?: (?:that|on that) day)?",
    rf"(?:(?:us din|kal|tab) )?{_NONE_IN_HINDI} ho (?:payega|paega|paayega|sakta|sakega|paunga)",
    rf"(?:{_ME} )?(?:busy (?:(?:on )?that day|then)|(?:us din|tab) (?:busy|bahar) {_BE})",
    rf"(?:(?:kal|us din|tab|aaj|parso) )?(?:(?:meri|mera|ghar me|ghar mein) )?"
    r"(?:shaadi|shadi|exams?|function|duty|match|puja|pooja|interview|paper"
    rf"|party|sagai|mundan|operation|surgery|viva|flight) {_BE}(?: (?:kal|us din))?",
    rf"not this week|(?:is|iss|इस) (?:hafte|week|हफ्ते) {_NONE_IN_HINDI}",
    r"at work|(?:there is |theres )?(?:nobody|no one|noone) (?:is )?(?:at )?(?:home|there)",
    rf"(?:{_ME} )?(?:{_NOW} )?{_HOME_IN_HINDI} (?:{_NOW} )?(?:(?:koi|कोई) )?(?:{_NONE_IN_HINDI}"
    rf"(?: {_BE})?|{_BE} {_NONE_IN_HINDI})",
    rf"(?:{_ME} )?(?:{_NOW} )?(?:out of station|(?:(?:ghar|shehar|sheher|city|घर|शहर) (?:se|से) )?"
    rf"(?:bahar|baahar|bahr|बाहर)|{_SOMEWHERE} {_IN})(?: (?:gaya|gayi|gaye|aaya|aayi|गया|गई|आया))?"
    rf" {_BE}",
    rf"(?:{_ME} )?(?:gaon|gaav|gaanv|village|गांव|गाँव) (?:gaya|gayi|aaya|aayi|गया|गई|आया) {_BE}",
    rf"(?:{_ME} )?(?:{_NOW} )?(?:{_HOME_IN_TAMIL}|oorla|oorula|ஊர்ல|ஊரில்)"
    rf" (?:(?:yaarum|yarum|yaaru|யாரும்) )?{_NONE_IN_TAMIL}",
    rf"(?:{_ME} )?(?:{_NOW} )?(?:veliya|veliye|veliyoorla|veliyurla|velila|வெளிய|வெளியே|வெளில"
    rf"|வெளியூர்ல|(?:office|ofc|velai|hospital|ஆபீஸ்|ஆபிஸ்|வேலை)(?: ?(?:la|le|ல|யில)))"
    rf" {_I_AM_IN_TAMIL}",
)
_WAS_IN_HINDI = r"(?:tha|thi|the|था|थी|थे)"
_WAS = (
    rf"(?:{_WAS_IN_HINDI}|irundhuchu|irundhuchi|irundhudhu|irunthuchu|aayiduchu|இருந்துச்சு|ஆயிடுச்சு)"
)
_MY = r"(?:my|the|mera|mere|hamara|ennoda|en|मेरा|மை|என்னோட|என்)"
_PHONE = r"(?:phone|mobile|fone|cell|फोन|मोबाइल|போன்|மொபைல்)"
_OFF = (
    r"(?:(?:switch|switched|turned) ?off(?: la)?|off(?: la)?|band|bandh"
    r"|silent(?: (?:mode|pe|par|mein|me|la))*|dead|discharged?|charge nahi"
    r"|not reachable|busy|ring nahi hua|बंद|साइलेंट(?: पर)?|स्विच ऑफ|ऑफ"
    r"|ஆஃப்(?:ல)?|சைலண்ட்(?:ல)?|ஸ்விட்ச் ஆஃப்)"
)
_HEARD = _whole(
    # At home, or why they were not.
    rf"(?:{_ME} )?(?:{_NOW} )?(?:at |in )?(?:my )?home",
    rf"(?:{_ME} )?(?:{_NOW} )?{_HOME_IN_HINDI} (?:(?:hi|ही) )?"
    rf"(?:{_BE}|{_WAS_IN_HINDI}(?: (?:us din|us time|pura din|poora din|din bhar))?)",
    rf"(?:{_ME} )?(?:{_NOW} )?{_HOME_IN_TAMIL} (?:(?:than|dhaan|thaan|dhan|தான்) )?"
    rf"{_I_AM_IN_TAMIL}",
    r"(?:i|we) (?:was|were|wasnt|werent) (?:not )?(?:(?:at|in) )?(?:the |my |a )?(?:home|out"
    r"|outside|away|busy|sleeping|asleep|travelling|traveling|driving|available|meeting"
    rf"|{_SOMEWHERE})"
    r"(?: (?:then|that time|at that time|yesterday|today))?",
    rf"(?:{_ME} )?(?:(?:us time|tab|उस समय|तब) )?"
    rf"(?:{_HOME_IN_HINDI} (?:(?:koi|कोई) )?{_NONE_IN_HINDI}"
    rf"|bahar|baahar|बाहर|busy|{_SOMEWHERE} {_IN}|(?:so|सो) (?:raha|rahi|रहा|रही)) {_WAS_IN_HINDI}",
    rf"(?:{_ME} )?(?:veliya|veliye|velila|வெளிய|வெளியே) (?:irundhen|irunthen|irundom|இருந்தேன்)",
    # The phone.
    rf"(?:{_MY} )?{_PHONE} (?:(?:was|is|had|got|went) )?(?:on )?{_OFF}"
    rf"(?: {_WAS}| {_BE}| gaya {_WAS})?",
    rf"(?:{_MY} )?(?:network|signal|battery|balance|charge|नेटवर्क|बैटरी)"
    rf" (?:{_NONE_IN_HINDI}|{_NONE_IN_TAMIL}|khatam|issue|problem|(?:was )?(?:low|dead|down))"
    rf"(?: {_WAS}| {_BE})?",
    r"(?:there was )?no (?:network|signal)(?: (?:there|here|that time))?",
    r"(?:i )?(?:missed|(?:didnt|did not|couldnt|could not)"
    r" (?:see|hear|notice|pick|take|attend|answer))"
    r" (?:up )?(?:(?:the|your|his|that|a) )?(?:call|calls|phone)(?: up)?",
    rf"(?:{_ME} )?(?:call|phone|कॉल|फोन) (?:(?:miss|मिस) (?:ho|हो) (?:gaya|gayi|गया|गई)"
    rf"|{_NONE_IN_HINDI} (?:utha|उठा) (?:paya|payi|saka|saki|पाया|पाई|सका|सकी)"
    rf"|(?:utha|उठा) {_NONE_IN_HINDI} (?:paya|payi|saka|saki|पाया|पाई|सका|सकी))(?: {_WAS})?",
    # "You decide", which names no day.
    r"(?:its |it is )?(?:as you (?:wish|like|say|want|please)|up to you|your (?:wish|choice|call))",
    r"(?:you|u) (?:can )?(?:decide|choose|pick|select|tell)",
    r"(?:aap|ap|aap log|tum|आप|तुम) (?:(?:hi|khud|ही|खुद) )?"
    r"(?:dekh|bata|decide|soch|देख|बता|डिसाइड) (?:kar )?"
    r"(?:lo|lena|do|dena|lijiye|dijiye|karo|kar lo|लो|लेना|दो|देना|लीजिए|दीजिए|करो|कर लो)",
    r"(?:jaisa|jaise|जैसा|जैसे) (?:aap|ap|aapko|apko|आप|आपको) "
    r"(?:chahe|chahen|theek lage|thik lage|sahi lage|kahe|kahen|bole|चाहें|ठीक लगे|सही लगे|कहें)",
    r"(?:neengale|neenga|ungal|நீங்களே|நீங்க) (?:sollunga|paathukonga|decide pannunga|mudivu pannunga"
    r"|பாத்துக்கோங்க|முடிவு பண்ணுங்க)",
    # Who refused it, and that it was a mistake.
    r"(?:(?:my|the|a|our) )?(?:i|we|mother|mom|mummy|father|dad|papa|wife|husband|son|daughter"
    r"|brother|sister|family|guard|watchman|neighbou?r|maid|someone(?: else)?|somebody(?: else)?)"
    r" (?:has |had |have )?(?:refused|rejected)(?: (?:it|the parcel|by mistake))*",
    r"(?:refused|rejected) by mistake|it was (?:refused )?by mistake",
    r"(?:(?:meri|mere|mera|ghar)? ?(?:mummy|maa|papa|biwi|pati|wife|husband|bhai|behen|beta|beti"
    r"|guard|watchman|gharwalo|gharwalon|ghar walo|ghar walon|kisi aur|kisi|bachche|bachcho|maine"
    r"|मम्मी|पापा|गार्ड|घरवालों|मैंने|किसी)(?: (?:ne|ने))? )?(?:(?:galti|galati|गलती) (?:se|से) )?"
    r"(?:mana|refuse|reject|मना|रिफ्यूज) (?:kar|kr|कर) (?:diya|diye|di|दिया)(?: (?:tha|था))?",
    # What they did not like. Whether they want it is still our question.
    r"(?:(?:the|its|iska|iski|is ka|is ki|इसका|इसकी) )?"
    r"(?:quality|price|rate|colou?r|क्वालिटी|कलर|रेट|प्राइस)"
    r" (?:(?:is|was|bahut|bohot|very|too|so|बहुत) )*"
    r"(?:not (?:good|right|ok)|bad|poor|wrong|high|costly|small|big|kharab|zyada|jyada|galat"
    r"|mehenga|mehnga|chota|bada|(?:theek|thik|sahi|acha|accha|achhi|acchi) nahi"
    r"|खराब|ज़्यादा|ज्यादा|गलत|महंगा|छोटा|बड़ा)"
    rf"(?: (?:{_BE}|{_WAS_IN_HINDI}))?",
    r"(?:please |pls )?(?:dont be late|come on time|be on time)(?: (?:please|pls))?",
    r"(?:late|der) (?:mat|na) (?:karna|hona|aana)|(?:time|samay) (?:pe|par|se) (?:aana|aa jana)",
    r"hmm+|hm|oh|ohh|oho|acha|accha|ok so|i see|i understand|samajh (?:gaya|gayi)|हम्म|ம்ம்",
)
_MONEY = r"(?:cash|kaish|nakad|paisa|paise|paisey|money|kaasu|kasu|panam|कैश|नकद|पैसा|पैसे|காசு|பணம்|கேஷ்)"
_READY = r"(?:ready|taiyar|taiyaar|tayar|arranged?|available|रेडी|तैयार|ரெடி)"
_FOR_CASH = (
    rf"(?:(?:{_ME}|{_NOW}|i|we|ab|sir|bhai|sorry|mere paas|ghar (?:pe|par|me|mein)|मेरे पास"
    r"|घर (?:पर|पे|में)|enkitta|en kitta) )*"
)
_AFTER_CASH = (
    r"(?: (?:isliye|that time|at that time|then|us time|us samay|us din|that day"
    r"|tab|ab|abhi|now|right now|today|sir"
    r"|bhai|only|hi|yet|ippo|ippa|अभी|இப்போ))*"
)
_CASH = re.compile(
    _FOR_CASH
    + r"(?:"
    + "|".join(
        (
            r"(?:(?:will |want to |can )?pay )?(?:(?:in|by|with|the) )?cash(?: payment)?",
            r"cod|cash on delivery|कैश ऑन डिलीवरी",
            rf"{_MONEY} (?:(?:hi|se|mein|me|ही|से) )?(?:dunga|dungi|denge|dena hai|de dunga|de dungi"
            rf"|karunga|karungi|दूंगा|दूंगी|देंगे|tharen|tharuven|kudukiren|kudukkiren|தரேன்|குடுக்கிறேன்)",
            rf"(?:my |the |mera )?{_MONEY} (?:(?:is|ab|abhi) )?{_READY}(?: (?:ah|hai|h|hain|है|हैं"
            rf"|iruku|irukku|இருக்கு|ho gaya|ho gaye|kar liya|rakha hai|aa))*",
            rf"{_MONEY} (?:hai|h|hain|है|हैं|iruku|irukku|இருக்கு|aa gaya|aa gaye|rakha hai)",
            rf"(?:have|got|arranged) (?:the |enough )?{_MONEY}(?: ready)?",
        )
    )
    + r")"
    + _AFTER_CASH
)
_NO_CASH = re.compile(
    _FOR_CASH
    + r"(?:"
    + "|".join(
        (
            rf"(?:dont|do not|didnt|did not) have (?:(?:any|enough|the|exact|that much) )?"
            rf"(?:{_MONEY}|change)",
            rf"(?:there is |have )?(?:no|not enough) (?:{_MONEY}|change)",
            rf"(?:(?:itna|itne|utna|utne|abhi|ghar pe|इतना|इतने) )*(?:{_MONEY}|change|chutta|khulla)"
            rf" (?:(?:abhi|{_READY}|अभी) )?(?:{_NONE_IN_HINDI}|{_NONE_IN_TAMIL})"
            rf"(?: (?:{_WAS}|{_BE}))?",
            rf"(?:my |the )?{_MONEY} (?:(?:is|was) )?(?:not {_READY}|short|kam)"
            rf"(?: (?:{_WAS}|{_BE}))?",
        )
    )
    + r")(?: (?:with me|at home))?"
    + _AFTER_CASH
)
# "Cash hi dunga" and "cash dhan ok", wherever they stand in the message. "Cash hi nahi hai" and
# "cash dhan illa" say the opposite.
_NO_AFTER = r"(?:nahi|nahin|nai|nhi|illa|illai|illaye|not|no|नहीं|नही|இல்ல|இல்லை|இல்லையே)"
_ONLY_CASH = re.compile(
    r"(?<!\S)(?:(?:cash|kaish|kesh|nakad|kaasu|kasu|panam|कैश|नकद|கேஷ்|காசு|பணம்)"
    r" (?:hi|dhan|dhaan|than|thaan|only|ही|தான்|(?:de )?(?:dunga|dungi|doonga|doongi|denge)"
    r"|दूंगा|दूँगा|दूंगी|दूँगी|देंगे|tharen|kudukiren|kudukkiren|kudukuren|தரேன்|குடுக்கறேன்"
    r"|குடுக்கிறேன்|கொடுக்கிறேன்)|கேஷே|காசே|பணமே)(?!\S)"
    rf"(?! (?:\S+ )?{_NO_AFTER}(?!\S))"
)


def insists_on_cash(text: str) -> bool:
    folded = fold(text)
    return "?" not in folded and bool(_ONLY_CASH.search(" ".join(split_words(folded))))


# "Jaldi" alone. With a "bhejo" the rules read a wish.
_HURRY = folded_set(
    """
    urgent urgently now abhi ippo ippove asap immediately fast faster quick quickly soon jaldi
    turant fauran emergency अर्जेंट जल्दी तुरंत फौरन
    avasaram seekiram seekirama udane udanadiya அவசரம் சீக்கிரம் உடனே
    """
)
_BESIDE_HURRY = folded_set(
    """
    very right its it is this i am in need se please pls plz sir madam bhai bhaiya ji yaar as
    possible and really so want hurry hai h he bahut bohot zara thoda karo kariye kijiye kar do
    mujhe hume है बहुत करो कीजिए मुझे जी भाई सर romba konjam venum pannunga ரொம்ப கொஞ்சம் வேணும்
    """
)
_AGREES = folded_set(
    "yes yeah yep y ok okay okk k sure haan han haanji ji seri sari aama हाँ हां जी ठीक சரி ஆமா"
)
# "Ok, bye" is a yes.
_BYE = frozenset({"bye", "bye bye", "byee", "goodbye", "good night", "gn", "tata"})
_ONLY_A_SIGN = re.compile(r"[?!.\u2026\s\U0001f64f\U0001f3fb-\U0001f3ff]+")


_CALL_ME_THEN = re.compile(
    rf"(?:(?:{_SOFTLY}|mujhe|muje|aap|ap|ek baar|pehle|phir|fir) )*(?:[^ ]+ ){{1,4}}?"
    r"(?:(?:ko|me|mein|hi|ek baar|phir se|wapas) )*(?:call|phone|fone|fon)"
    r" (?:kar ?na|karo|kr ?na|kro|kar lena|kr lena|kar dena|kariye|kariyega|kijiye|kijiyega|karein"
    rf"|kar lijiye)(?: (?:mujhe|muje|please|plz|pls|{_SOFTLY}))*"
)


def aside(text: str) -> Aside | None:
    folded = fold(text)
    said = split_words(folded.replace("'", ""))
    if _ONLY_A_SIGN.fullmatch(folded.strip()):
        return Aside.HEARD
    if "?" in folded or not 0 < len(said) <= _LONGEST:
        return None
    sentence = " ".join(said)
    if sentence in _BYE:
        return Aside.NOT_NOW
    if _AWAY.fullmatch(sentence):
        return Aside.AWAY
    if _CASH.fullmatch(sentence):
        return Aside.CASH
    if _NO_CASH.fullmatch(sentence):
        return Aside.NO_CASH
    if says_who_ordered(sentence):
        return Aside.ORDERED
    if _CALL_ME_THEN.fullmatch(sentence) and any(meaning_of(w) in TIME_WORDS for w in said):
        # "Kal subah call karna": they want to talk then, and name no day for the parcel.
        return Aside.NOT_NOW
    # "Haan, ghar pe hu" is a yes.
    if _AGREES.isdisjoint(said) and (
        _HEARD.fullmatch(sentence) or _says_only(said, _HURRY, _BESIDE_HURRY)
    ):
        return Aside.HEARD
    return Aside.NOT_NOW if _asks_for_time(sentence) else None


def names_the_buyer(text: str) -> bool:
    """True if the whole message says "not I, but my brother"."""
    said = split_words(fold(text).replace("'", ""))
    return "?" not in text and len(said) <= _LONGEST and says_somebody_else_did(" ".join(said))


def _says_only(said: list[str], words: frozenset[str], beside: frozenset[str]) -> bool:
    return not words.isdisjoint(said) and words.union(beside).issuperset(said)


def _asks_for_time(sentence: str) -> bool:
    for phrase, word in _PHRASES:
        sentence = " ".join(phrase.sub(word, sentence).split())
    said = set(sentence.split())
    if said & _I_TELL or (said & _MAY_TELL and said & _WILL):
        # "Friday ko subah hi bata dunga": in any spelling of a day, the day is that of the answer.
        said -= {word for word in said if meaning_of(word) in TIME_WORDS} | _WITH_A_DAY
        return said <= _WAIT | _I_TELL | _MAY_TELL | _BESIDE | _WHEN
    if after_work(sentence) != sentence:
        # "Kaam ke baad" names the evening.
        return False
    return bool(said & (_WAIT | _LATER)) and said <= _WAIT | _MAY_TELL | _BESIDE
