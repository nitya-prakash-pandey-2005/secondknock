"""Does the customer agree to the booking that we have just shown?

`yes.py` knows a yes only if every other word in the message is known to be harmless. People
say much more than that: "haan bhai bhej do, mummy ghar pe rahengi". So for the answer to our own
question this module looks the other way round: there must be a clear agreement, and nothing in
the whole message may be a warning.

A warning is a no, a condition, a doubt, a question, a wish for something else, a demand or a
complaint. It counts also when it is probably harmless, because asking again costs one message,
and a wrong yes sends a van.

Warnings alone are not enough, because nobody can list them all: "haan rehne do" means "leave
it". So there are two kinds of yes. A PLAIN one has only words that we know. In a LIKELY one
other words are left, and then an LLM must also call it a yes. It can only take a yes away: without
one of our own, nobody asks it.

A day, a slot or an address in the message is no warning here. The decision compares them with
what we have shown.
"""

import re
import unicodedata
from collections.abc import Sequence
from enum import Enum

from secondknock.contracts import Intent, TemplateRef, Understanding
from secondknock.understanding.indic_forms import says_yes_but
from secondknock.understanding.optout import asks_to_stop, without_stop
from secondknock.understanding.times import is_calendar
from secondknock.understanding.words import (
    Typed,
    fold,
    folded_set,
    is_time_word,
    meaning_of,
    meanings,
    split_words,
    typed_sentences,
)
from secondknock.understanding.yes import (
    KNOWN_PHRASES,
    POLITE,
    SMALL,
    doubts_us,
    only_if,
    only_sees,
)


def _phrases(text: str) -> tuple[tuple[str, ...], ...]:
    """One phrase between two bars or on a line of its own, longest first."""
    lines = text.strip().replace("\n", "|").split("|")
    found = {tuple(split_words(fold(phrase))) for phrase in lines}
    return tuple(sorted(found, key=len, reverse=True))


# --- agreement ------------------------------------------------------------------------

_AGREES = folded_set("yes correct sure fine good")
# "Work" and "better" count as "fine" elsewhere, but here they may start another wish.
_NO_AGREEMENT = folded_set("work better best possible preferable")
_AGREEING_WORDS = folded_set(
    """y yaa ji jee jii haaji hn han hmmyes yesss okk okkk oki okie k thk thik perfect final
    finalize finalise proceed approved lock
    जी ठिक ठिके ठीके फाइनल फ़ाइनल डन पक्का मंजूर मंज़ूर एकदम
    manzoor manjoor pakka pukka done final fix badiya badhia sahi
    seringa serringa aamaa aamaanga ok okay okva correctu
    சரிதான் சரிங்க ஓகே டன் கரெக்ட் கன்ஃபார்ம் கன்பார்ம் போதும் உறுதி தாராளமா தாராளமாக ஆமாபா ஆமாப்பா"""
)
# Beside our question these say "do it". `_LESS_OF_IT` below takes back "do not do it".
_DO_IT = _phrases(
    """
    book it|book that|book this|book the|book now please|go ahead|do it|do that|do the needful
    send it|send him|send them|send the parcel|bring it|deliver it|confirm it|please confirm
    please book|please proceed|proceed with|please send|please deliver|carry on|lets do it
    of course|why not|by all means|sounds good|sounds great|looks good|works for me|fine by me
    i agree|i confirm|cant wait|can not wait|see you
    kar do|kr do|kar de|kr de|kardo|krdo|kar dijiye|kr dijiye|kar dena|kr dena|kar dijiyega|kar lo
    kar dein|kar den|karwa do|karva do|laga do|rakh do|rakh lo|rakh dijiye|rakh lijiye
    book karo|book kro|confirm karo|confirm kro|final karo|fix karo
    bhej do|bhej de|bhej dijiye|bhej dena|bhejo|bhejdo|bhej dijiyega|bhijwa do|bhijwa dijiye|bhejiye
    le aao|le aana|le aaiye|aa jao|aajao|aa jana|aa jaiye|aa jaana
    kyu nahi|kyun nahi|kyon nahi|zaroor|jarur|jaroor|bilkul
    कर दो|कर दे|कर दें|कर देना|कर दीजिए|कर दीजिये|कर दीजिएगा|कर लो|कर लीजिए|करवा दो|लगा दो
    रख दो|रख लो|रख दीजिए|रख लीजिए|बुक करो|फाइनल करो|पक्की करो|पक्का करो
    भेज दो|भेज दे|भेज दें|भेज देना|भेज दीजिए|भेज दीजिये|भेजो|भेजिए|भेजिये|भिजवा दो|भिजवा दीजिए
    ले आओ|ले आना|ले आइए|आ जाओ|आ जाना|आ जाइए|क्यों नहीं|जरूर|बिल्कुल
    pannunga|pannidunga|pannirunga|pannikonga|panniru|pannidu|pottudu|podunga|pottudunga|podu
    anupunga|anuppunga|anupidunga|anuppidunga|anupidu|anuppu|vaanga|vanga|kondu vaanga
    kudunga|kuduthudunga|seiyunga|seiyungal|senjidunga|kandippa|kandipa
    பண்ணுங்க|பண்ணுங்கள்|பண்ணிடுங்க|பண்ணிருங்க|பண்ணிக்கோங்க|பண்ணிக்கங்க|பண்ணிடு
    போடுங்க|போட்டுடுங்க|போட்டுருங்க|அனுப்புங்க|அனுப்புங்கள்|அனுப்பிடுங்க|அனுப்பிருங்க|அனுப்பி வைங்க
    வாங்க|வாருங்கள்|கொண்டு வாங்க|கொடுங்க|குடுங்க|செய்யுங்க|செய்யுங்கள்|செஞ்சிடுங்க|கண்டிப்பா
    """
)

# --- words that look like a warning, and are none ----------------------------------------

_HARMLESS = _phrases(
    """
    thanks a lot|thank you so much|thanks so much|many thanks
    no problem|no problems|no issue|no issues|no worries|no objection|no objections|no need to worry
    not a problem|not an issue|why not|cant wait|can not wait|not going anywhere|not going out
    wont go anywhere|dont worry|not wrong|nothing wrong|no doubt|without fail
    sorry for the late reply|sorry for late reply|sorry for the delay|sorry late reply
    see you|already said yes|already told yes
    late reply|as you said|as you say|at the same time|same time|when you come|when he comes
    koi baat nahi|koi dikkat nahi|koi problem nahi|koi issue nahi|koi pareshani nahi
    koi tension nahi
    koi aitraz nahi|koi etraz nahi|koi etraaz nahi|galat nahi|kuch galat nahi|dikkat nahi
    problem nahi|kyu nahi|kyun nahi|kyon nahi|kahin nahi ja raha|kahin nahi ja rahi
    kahi nahi ja raha|kahi nahi ja rahi|kahin nahi jana|kahi nahi jana|kahin nahi jaunga
    kahin nahi jaungi|mere hisab se|late reply|der se reply|der se jawab
    ghar par|ghr par|phone par|time par|is par|do na|de na|lo na|dijiye na|jao na|dena na
    घर पर|घर पे|फोन पर|समय पर|टाइम पर|दो ना|दो न|दे ना|लो ना|दीजिए ना|दीजिए न|जाओ ना
    कोई बात नहीं|कोई दिक्कत नहीं|कोई समस्या नहीं|कोई परेशानी नहीं|कोई प्रॉब्लम नहीं|कोई एतराज नहीं
    कोई एतराज़ नहीं|कोई ऐतराज नहीं|गलत नहीं|कुछ गलत नहीं|दिक्कत नहीं|क्यों नहीं|कहीं नहीं जाना
    कहीं नहीं जा रहा|कहीं नहीं जा रही|कहीं नहीं जाऊंगा|कहीं नहीं जाऊंगी|देर से जवाब|मेरे हिसाब से
    prachana illa|prachanai illa|pirachanai illa|problem illa|problem ila|thappu illa|kavalai illa
    enga poga maaten|engayum pogala|engeyum pogala|engayum poga maaten|parava illa|paravailla
    பிரச்சனை இல்லை|பிரச்சனை இல்ல|பிரச்சினை இல்லை|பிரச்சினை இல்ல|பிராப்ளம் இல்ல|தப்பு இல்ல|தப்பு இல்லை
    கவலை இல்ல|பரவா இல்ல|எங்கயும் போகல|எங்கேயும் போகவில்லை|எங்கயும் போக மாட்டேன்
    லேட்டா ரிப்ளை|லேட்டா பதில்
    """
)

# These may stand beside a yes: who is at home, whose order it is, that the text is right. No
# word about money or wanting is here, because "haan mera paisa bhejo" asks for a refund.
_SMALL_TALK = folded_set(
    """
    book booking confirm proceed finally boss home order mine only i im me my be whole same
    main mai mein hi hu hun hoon hoo mera meri mere apna order ghar ghr rahunga rahungi rahenge
    rahengi rahega bol raha rahi likha likhi aapne apne sab yahi yehi wahi vahi samay waqt yaar beta
    maaf intezaar intezar booking hum log
    बुक बुकिंग ऑर्डर आर्डर मैं हम लोग ही हूँ हूं मेरा मेरी मेरे घर पर पे रहूंगा रहूँगा रहूंगी रहूँगी
    रहेंगे रहेंगी रहेगा रहती रहता बोल रहा रही लिखा आपने आपका सब यही वही समय वक्त बेटा यार
    माफ़ माफ इंतज़ार इंतजार राम हो जाएगा
    naan nan dhan dhaan
    thaan than pesuren pesren en ennoda order adhe athe apdiye appadiye thambi thangachi machan
    da di nga romba
    நான் நாங்க தான் பேசுறேன் பேசறேன்
    என் என்னோட ஆர்டர் புக் புக்கிங் அதே அதுவே இதுவே அப்படியே தம்பி தங்கச்சி நல்லது டைம் நேரம்
    """
)
_READY = _phrases(
    """
    cash is ready|cash ready|keep the cash ready|kept the cash ready|kept cash ready|god bless you
    sure thing|from my side|with the booking|already said yes|be there|this is fine|that is fine
    cash ready hai|cash nikal ke rakha hai|cash rakha hai|cash taiyar hai|paise ready hai
    paise nikal ke rakhe hai|paise nikal ke rakhe hain|ho jayega|ho jaega|manzoor hai
    पैसे तैयार हैं|पैसे तैयार है|पैसे निकाल कर रखे हैं|पैसे निकाल के रखे हैं|कैश तैयार है|कैश रेडी है
    माफ़ करना|माफ करना|राम राम|मंजूर है|मंज़ूर है
    cash ready ah iruku|cash ready ah irukku|cash eduthu vachiruken|kaasu eduthu vachiruken
    veetla irupen|veetla iruppen|veetla irupom|veetla irupaanga|veetla iruppaanga
    veetla dhan irupen|veetla than irupen|veetlaye irupen|veetlaye dhan irupen
    வீட்ல இருப்பேன்|வீட்ல இருப்போம்|வீட்ல இருப்பாங்க|வீட்ல தான் இருப்பேன்|வீட்லயே இருப்பேன்
    வீட்லயே தான் இருப்பேன்|வீட்டில் இருப்பேன்|வீட்டில் இருப்போம்|வீட்டில் இருப்பார்கள்
    adhe time dhan venum|adhe time dhan|double ok
    காசு எடுத்து வச்சிருக்கேன்|பணம் எடுத்து வச்சிருக்கேன்|காசு ரெடி|பணம் ரெடி|கேஷ் ரெடி
    """
)

# --- warnings -------------------------------------------------------------------------

_WARNING_MEANINGS = folded_set(
    """no nahi illa not dont didnt cant never mat na nosend notdo venam maaten nodo nocome nocall
    nocash unavailable refused insteadof
    maybe if before after until since later now why who what kyu
    wrong new old cancel return sendback cancelled discount free price human lie insult waste fool
    but else band stop unsubscribe"""
)
_WARNING_WORDS = folded_set(
    """
    whatever funny kidding joking நிமிடம் நிமிஷம் இருங்க கிடைச்சிருச்சு கெடச்சிருச்சு
    leave drop forget skip received got delivered speaking noted minute minutes min sec try
    trying early earlier late immediately urgent urgently right asap someone somebody out
    outside away travelling traveling village town station mothers sisters brothers friends
    sister brother friend uncle aunty papa mummy mother father maid tenant owner rehne
    rehnedo rehn chhod chhodo chodo chod mil mila milgaya chuka chuki turant turent fauran
    muft roz koshish kosis sakta sakti shayad kisi yahan wahan yahaan bahar gaon der dera
    thoda thodi tarikh tareekh behan bhabhi mama chacha dost रहने छोड़ छोड छोड़ो मिल मिला
    चुका चुकी तुरंत फौरन मुफ्त रोज कोशिश सकता सकती किसी यहां यहाँ वहां वहाँ बाहर गांव गाँव
    देर थोड़ा थोडा थोड़ी थोडी जल्दी तारीख vidunga vitudunga vidu udane odane udanadiya
    seekiram seekirama konjam veliya oorla oorula veetuku veettuku kitta kadaila kadaiku
    kedaichiduchu kedachiduchu kidaichiduchu vandhuduchu mudinja mudincha panren thedi
    eduthukonga thiruppi விடுங்க விட்டுடுங்க உடனே சீக்கிரம் சீக்கிரமா கொஞ்சம் வெளியே
    வெளியூர் ஊர்ல வீட்டுக்கு கிட்ட கடைல கடைக்கு ஆபீஸ்ல ஆபீஸுக்கு கெடச்சிடுச்சு
    கிடைச்சிடுச்சு வந்துடுச்சு முடிஞ்சா முயற்சி தேதி எடுத்துக்கோங்க திருப்பி லேட்டா hmm hm
    hmmm umm um uh except instead without unless until till rather otherwise provided
    depends whether or first once then because though although however hold wait shift
    postpone delay reschedule prepone move change another other different elsewhere else
    somewhere next extra think thinking guess suppose hope hopefully probably perhaps ask
    asking check checking see tell inform decide confused understand when what which where
    how whose whom who why already again previously last yesterday came come? told promised
    always every office shop neighbour neighbor guard security watchman gate reception
    society locker pickup never nobody nothing none neither nor night midnight lunch dinner
    weekend week month fri sat sun someday adutha agle agla agli hostel college school
    hospital clinic bank factory temple relative building flat floor charge charges fee
    money refund rupees rs percent inr less reduce fraud scam fake police complaint complain
    consumer court useless par lekin magar mgr kintu parantu sirf keval raat rat jumma
    mandir kadai tabhi warna varna nahito verna jab tab jabtak pehle pahle phele baad badme
    phir fir ruko ruk rukiye rukna thahro thehro soch sochke sochkar sochta sochna puch
    puchh pooch poochh puchke puchkar poochkar dekh dekhte dekhta dekhenge dekho batata
    batati bataunga bataungi batana batao bataiye bolo boliye bolna pata maloom malum samajh
    lagta lagti lagega ummeed umeed asha kaun kya kab kahan kidhar kaise kaisa kitna kitne
    kitni konsa kaunsa kisne kisko kiska ya athva jagah badal badlo badalna aage age dusra
    dusre dusri doosra alag dukaan dukan padosi chowkidar pichli pichle pichla aaya aya aayi
    aaye aata aate koi kabhi hamesha rupaye rupay rupee rupya kam zyada jyada shulk पर लेकिन
    मगर किंतु परंतु रात अगले अगला अगली सिर्फ हम्म हूँम केवल तभी वरना जब तब पहले बाद फिर रुको
    रुकिए रुकना ठहरो सोच सोचकर सोचके सोचता सोचती पूछ पूछकर पूछके पूछना देख देखते देखता देखती
    देखेंगे देखो बताता बताती बताऊंगा बताऊंगी बताना बताओ बताइए बोलो बोलिए पता मालूम समझ लगता
    लगती शायद उम्मीद कौन क्या कब कहां कहाँ किधर कैसे कैसा कितना कितने कितनी किसने किसको
    किसका कौनसा या अथवा जगह बदल बदलो बदलना आगे दूसरा दूसरे दूसरी अलग ऑफिस ऑफ़िस दफ्तर दुकान
    पड़ोसी चौकीदार पिछली पिछले पिछला आया आयी आए आता आते कभी हमेशा रुपये रुपए रुपया कम ज्यादा
    ज़्यादा शुल्क aana aanaa aanal aanaal mattum mudhalla modhalla mudhal munnadi apram
    appuram appram apparam yosichu yosichi yosikiren yosikanum ketu kettu kekanum paakalam
    paakkalam pakalam pakkalam paapom paakuren solren solluren sollren sollunga sollu
    theriyum theriyadhu theriyala nenaikiren nenakiren nenaikaren yaaru yaru yaar enna eppo
    epdi eppadi enga edhuku edhukku ethana raathiri rathiri iravu naalaimarunaal evlo
    evvalavu illana illena illaya illeya iruntha irundha irukalam irukkalam poi pona
    ponadhadava vera veru maathi maathunga maatha thalli thallidunga inoru innoru varuvaanga
    varuvangala mudiyadhu mudiyathu mudiyala kammi korainga kuraiyunga rooba ம்ம் ம்ம்ம்
    ஹ்ம்ம் இரவு ராத்திரி நைட் அடுத்த மறுநாள் ஆனா ஆனால் மட்டும் முதல்ல முதலில் முன்னாடி
    அப்புறம் அப்பறம் பிறகு யோசிச்சு யோசிக்கிறேன் கேட்டு கேக்கணும் பாக்கலாம் பார்க்கலாம்
    பாக்குறேன் சொல்றேன் சொல்லுங்க சொல்லு தெரியும் தெரியாது தெரியல நினைக்கிறேன் யாரு யார்
    என்ன எப்போ எப்ப எப்படி எங்க எங்கே எதுக்கு ஏன் எத்தன எத்தனை எவ்வளவு இருக்கலாம் வேற வேறு
    மாத்தி மாத்துங்க தள்ளி இன்னொரு போன அன்னைக்கே சொன்னேனே முடியாது முடியல குறைங்க குறைச்சு
    ரூபா ரூபாய் ஆபீஸ் ஆபிஸ் கடை அல்லது இல்லனா இல்லேன்னா
    """
)
# Two or more words that are a warning only together.
_WARNING_PHRASES = _phrases(
    """
    some time|give me
    as if|yeah right|like you people|get back|call you|let you know|will confirm|not yet|one day
    last time|this time also|pichli baar|pehle bhi|kal bata|baad me|baad mein|ek din|do din
    पिछली बार|पहले भी|एक दिन|दो दिन|बाद में
    akka veetla kudunga|anna veetla kudunga|அக்கா வீட்ல குடுங்க|அண்ணா வீட்ல குடுங்க
    oru naal|rendu naal|pona thadava|pona dhadava|pona vaati|ஒரு நாள்|ரெண்டு நாள்|போன தடவை|போன தடவையும்
    """
)
_ASKS_IN_ENGLISH = folded_set(
    "is are am can could will would shall should may do does did has have was were"
)
# In Tamil a long "aa" at the end asks or sets a condition: "varuvaangalaa", "pannaa".
_TAMIL_AA = "\u0bbe"
_HARMLESS_TAMIL_AA = folded_set(
    """ஆமா பா அப்பா அம்மா அண்ணா அக்கா ஐயா அய்யா தாத்தா மாமா சரியா நல்லா சீக்கிரமா கண்டிப்பா தாராளமா
    கரெக்டா என்னப்பா ஆமாபா ஆமாப்பா ரொம்பபா சரிப்பா சரிபா ஓகேபா வீட்லதான்பா லேட்டா நேரா தயாரா ரெடியா"""
)
_TAMIL_REFUSAL = re.compile(
    r"(?:ாதீங்க|ாதீர்கள்|ாதே|ாது|வில்லை|மாட்டேன்|மாட்டோம்|மாட்டாங்க|மாட்டார்|வேண்டாம்|வேணாம்)$"
    r"|(?:aadhinga|adhinga|athinga|aadheenga|adheenga|maaten|maatten|maatanga|vendam|venam)$"
)
# "See you tomorrow evening" agrees, and "we will see" does not.
_MEETING = folded_set(
    "see meet milte milenge मिलते मिलेंगे paapom paakalam paakkalam pakalam பாக்கலாம் பார்க்கலாம் பார்ப்போம்"
)
_THEN_SO = ("to", "toh", "तो")
_LONGEST = 30
_HARMLESS_SIGNS = frozenset("👍👌✅🆗🙏🙂😊😀😃😄☺❤✔✓👏🤝💯😁🥰🎉🏻🏼🏽🏾🏿")
# These say what the customer wants, and none of it fits a yes.
_OTHER_WISHES = frozenset(
    {Intent.CANCEL, Intent.DISCOUNT_DEMAND, Intent.HUMAN, Intent.ATTEMPT_DISPUTED, Intent.ABUSE}
)


# Longest first, so that a short phrase does not cut a long one.
_KNOWN = tuple(sorted({*_HARMLESS, *_DO_IT, *_READY, *KNOWN_PHRASES}, key=len, reverse=True))


_FITS_A_YES = _AGREEING_WORDS | POLITE | SMALL | _SMALL_TALK


class Agreement(Enum):
    NONE = "none"
    LIKELY = "likely"
    PLAIN = "plain"


def is_our_booking_question(question: Sequence[TemplateRef]) -> bool:
    """A return is left to the stricter rule: "send it" would mean the opposite there."""
    keys = {ref.key for ref in question}
    return "confirm" in keys and "detail_return" not in keys


# "Good evening" greets us, and neither its "good" nor its "evening" answers the question.
_GREETING = re.compile(
    r"(?<!\w)(?:very )?(?:good|gud|gd|shubh|शुभ|गुड) ?"
    r"(?:morning|mrng|afternoon|evening|evng|night|nite|प्रभात|prabhat|रात्रि|ratri|मॉर्निंग|इवनिंग|ईवनिंग|नाइट)(?!\w)"
)


def agreement(text: str, understood: Understanding) -> Agreement:
    """How clearly `text` says yes to "Shall I book this?"."""
    text = _GREETING.sub(" ", fold(text))
    if not _agrees(text, understood):
        return Agreement.NONE
    parts = [part.words for part in without_stop(typed_sentences(text))]
    known = all(_is_known(words) for words in parts)
    return Agreement.PLAIN if known else Agreement.LIKELY


def _is_known(words: tuple[str, ...]) -> bool:
    left = _without(words, _KNOWN)
    return all(
        word in _FITS_A_YES or meaning_of(word) in _AGREES or is_time_word(meaning_of(word) or word)
        for word in left
    )


def time_words(text: str) -> str:
    """Only the day and the slot of a message, to read them without the words around them."""
    text = _GREETING.sub(" ", fold(text))
    parts = [part.words for part in without_stop(typed_sentences(text))]
    return " ".join(word for words in parts for word in words if _times((word,)))


_PARTS_OF_THE_DAY = frozenset({"morning", "afternoon", "evening"})


def _agrees(text: str, understood: Understanding) -> bool:
    if understood.intents & _OTHER_WISHES or understood.question is not None or only_sees(text):
        return False
    if _has_doubtful_sign(text) or _has_an_open_but(text) or _names_an_hour(text):
        return False
    if doubts_us(text):
        return False
    parts = without_stop(typed_sentences(text))
    if any(part.question for part in parts) or sum(len(part.words) for part in parts) > _LONGEST:
        return False
    if len(_PARTS_OF_THE_DAY.intersection(meaning_of(w) for part in parts for w in part.words)) > 1:
        # "Tomorrow evening. Send it tomorrow morning": we cannot know which one.
        return False
    has_day = understood.day is not None or understood.on_date is not None
    has_slot = understood.slot is not None
    harmless = _MEETING if has_day and has_slot else frozenset()
    # Every part is checked, also after the agreement was found.
    return all(not _warns(part, harmless) for part in parts) and any(
        _says_yes(part.words) for part in parts
    )


def _has_an_open_but(text: str) -> bool:
    """ "Yes, but" limits the yes, even if nothing follows. Only a STOP may come after it.

    `typed_sentences` splits at these words and drops them, so nobody else can see them.
    """
    words = _without(tuple(split_words(fold(text))), _HARMLESS)
    has_but = says_yes_but(fold(text)) or any(meaning_of(w) in ("but", "else") for w in words)
    return has_but and not any(asks_to_stop(part) for part in typed_sentences(text))


def _names_an_hour(text: str) -> bool:
    """We book a part of the day, and "yes, at night" wants one that we do not have."""
    words = (word for part in typed_sentences(text) for word in part.words)
    return any((meaning_of(word) or "").startswith(("hour_", "night")) for word in words)


def _times(words: tuple[str, ...]) -> list[str]:
    found = [meaning_of(word) or word for word in words]
    return [word for word in found if is_time_word(word)]


def _says_yes(words: tuple[str, ...]) -> bool:
    return any(
        word in _AGREEING_WORDS or (meaning_of(word) in _AGREES and word not in _NO_AGREEMENT)
        for word in words
    ) or any(_has(words, phrase) for phrase in _DO_IT)


def _warns(part: Typed, harmless: frozenset[str]) -> bool:
    if part.words[0] in _ASKS_IN_ENGLISH:
        return True
    if part.words[-1] in _THEN_SO and not _says_yes(part.words[-2:-1]):
        # "phone karenge to" sets a condition.
        return True
    if only_if(part.words):
        return True
    words = tuple(w for w in _without(part.words, _HARMLESS) if w not in harmless)
    if any(_has(words, phrase) for phrase in _WARNING_PHRASES):
        return True
    if not _WARNING_MEANINGS.isdisjoint(meanings(list(words))):
        return True
    return any(_is_warning(word, i) and not _is_name(words, i) for i, word in enumerate(words))


def _is_warning(word: str, position: int) -> bool:
    if is_calendar(word) or is_time_word(word):
        return False
    if word == "ya" and position == 0:
        # "Ya, book it" in English. Later in a sentence it is the Hindi "or".
        return False
    if word in _WARNING_WORDS or meaning_of(word) in _WARNING_MEANINGS:
        return True
    if any(char.isdigit() for char in word):
        # A house number, an amount or a time that was not understood.
        return True
    if word.endswith(_TAMIL_AA) and word not in _HARMLESS_TAMIL_AA:
        return True
    return _TAMIL_REFUSAL.search(word) is not None


def _is_name(words: tuple[str, ...], i: int) -> bool:
    """True for "Meena" in "naan Meena": names end like Tamil questions too."""
    is_tamil = words[i].endswith(_TAMIL_AA) and words[i] not in _WARNING_WORDS
    return is_tamil and i > 0 and words[i - 1] in ("நான்", "naan", "nan")


def _has(words: tuple[str, ...], phrase: tuple[str, ...]) -> bool:
    size = len(phrase)
    return any(words[i : i + size] == phrase for i in range(len(words) - size + 1))


def _without(words: tuple[str, ...], phrases: tuple[tuple[str, ...], ...]) -> tuple[str, ...]:
    left: list[str] = []
    i = 0
    while i < len(words):
        size = next((len(p) for p in phrases if words[i : i + len(p)] == p), 0)
        if size == 0:
            left.append(words[i])
        i += size or 1
    return tuple(left)


def _has_doubtful_sign(text: str) -> bool:
    return any(
        unicodedata.category(char) == "So" and char not in _HARMLESS_SIGNS for char in fold(text)
    )
