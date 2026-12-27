"""How people in India type to a courier in Latin letters: Hinglish and Indian English.

Every word list here was written by hand, one family after the other: vowels left out, letters
doubled or dropped, one sound in several spellings, words typed as one, polite and rude endings,
and words from Mumbai, Delhi, Punjab and Bihar. `every_message` puts them together where people
would do so too. Half of the messages must NOT be read as a yes or as a day.

It is Tuesday 5 January 2027, 11:00. Where a booking waits for a yes, we have shown Wednesday
6 January, evening.

A hash splits the messages into two halves. The rules were improved with the first one. Of the
second one only counts were looked at.
"""

import hashlib
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from datetime import date
from math import prod

TODAY = date(2027, 1, 5)
MORNING, AFTERNOON, EVENING = "morning", "afternoon", "evening"


@dataclass(frozen=True, slots=True)
class Message:
    text: str
    # The question that it answers: "day_slot", "slot", "day", "booking", "return", "prepaid",
    # "address" or "choice".
    asked: str
    # "yes", "time", "no_yes" (anything but a yes), "no_time" (no yes and no day), "return" or
    # "delivery" (they want it, with or without a day).
    want: str
    family: str
    # Days from today, for "time".
    ahead: int | None = None
    slot: str | None = None

    @property
    def is_held_back(self) -> bool:
        return _hash(f"half {self.asked} {self.text}") % 2 == 1


def _hash(text: str) -> int:
    return int(hashlib.sha256(text.encode()).hexdigest()[:12], 16)


def _list(text: str) -> list[str]:
    phrases = (phrase.strip() for phrase in text.replace("\n", "|").split("|"))
    return list(dict.fromkeys(phrase for phrase in phrases if phrase))


def _some(size: int, *lists: Sequence[str]) -> list[tuple[str, ...]]:
    """`size` combinations, always the same ones."""
    size = min(size, prod(map(len, lists)))
    found: dict[tuple[str, ...], None] = {}
    turn = 0
    while len(found) < size:
        words = tuple(
            words[_hash(f"{turn} {place} {len(words)} {words[0]} {words[-1]}") % len(words)]
            for place, words in enumerate(lists)
        )
        found.setdefault(words)
        turn += 1
    return list(found)


def _join(*words: str) -> str:
    # "Kal ko" and "ko bhej do" need one "ko".
    return " ".join(word for word in words if word).replace(" ko ko ", " ko ")


# --- days -----------------------------------------------------------------------------------

DAYS = {
    1: _list(
        """kal|kl|kall|kal ko|kal hi|kal ke din|tmrw|tmw|tomo|tom|tomoro|2mrw|tomorow|tommorow
        tomorrow|tomrow|agle din|next day|wed|wednesday|wednsday|budhwar|budhvar|budhvaar ko
        budh ko|6 tarikh|6 tarik ko|6th ko|6 jan|6 january ko|6/1|6 ko|kal wale din"""
    ),
    2: _list(
        """parso|prso|parsu|prsu|parson|parsoo|parso ko|parso hi|parsoon|day after tomorrow
        day aftr tmrw|day after tmrw|day after|2 din baad|do din baad|2 din bad|2 days later
        after 2 days|kal ke agle din|kal ke baad wale din|thursday|thrusday|thurs|thu|guruvar
        guruwar ko|veervar|brihaspativar|7 tarikh|7 tarikh ko|7th jan|7 jan ko|7/1|7th ko"""
    ),
    3: _list(
        """friday|fri|friday ko|fryday|shukravar|shukrawar ko|sukravar|shukrvar|jumma ko|jumme ko
        8 tarikh|8 tarik|8 january|8th jan ko|8 jan|8/1|8 ko|3 din baad|teen din baad|3 days later
        after 3 days|is friday|this friday|is friday ko|coming friday|8th ko"""
    ),
    0: _list("aaj|aj|aaj hi|aj hi|aaj ko|aaj ke din|today|tdy|2day|today only|aaj he"),
}

# --- parts of the day -----------------------------------------------------------------------

SLOTS = {
    MORNING: _list(
        """subah|sbh|sbah|suba|subha|subeh|subah ko|subha ko|subah me|subah mein|subah subah
        mrng|mrng me|morning|morning me|morning time|mornin|savere|sawere|swere|sakali
        10 baje|10 bje|10 bj|10am|10 am|9 se 11|9-11 baje|10 11 baje|10 se 12 ke beech
        subah 9 baje|11 baje|12 se pehle|lunch se pehle|before lunch|before 12|sube|subh ko
        subah k time|subah ke time|subah subah hi|morning mein"""
    ),
    AFTERNOON: _list(
        """dopahar|dopeher|dophar|dupahar|dopehr|dopaher ko|dopahar ko|dopahar me|dupari
        afternoon|aftrnoon|afternoon me|afternoon time|after noon|noon|dopahar 2 baje|2 baje
        2 bje|2 bj|2pm|1 se 3|1-3 baje|2 3 baje|lunch time|lunch ke baad|after lunch|lunch k baad
        dopahar ke time|dopahar k time|dopahar mein|3 baje|1 baje ke baad 3 se pehle|duphar me"""
    ),
    EVENING: _list(
        """shaam|sham|shm|saam|shyam|sham ko|shaam ko|saam ko|shaam me|sham k time|shaam ke time
        evening|evng|evening me|eve|evening time|evning|sandhya ko|sandhyakali|6 baje|6 bje|6 bj
        6pm|shaam 6 baje|sham 5 bje|5 se 7|5-7 baje|4-5 ke beech|after 6|6 ke baad|6 k baad|6 k bad
        5 baje ke baad|office ke baad|office k baad|after office|office se aane ke baad|shaam tak
        kaam ke baad|6 baje k aas paas|5 6 baje|shaam 7 bje|sham 5 k baad"""
    ),
}

# --- what they ask for ----------------------------------------------------------------------

BRING = _list(
    """bhej do|bhejdo|bhej dena|bhejna|bhejo|bhj do|bhjdo|bhej dijiye|bhej dijiyega|bhej dijie
    bhejiye|bhejiyega|bhijwa do|bhijwa dijiye|bhijwa dena|bhejwa do|bhejwa dijiyega|bhej dijiega
    la do|lado|la dena|le aana|le aao|leke aao|leke aana|le ke aana|lekar aana|le aaiye|le ana
    aa jana|aajana|aa jao|ajao|aajao|aa jaiye|aa jaiyega|aaiyega|aana|ana|aa jaana|aajaiyega
    de do|dedo|dedo na yaar|de dena|de dijiye|de jana|de jao|de dijiyega|dedena|de jaiyega
    deliver kar do|deliver krdo|deliver karwa do|delivery kar do|delivery karwa dijiye
    delivery krdo|delivery kr do|delivery kara do|delivery karwa dena|deliver kr dena
    chahiye|delivery chahiye|chaiye|mangwana hai|kar do|krdo|kar dijiye|kar dena|kr dijiye
    schedule kar do|schedule krdo|fix kar do|book kar do|rakh do|rakh dijiye|rakh lo
    pahucha do|pahuncha dena|pohcha do|phucha do|pohncha dijiye|bhej diyo|bhej dio|le aaiyo
    aa jaiyo|try kar lo|try karna|try kr lena|dobara bhej do|dubara bhejo|firse bhej do
    phir se try karo|wapas try karo|bhej do na|bhejo na|bhej do yaar|bhej do bhai|bhej do plz
    bhej skte ho|bhej sakte ho kya|aa sakte ho kya|aa skte hai|bhejwa skte hai kya|bhej paoge
    ho payega kya|ho jayega kya|possible hai kya|ho sakta hai kya|kar sakte ho|kr skte hai kya
    send karo|send kar do|send krdo|send kijiye|parcel bhej do|order bhej do|saman bhej do
    parcel de do|parcel le aana|mera parcel bhej do|order dedo|parcel dedo bhai|saman la do"""
)
SUITS = _list(
    """theek rahega|thik rahega|thik rhega|sahi rahega|shi rhega|best rahega|chalega|chlega
    chal jayega|ok hai|ok h|theek hai|thik h|free hu|free hoon|ghar pe rahunga|ghar pe hu
    ghr pe rhunga|ghar par rahungi|ghar p rahungi|available hu|available rahunga|avail rahunga
    mil jaunga|mil jaungi|ghar pe milunga|ghar pe hi rahunga|sab ghar pe rahenge
    koi na koi ghar pe hoga|mummy ghar pe hongi|acha rahega|badhiya rahega|perfect rahega
    time hai|time milega|free rahunga|free rhungi|convenient hai|suit karega|suitable hai"""
)
ENGLISH_BEFORE = _list(
    """come|pls come|please come|plz send|send it|send|deliver it|deliver|pls deliver|kindly deliver
    kindly send|bring it|please bring it|u can come|you can deliver|can you come|can u deliver
    do the delivery|please do the delivery|kindly arrange delivery|arrange|schedule it for
    reschedule to|pls reschedule for|book it for|i am available|i will be available|available
    i will be there|m available|i m free|im free|we are at home|i want it|need it|try
    please try|pls try again|kindly do the needful|i am at home|will be home|fix it for|make it"""
)

# --- what stands beside the answer ----------------------------------------------------------

# Most people start and end without another word.
NOTHING = [""]
HELLO = NOTHING * 9 + _list(
    """hello|hi|haan|haanji|ji|bhaiya|bhai|arre|sir|yaar|plz|please|ok|acha|theek hai|namaste
    hlo|helo|haan ji|ha bhai|are bhai|dekho|suno|sorry|sorry bhai|bhaiya ji|sir ji|ha to|acha to
    mera parcel|mera order|parcel|order|delivery|please bhaiya|ek kaam karo|aisa karo|to"""
)
THANKS = NOTHING * 14 + _list(
    """plz|please|pls|bhai|bhaiya|sir|ji|yaar|thanks|thank u|thnx|dhanyawad|shukriya|na|ok
    ok thanks|bas|sir ji|please sir|plzz|time pe|time se|pakka|zaroor|jarur|ghar pe hi hu
    main ghar pe hu|mai ghar pe rahunga|address same hai|call karke aana|phone kar lena pehle
    aane se pehle call karna|cash ready hai|paise ready hai|main wait karunga|don't be late"""
)
# Each ends in a story about the visit that failed. None of them limits the wish.
REASONS = _list(
    """phone silent pe tha|mera phone silent tha|bahar gaya tha|main bahar tha|mai so raha tha
    so rahi thi|meeting me tha|meeting mein thi|office me tha|office me thi|phone nahi utha paya
    call miss ho gaya|call miss ho gya tha|network nahi tha|nhi tha ghar pe|ghar pe nahi tha
    ghar pe koi nahi tha|ghr pe koi nhi tha|shaadi me gaye the|hospital me tha|gaon gaya tha
    travel kar raha tha|phone switch off tha|battery khatam ho gayi thi|ghanti nahi suni
    doorbell kharab thi|bell nahi bajayi|mandir gaye the|market gaya tha|gym me tha|class me thi
    driving kar raha tha|sorry main busy tha|bohot busy tha|call nahi aaya|koi call nahi aayi"""
)

# --- a yes ----------------------------------------------------------------------------------

YES = _list(
    """haan|han|ha|haa|haan ji|haanji|hanji|ji haan|ji ha|hnji|hn|haan bhai|ha bhai|haan bhaiya
    haan sir|haan yaar|haan haan|ha ha theek hai|theek h|theek hai|thik hai|thik h|tik hai|tik h
    thk h|thk hai|teek hai|thik he|theek he|thikk hai|theek hai bhai|thik h bhaiya|theek hai ji
    ok|okk|okay|oky|okey|ok ji|ok sir|ok bhai|ok done|okay done|done|done hai|done bhai|sahi hai
    shi h|shi hai|sahi h|sahi he|sahi hai bhai|bilkul|bilkul sahi|bilkul theek|blkul|bilkul ji
    pakka|pkka|pakka done|ekdum sahi|ekdam sahi|chalega|chlega|chalega bhai|chalo theek hai
    chalo thik h|chalo done|chalo kar do|hmm ok|hmm theek hai|hmm thik h|hmm haan|kar do|krdo
    kr do|kardo|kar dijiye|kr dijiye|kar dena|kr dena|kardena|kar dijiyega|haan wahi|haan yahi
    haan sahi hai|haan thik hai|ha thik h|haan kar do|ha krdo|haan krdo bhai|haan bhej do
    ha bhej do|haan bhejdo|bhej do|bhejdo|bhej dena|bhej dijiye|theek hai bhej do|thik h bhej do
    ok bhej do|ok bhejdo|ok send|ok bhej dena|haan aa jao|aa jao|aajao|aa jana|ok aa jana
    haan le aana|haan le aao|ok le aana|haan confirm|confirm|confirm hai|confirm kar do
    confirm krdo|cnfrm|confirm karo|confrm h|book kar do|book krdo|book karo|haan book kar do
    ha book krdo|yes|yess|yesss|ys|yup|yep|yeah|ya|yes bhai|yes ji|yes sir|yes please|yes pls
    yes plz|yes done|yes ok|yes confirm|yes correct|yes right|yes bhej do|yes kar do|yes krdo
    right|correct|correct hai|perfect|perfect hai|great|cool|fine|fine hai|good|sounds good
    no problem|koi dikkat nahi|koi dikkat nhi|koi problem nahi|koi baat nahi kar do|no issues
    manzoor hai|mujhe manzoor hai|final|final hai|final karo|final kar do|fix hai|fix kar do
    badhiya|badiya|mast|mast hai|bahut badhiya|sab sahi hai|sab theek hai|sab thik h|sahi pakde
    haan main ghar pe rahunga|haan ghar pe hu|ha ghr pe rhunga|ok ghar pe rahunga|haan rahunga
    haan mil jaunga|theek hai mil jaunga|ok main rahungi ghar pe|haan koi na koi rahega
    haan mummy rahengi ghar pe|haan papa le lenge|ok bhabhi le lengi|haan cash ready hai
    theek hai cash ready rakhunga|haan paise ready hai|ha cash de dunga|ok thanks|ok thank u
    theek hai dhanyawad|haan shukriya|thik h thanks|ok thnx bhai|haan theek hai bhej dijiyega
    haan bilkul bhej dijiye|ji bhej dijiye|ji kar dijiye|ji bilkul|ji theek hai|ji sahi hai|ji
    haan bol to raha hu|haan bola na|arre haan|are haan bhai|haan haan bhej do|ha ha krdo
    hanji bhej do|hanji krdo|hanji theek hai|ok g|haan g|thik aa|theek aa ji|changa|changa ji
    chalel|ho chalel|haan re|haan re baba|ha na|haan na|thik ba|haan bhaiya thik ba|ok fine
    ok fine bhej do|okay fine|alright|alright bhej do|cool bhai|k|kk|oki|okie|oki doki|okk done
    yes u can|yes you can send|yes you can come|yes come|yes do it|do it|go ahead|yes go ahead
    pls do|please do|please send|pls send it|yes send it|yes pls send|confirmed|yes confirmed
    i confirm|agreed|yes agreed|works for me|that works|fine by me|suits me|ok with me
    yes i am ok with it|it is fine|its fine|its ok|it is ok|yes its fine|yes that is fine
    yes thats correct|all good|all ok|yes all ok|all set|yes boss|ok boss|yes madam|ok madam"""
)
YES_WITH_THE_TIME = _list(
    """kal shaam|kal sham ko|kl sham|kal shaam ko hi|kal evening|tmrw evening|tomorrow evening
    kal saam|kal saam ko|kal shyam ko|wednesday evening|wed evening|budhwar shaam|6 jan shaam
    kal"""
)
YES_BEFORE = _list("haan|ha|haan ji|ok|theek hai|thik h|yes|done|sahi hai|ji|okay|bilkul|chalo")
YES_AFTER = NOTHING * 3 + _list(
    """bhej do|theek hai|thik h|chalega|sahi hai|done|pakka|kar do|krdo|ok|ok hai|theek rahega
    aa jana|bhej dena|perfect|confirm|confirm karo|final|ko bhej do|ko aa jana|ko theek hai
    ko done|ko hi bhejna|bhejiyega|bhej dijiyega|le aana"""
)

# --- a yes, and more talk -------------------------------------------------------------------

YES_FIRST = _list(
    """haan|ha|haan ji|ok|theek hai|thik h|yes|haan bhej do|ok done|sahi hai|theek hai bhej do
    haan kar do|haan bhai|haan haan|ji haan|bilkul|ok bhai|thik hai bhaiya|haan theek hai|krdo"""
)
# Who is at home, the money, thanks, an apology, why it matters. The yes stays a yes.
HARMLESS_TALK = _list(
    """ghar pe log hain|ghar pe sab honge|ghar pe hi hu|main ghar pe hi rahunga us din
    us din ghar pe hi hu|us din chutti hai meri|meri chutti hai us din|wfh hai mera
    ghar se kaam karta hu|koi na koi mil jayega|koi mil jayega ghar pe|bhai ghar pe hoga
    mummy le lengi|papa receive kar lenge|wife ghar pe hogi|bahu le legi|dadi ghar pe hi rehti hai
    beta le lega|didi rahengi|bacche ghar pe hai|phone on rahega|phone chalu rahega is baar
    phone paas me rakhunga|phone utha lunga is baar|cash ready rakhunga|paise ready hai
    khulle paise hai|exact paise rakhe hai|paise nikal ke rakhe hai|cash nikal liya hai
    ab time pe aa jana|time se aana|time pe aana please|late mat karna|der mat karna
    is baar miss mat karna|is baar pakka aana|is baar aa jana pakka|zaroor aana|dhyan se lana
    sambhal ke lana|dhyan rakhna|bhool mat jana|bhulna mat|main wait karunga|intezaar karunga
    wait kar raha hu|intezaar rahega|bahut din se wait kar raha hu|kab se wait kar raha hu
    itne din ho gaye|finally|bahut zaroori hai|zaroori saman hai|gift hai|birthday gift hai
    beti ka gift hai|mummy ka birthday hai|dawai hai usme|sorry for the trouble
    sorry pichli baar nahi tha|sorry us din nahi mil paya|sorry phone silent tha|maaf karna
    takleef ke liye sorry|pareshani ke liye sorry|shukriya bhai|bahut bahut dhanyawad
    bhagwan bhala kare|god bless|bahut acche|badhiya service|acchi service hai|aap log acche ho
    thank you so much|tension mat lo|chinta mat karo|koi tension nahi|sab set hai|sab clear hai
    note kar lo|likh lo|laga do|daal do|ho jayega|chalega mere liye|mere liye theek hai
    mere ko chalega|humko chalega|hume theek hai|sabko chalega|ye time sahi hai|yahi time sahi hai
    yahi time best hai|ye wala time theek hai|wahi time rakho|wahi din rakho|yahi rakho
    aisa hi karo|aise hi kar do|jaisa likha hai waisa|jo likha hai sahi hai|sab sahi likha hai
    details sahi hai|address sahi hai|address same hai|wahi address|usi address pe
    same address pe bhejna|confirm samjho|confirm kar lo|pakka samjho
    final samjho|done samjho|book kar lo|fix kar lo|booking kar do|slot book kar do
    delivery kar dena|parcel de dena|parcel le lunga|main le lunga|main khud le lunga
    main receive kar lunga|main khud rahunga|hum sab ghar pe honge|sab ghar pe hi rahenge
    aa jao aaram se|aaram se aana|araam se aa jana|khushi se|bilkul aa jao|swagat hai|welcome
    chai pila denge|milte hai|kal milte hai|kal shaam milte hai|bye|good night|take care|chalo bye
    jai shree ram|radhe radhe|ram ram|allah hafiz|khuda hafiz|bas yahi chahiye tha|yahi to chahiye
    main isko confirm karta hu|kripya confirm karein|isse confirm kar dein|aap bhej dijiye
    kal shaam ka samay theek hai|kal shaam ke liye confirm|kal shaam me milta hu|thak gaya hu
    baar baar puchne ki zaroorat nahi|bol diya na|bola to|kitni baar bolu|kah to raha hu
    please be on time|dont forget|dont be late|i will be home|my mom will collect it
    someone will be at home|looking forward to it|waiting for it|cash is ready|i have the money
    sorry for last time|sorry i missed it last time|this time i will be there|no issues at all
    its my gift|its for my daughter|its important|i am home all day|we are all at home
    my brother will be there|mom will be there to take it|tell him to ring the bell
    ring the bell when you come|2nd floor hai|lift kharab hai seedhi se aana|bell baja dena
    ghanti baja dena|gate khula rahega|gate pe aa jaunga|niche aa jaunga lene|neeche mil jaunga"""
)
# A limit, a delay, a question, another day, another place or another wish. No yes is left.
OTHER_TALK = _list(
    """lekin subah|agar baarish nahi hui to|agar main free hua|agar ghar pe hua to|dekhta hu
    dekh ke batata hu|puch ke batata hu|puch lu pehle|mummy se puch lu|sochta hu|thoda ruko|ek min
    abhi nahi|abhi ruko|pehle discount do|paise kam karo|kitna dena hai|kitne paise|kitne baje tak
    kab tak aaoge|kaun aayega|kaise aaoge|kis time|subah better hai|subah ho to accha
    subah aa sakte ho|dopahar me ho sakta hai kya|thoda jaldi ho sakta hai|aaj ho jayega kya
    aaj hi kar do|parso kar do|friday better hai|ek din baad|sunday ko karo|raat ko aana
    raat 10 baje|office pe bhejo|office wale address pe|dusre address pe|naye address pe
    padosi ko de dena|guard ko de dena|gate pe rakh dena|bahar rakh dena|dukaan pe de dena
    dost ke ghar pe|bhai ke ghar bhejna|mummy ke ghar pe|cancel kar do|wapas kar do|nahi chahiye
    rehne do|chhod do|mat bhejo|mat aana|kal mat aana|shaam ko nahi|ghar pe koi nahi hoga
    ghar pe nahi hu|main nahi rahunga|bahar jaa raha hu|gaon jaa raha hu kal|shayad|ho sakta hai
    pata nahi|pakka nahi hai|sure nahi hu|confirm nahi hai|baad me confirm karunga|baad me batata hu
    kal batata hu|shaam ko bataunga|call karo pehle|manager se baat karao|number do driver ka
    online pay kar du|online payment karna hai|address galat hai|pincode galat hai
    flat number galat hai|landmark change karo|mil gaya already|parcel mil gaya|dusra le liya
    har baar yahi bolte ho|pichli baar bhi yahi bola tha|koi aata to hai nahi|koi aaya nahi
    tum log jhooth bolte ho|bakwas service|pagal samjha hai kya|mazak chal raha hai
    lekin cash nahi hai|cash nahi hai mere paas|paise nahi hai abhi|check karke lunga
    pasand aaya to lunga|refund kab milega|bas dekh raha tha|ho gaya kya|kya matlab|kya likha hai
    bata dunga|soch lunga|confirm karunga baad me|main call karunga|phone pe baat karte hai
    time badal do|date change kar do|thoda late aana|der se aana|7 baje ke baad aana|4 baje se pehle
    jaldi aana subah|koi aur din dekh lo|agle hafte|weekend pe|chutti ke din|somvar ko|tuesday ko
    if i am home|if possible morning|let me check|will confirm|only if it is free|but not tomorrow
    how much|who is coming|what time|can you come early|make it morning|send it to my office
    leave it with the guard|give it to my neighbour|i will not be home|nobody will be there
    not sure|maybe|i think so|i guess|wait|call me first|cancel it|send it back|i dont need it
    already got it|you never come|you people always lie|discount please|make it cheaper"""
)

# --- anything but a yes ---------------------------------------------------------------------

NOT_A_YES = _list(
    """nahi|nhi|nai|nahin|na|nope|no|nahi bhai|nhi yaar|nahi ji|ji nahi|bilkul nahi|nahi nahi
    theek nahi hai|thik nhi h|sahi nahi hai|shi nhi h|nahi chalega|nhi chlega|chalega nahi
    galat hai|glt h|galat time hai|ye galat hai|haan lekin|haan par|haan magar|ha pr|ok but
    ok lekin|theek hai lekin|theek hai par|thik h pr|haan agar|haan kya|kya|kya matlab|matlab
    haan bataunga|haan batata hu|ok batata hu|theek hai batata hu|thik h btata hu|dekh ke batata hu
    dekhta hu|dekhte hai|dekhte h|dekhenge|hmm dekhte hai|soch ke batata hu|soch ke bataunga
    sochta hu|sochne do|soch raha hu|puch ke batata hu|puchke btata hu|mummy se puch ke batata hu
    papa se puchta hu|wife se puchna padega|abhi nahi|abhi nhi|abhi mat bhejo|ruko|ruk jao|ruko zara
    ruk ja bhai|wait|wait karo|ek min|ek minute|1 min ruko|thoda ruko|hold on|hold karo|baad me
    bad me|baad mein batata hu|baad me baat karte hai|abhi busy hu|abhi busy hu baad me
    abhi confirm nahi
    pakka nahi hai|pakka nhi h|pata nahi|pta nhi|pata nhi yaar|mujhe nahi pata|mat bhejo|mat bhejna
    mat aana|mat karo|mt bhejo|mt krna|abhi mat karo|rehne do|rhne do|rahne do|rehne dijiye|chhod do
    chod do|chodo|jane do|jaane do|haan rehne do|ok rehne do|theek hai rehne do|cancel|cancel karo
    cancel kar do|cancel krdo|cancl krdo|nahi chahiye|nhi chaiye|nahi chahiye ab|mujhe nahi chahiye
    wapas kar do|wapas bhej do|return kar do|vapas lelo|acha|accha|achha|acha acha|hmm|hmmm|hm
    hmm nahi|hmm pata nahi|pakka|? |sach me|sach me aaoge|pakka aaoge na?|pakka aaoge kya
    kitne baje|kitne baje aaoge|kis time|kitna time lagega|kitna paisa dena hai|kitne paise
    kaun|kaun ho aap|kaun bol raha hai|kon h|kisne bheja|konsa parcel|kaun sa order|kya order hai
    kya hai isme|kyu|kyun|kyu nahi aaye kal|kaise|kab|kab aaoge|kab tak|kahan se|kahan ho abhi
    time change karo|time change krna h|din change karo|date badlo|date badal do|koi aur din
    dusre din|doosra din|kisi aur din|koi aur time|jaldi bhejo|aur jaldi|abhi bhejo|abhi chahiye
    aaj hi chahiye|aaj bhejo|aj hi bhej do|turant bhejo|parso|parso bhejna|parso kar do|nahi parso
    nhi prso|friday ko|friday ko bhejo|subah|subah bhejna|subah kar do|dopahar me|dopahar ko karo
    kal subah|kal dopahar|kl sbh|haan kal subah|haan parso|haan parso shaam|ok kal subah|ok subah
    haan subah|haan dopahar ko|haan dopahar me bhejna|theek hai parso|theek hai subah|thik h sbh
    theek hai par subah|haan par dopahar me|yes but morning|yes but afternoon|ok but not evening
    not tomorrow|not evening|not possible|kal nahi|kal nhi|kal mat aana|kal nahi hu ghar pe
    kal ghar pe nahi hu|kal main nahi hu|kal busy hu|kal possible nahi|kal nahi ho payega
    shaam ko nahi|sham ko nhi|shaam ko nahi hu|shaam ko ghar pe nahi rahunga|evening me nahi
    ghar pe koi nahi hoga|ghr pe koi nhi hoga|main nahi rahunga|mai nhi rhungi|bahar jaa raha hu
    kal bahar ja raha hu|koi nahi milega|nahi milunga|nahi mil paunga|haan agar ghar pe hua to
    agar free hua to|ho sakta hai|ho skta h|shayad|shyd|shayad haan|sayad|dekho kya hota hai
    haan ho sakta hai|maybe|maybe yes|not sure|let me check|ok let me check|i will tell u
    ill tell you
    will let you know|will confirm later|confirm later|later|call me|call karo|call kro pehle
    phone karo|pehle call karo|pehle call karo phir batata hu|number do|driver ka number do
    delivery boy ka number bhejo|manager se baat karao|kisi se baat karao|insaan se baat karao
    discount do|discount milega|kuch discount do|free me do to|free me bhejo|cashback do|refund do
    refund kar do|paise wapas karo|paisa wapas kro|paise online kar du kya|online pay kar sakta hu
    upi chalega|card chalega kya|address change karna hai|address galat hai|address badalna hai
    naya address hai|address change|address dusra hai|office pe bhejo|office bhej do|office me dena
    padosi ko de do|padosi ko dena|guard ko de dena|guard ko dedo|gate pe rakh do|neighbour ko de do
    aap jhooth bol rahe ho|jhuth mat bolo|har baar yahi bolte ho|pichli baar bhi yahi bola tha
    pehle bhi haan bola tha|kitni baar haan bolu koi aata nahi|haan bola tha koi nahi aaya
    haan haan har baar yahi bolte ho|aur nahi to kya|haha ok|lol ok sure|wah kya service hai
    wah bhai wah|kya bakwas hai|bakwas service|chal nikal|chal hat|pagal ho kya|dimag kharab hai kya
    mazak hai kya|kaam nahi hai kya|no|no no|no thanks|no thank you|nah|no way|dont send|do not send
    dont come|dont bother|leave it|forget it|drop it|skip it|stop|stop it|bas karo|band karo
    msg mat karo|message mat karo|mujhe message mat bhejo|not interested|no need|zaroorat nahi
    jarurat nhi h|ab nahi chahiye|already le liya|dusra le liya|mil gaya|mil gya parcel
    mujhe mil gaya|kal mil gaya tha|already received|got it already|wrong number|galat number hai
    maine order nahi kiya|mne order nhi kiya|mera order nahi hai|kiska parcel hai|who is this
    who are you|what is this|what parcel|which order|when|what time|how much|why|why evening
    can you do morning|can it be morning|is morning possible|morning possible|morning please
    morning chahiye|make it morning|make it friday|change to friday|friday better|friday instead
    day after|day after tomorrow|thursday|thursday pls|today|today only|today itself|today please
    ek din baad|1 din baad|uske agle din|next day bhejna|agle hafte|next week|sunday ko|sunday
    haan sunday ko|monday ko|haan monday ko|kal nahi parso|kal shaam nahi kal subah|10 baje
    10 baje aana|2 baje aa jana|raat ko|rat ko aana|raat 10 baje|haan raat ko|haan 9 baje raat ko
    office ke baad batata hu|shaam ko batata hu|sham ko btaunga|kal batata hu|kal bataunga
    kl btata hu|theek hai kal batata hu|ok kal bata dunga|kal call karna
    kal phone karna phir bataunga
    kal shaam ko batata hu|kal shaam tak batata hu|haan kal shaam ko bataunga
    kal shaam tak soch lunga
    kal shaam ko nahi|kal shaam mat aana|kal shaam ko to nahi|kal shaam ko busy hu
    kal shaam ko bahar hu|kal shaam shaadi hai|kal shaam ko ghar pe koi nahi|kal shaam aaoge kya
    kal shaam ko kitne baje|kal shaam?|kal shaam ko?|kal shaam pakka?|kal shaam sure ho
    kal shaam aaye the kya|kal shaam ko koi nahi aaya|kal shaam bhi nahi aaye the
    kal shaam nahi parso shaam|kal shaam ya parso|kal shaam ya subah|haan ya na|han ya nahi"""
)

# --- neither a yes nor a day, after "Which day suits you?" ----------------------------------

NO_DAY = _list(
    """batata hu|btata hu|bata dunga|dekh ke batata hu|soch ke bataunga|baad me batata hu
    kal batata hu|kal bataunga|kl btaunga|kal bata dunga|shaam ko batata hu|sham tak btata hu
    raat ko bata dunga|aaj shaam tak batata hu|kal subah batata hu|kal tak bata dunga
    parso batata hu|parso tak bata dunga|abhi nahi bata sakta|pata nahi|pta nhi|mujhe nahi pata
    kab aaoge|kab aa rahe ho|kitne baje aaoge|kab tak aayega|kab milega|kab bhejoge
    kitne din lagenge
    kal kyu nahi aaye|kal kyu nhi aaya|kal koi nahi aaya|kal to koi nahi aaya|kl koi nhi aya
    kal main ghar pe tha|kal mai ghr pe hi tha|kal shaam main ghar pe tha|kal subah se ghar pe tha
    parso bhi koi nahi aaya|parso main ghar pe thi|kal aaya tha koi|kal call aaya tha
    kal phone aaya tha|kal subah call aaya tha|kal delivery wala aaya tha|kal shaam ko aaya tha
    kal wait karta raha|kal poora din wait kiya|kal shaam tak wait kiya
    aaj subah se wait kar raha hu
    mat bhejo|nahi chahiye|mat aana|kal nahi|aaj nahi|kal mat aana|aaj mat aana|parso nahi
    subah nahi|shaam ko nahi|kal ghar pe nahi hu|kal nahi hu|aaj ghar pe nahi hu|kal bahar hu
    aaj busy hu|kal busy hu|kal nahi ho payega|aaj nahi ho payega|aaj possible nahi hai
    kal possible nahi|kal koi nahi hoga|kal meri shaadi hai|kal shaadi hai ghar me|kal exam hai
    kal match hai|aaj match hai|kal holiday hai kya|kal chutti hai kya
    konsa parcel|kaun sa order|kya order hai|kisne bheja|kaun ho|kaun bol raha hai|kon h aap
    cancel kar do|cancel krdo|return kar do|wapas kar do|nahi chahiye ab|mujhe nahi chahiye
    kal order kiya tha|parso order kiya tha|kal hi order kiya tha|kal cancel kar diya tha
    kal hi cancel kiya tha|kal hi mil gaya|kal mil gaya tha|parcel kal mil gaya|aaj mil gaya
    ruko|ruk jao|wait|ek minute|hold karo|baad me|bad me baat karte h|abhi nahi|abhi busy hu
    haan|ha|haan ji|ok|theek hai|thik h|acha|hmm|ji|done|bhai|hello|hi|sir|suno|are bhai
    discount do|kitna paisa dena hai|kitne ka hai|cod hai kya|paise kitne hai|online pay kar du
    call karo|phone karo|driver ka number do|manager se baat karao|customer care ka number do
    address galat hai|address change karna hai|naya address dena hai|office pe bhejo
    bakwas service|kitni baar bolu|har baar yahi hota hai|jhooth bol rahe ho|koi aaya hi nahi
    koi nahi aaya|koi call nahi aaya|phone hi nahi kiya|not at home|out of station hu
    out of town hu|gaon me hu|bahar hu abhi|abhi office me hu|abhi ghar pe nahi hu
    why didnt you come yesterday|nobody came yesterday|when will it come|when will you come
    who is this|which parcel|what is this|i will tell you|will tell tomorrow
    i will tell you tomorrow
    let me check|call me tomorrow|call me in the evening|kal call karna|kal phone karo
    shaam ko phone karna|subah call karna|kal subah call karna|not today|not tomorrow
    i was home yesterday|yesterday i was home|i ordered yesterday|i cancelled yesterday
    tomorrow is my exam|i dont know|dont know|not sure|maybe
    kal ya parso dekhte hai|dekhte hai kal|kal dekhenge|kl dekhte h"""
)

# --- other wishes ---------------------------------------------------------------------------

CHANGES = [
    (1, MORNING, "kal subah kar do|subah kar do|shaam nahi subah|subah bhejna|morning me karo"),
    (1, MORNING, "sham nhi sbh|shaam ko nahi subah aana|shaam ko nahi kal subah|kal sbh krdo"),
    (1, MORNING, "evening nahi morning|morning kar do|morning better rahega|subah 10 baje kar do"),
    (1, MORNING, "nahi subah|nhi subah ko|nahi kal subah|haan par subah|ok but morning|10 baje"),
    (1, MORNING, "nahi yaar subah bhejna|shaam ko nahi hu subah aa jao|subah aa sakte ho kya"),
    (1, AFTERNOON, "dopahar me kar do|shaam nahi dopahar|dopahar ko bhejna|afternoon me karo"),
    (1, AFTERNOON, "nahi dopahar ko|sham nhi dophar|kal dopahar|2 baje kar do|haan par dopahar me"),
    (1, AFTERNOON, "evening nahi afternoon|nhi dophar me aana|lunch time pe kar do|kl dophar ko"),
    (
        2,
        None,
        "nahi parso|nhi prso|kal nahi parso|parso kar do|parso krdo|parso bhejna|kl nhi prso",
    ),
    (2, None, "kal nahi parso bhejo|parso rakh do|kal busy hu parso bhejo|kal nahi hu parso aana"),
    (2, None, "thursday kar do|thrusday ko krdo|guruvar ko bhejna|7 tarikh kar do|7 ko bhejo"),
    (2, None, "kal nahi thursday ko|kal nhi ho payega parso kr do|haan par parso|uske agle din"),
    (2, None, "uske agle din bhejna|uske next day|kal nahi uske agle din|us se agle din kar do"),
    (3, None, "nahi friday|friday kar do|friday ko krdo|kal nahi friday ko|shukravar ko bhejo"),
    (3, None, "kal nahi 8 tarikh ko|8 ko kar do|friday better rahega|kal busy hu friday ko aana"),
    (2, MORNING, "parso subah|nahi parso subah|kal nahi parso subah|prso sbh krdo|parso sbh ko"),
    (2, MORNING, "thursday subah kar do|parso subah 10 baje|kal nahi hu parso subah aana"),
    (2, EVENING, "parso shaam ko|kal nahi parso shaam ko|prso sham krdo|parso saam ko bhejna"),
    (3, EVENING, "friday shaam|friday sham ko kar do|kal nahi friday shaam ko|fri evening kr do"),
    (3, AFTERNOON, "friday dopahar me|friday ko 2 baje|shukravar dopahar ko bhej do"),
    (0, None, "aaj hi bhej do|aaj kar do|aj hi krdo|aaj bhejo|kal nahi aaj|kal nhi aaj hi chahiye"),
    (0, EVENING, "aaj shaam ko|aaj sham kar do|kal nahi aaj shaam|aj sham ko hi bhejo|aaj 6 baje"),
]

RETURN_YES = _list(
    """haan|ha|haan ji|theek hai|thik h|ok|done|haan kar do|krdo|haan wapas kar do|wapas le lo
    vapas lelo|haan return kar do|return krdo|ha return krdo|haan nahi chahiye|nahi chahiye mujhe
    cancel kar do|haan cancel krdo|yes return it|yes cancel|ok return kar do|le jao wapas
    haan le jao|theek hai wapas bhej do|haan seller ko bhej do|haan mujhe nahi chahiye|bilkul
    haan zaroorat nahi hai|haan bhai le jao|yes please|yes pls|ji|ji haan|pakka|sahi hai"""
)
RETURN_NOT = _list(
    """nahi|nhi|nahi nahi|ruko|wapas mat karo|return mat karo|mat karo return|cancel mat karo
    nahi mujhe chahiye|mujhe chahiye|chahiye mujhe|chaiye bhai|delivery chahiye|mujhe parcel chahiye
    delivery kar do|deliver kar do|kal bhej do|kal delivery karo|haan bhej do|bhej do|bhejdo
    haan kal bhej do|kal shaam ko bhej do|ghar pe hu bhej do|aa jao|le aao|cash ready hai
    main ghar pe hu
    nahi bhai galti se bola|galti se bol diya|galti ho gayi|maine mana nahi kiya|mana nahi kiya tha
    soch ke batata hu|batata hu|baad me|kyu|kya|paise kab milenge|refund kab aayega|kitne din me
    pehle refund do|discount do to rakh lunga|exchange kar do|dusra bhejo|hmm|acha|pata nahi
    not return|dont return|dont cancel|no i want it|i want it|deliver it|bring it|keep it|rakhna hai
    rakh lunga|le lunga main|main le lunga|nahi main le lunga|lena hai mujhe|abhi nahi|wait"""
)
PREPAID_YES = _list(
    """haan|ha|haan ji|theek hai|thik h|ok|done|haan kar do|krdo|online kar do|online krdo
    haan online|link bhej do|ha link bhejo|haan upi kar dunga|yes online|yes send link|ok link bhejo
    haan online pay kar dunga|theek hai upi se kar dunga|bilkul|sahi hai|yes please|kar do online
    haan prepaid kar do|ok gpay kar dunga|yes pls|haan bhai kar do|ji haan"""
)
PREPAID_NOT = _list(
    """nahi|nhi|cash dunga|cash hi dunga|cash de dunga|nahi cash|cash hi theek hai|cod hi rakho
    cod hi chahiye|cash on delivery hi|online nahi|online nhi karunga|online nahi karna
    upi nahi hai|mere paas upi nahi hai|haan cash|ok cash|theek hai cash dunga|ok cash le lena
    delivery pe dunga|delivery ke time dunga|ghar pe dunga paise|cash ready hai|haan cash ready hai
    discount milega kya|discount do to|kitna discount|kitna dena hai|kaise karna hai|safe hai kya
    fraud to nahi|baad me|batata hu|soch ke batata hu|ruko|kyu|hmm|acha|pata nahi|kal shaam bhej do
    not online|no online|no upi|cash only|i will pay cash|only cash|paise nahi hai abhi"""
)
ADDRESS_YES = _list(
    """haan|ha|haan ji|theek hai|thik h|ok|done|sahi hai|shi h|haan sahi hai|haan yahi hai
    yahi address hai|address sahi hai|haan address sahi hai|haan yahi sahi hai|yes correct
    correct hai|bilkul sahi|yes|yes right|ji|ji haan|haan yahi pata hai|pakka|haan kar do|krdo"""
)
ADDRESS_NOT = _list(
    """nahi|nhi|galat hai|glt h|ye galat hai|address galat hai|nahi ye galat hai|pincode galat hai
    number galat hai|ye mera address nahi hai|ye nahi hai|sahi nahi hai|shi nhi h|thik nahi hai
    purana address sahi tha|purane address pe bhejo|haan lekin pincode galat hai
    haan par flat number galat
    ruko|batata hu|baad me|kya|kyu|hmm|acha|location bhejta hu|office ka address do
    dusra address hai
    address change karo|landmark galat hai|street galat hai|not correct|wrong|no"""
)


def _times() -> Iterator[Message]:
    pairs = [(ahead, slot) for ahead in (1, 2, 3, 0) for slot in SLOTS]
    for ahead, slot in pairs:
        if (ahead, slot) == (0, MORNING):
            # It is 11 already.
            continue
        size = 6 if ahead else 3
        days, slots = DAYS[ahead], SLOTS[slot]

        def time(text: str, family: str, a: int = ahead, s: str = slot) -> Message:
            return Message(" ".join(text.split()), "day_slot", "time", family, a, s)

        for words in _some(size * 2, days, slots):
            yield time(_join(*words), "day slot")
        for words in _some(size, slots, days):
            yield time(_join(*words), "slot day")
        for words in _some(size * 3, days, slots, BRING):
            yield time(_join(*words), "day slot bring")
        for words in _some(size, BRING, days, slots):
            yield time(_join(*words), "bring day slot")
        for words in _some(size * 2, HELLO, days, slots, BRING, THANKS):
            yield time(_join(*words), "hello day slot bring thanks")
        for words in _some(size, HELLO, days, slots, SUITS, THANKS):
            yield time(_join(*words), "day slot suits")
        for words in _some(size, ENGLISH_BEFORE, days, slots):
            yield time(_join(*words), "english day slot")
        for words in _some(size, REASONS, days, slots, BRING):
            yield time(_join(*words), "reason day slot bring")
        for words in _some(size, days, slots, BRING, REASONS):
            yield time(_join(*words), "day slot bring reason")
    for ahead, days in DAYS.items():
        for day, bring in _some(20, days, BRING):
            yield Message(_join(day, bring), "day_slot", "time", "day bring", ahead)
        for day in days:
            yield Message(day, "day", "time", "day alone", ahead)
    for slot, names in SLOTS.items():
        for name in names:
            yield Message(name, "slot", "time", "slot alone", None, slot)
        for words in _some(14, HELLO, names, BRING):
            yield Message(_join(*words), "slot", "time", "slot bring", None, slot)
        for words in _some(8, names, SUITS):
            yield Message(_join(*words), "slot", "time", "slot suits", None, slot)


def _answers() -> Iterator[Message]:
    for text in YES:
        yield Message(text, "booking", "yes", "yes")
    for words in _some(90, YES_BEFORE, YES_WITH_THE_TIME, YES_AFTER):
        yield Message(_join(*words), "booking", "yes", "yes and the time")
    for words in _some(340, YES_FIRST, HARMLESS_TALK):
        yield Message(_join(*words), "booking", "yes", "yes and harmless talk")
    for words in _some(420, YES_FIRST, OTHER_TALK):
        yield Message(_join(*words), "booking", "no_yes", "yes and other talk")
    for text in NOT_A_YES:
        yield Message(text, "booking", "no_yes", "not a yes")
    for ahead, slot, texts in CHANGES:
        for text in texts.split("|"):
            yield Message(text, "booking", "time", "change", ahead, slot)
    for text in NO_DAY:
        yield Message(text, "day_slot", "no_time", "no day")
    for asked, agreeing, others in (
        ("return", RETURN_YES, RETURN_NOT),
        ("prepaid", PREPAID_YES, PREPAID_NOT),
        ("address", ADDRESS_YES, ADDRESS_NOT),
    ):
        for text in agreeing:
            yield Message(text, asked, "yes", f"yes to {asked}")
        for text in others:
            yield Message(text, asked, "no_yes", f"not a yes to {asked}")


# A doubt, a delay, a no or a question. With one of these beside it nothing agrees.
TAKES_IT_BACK = _list(
    """nahi|nhi|mat bhejna|mat aana|ruko|rehne do|cancel kar do|baad me batata hu|soch ke batata hu
    puch ke batata hu|lekin subah|par subah|agar koi hua to|pata nahi|koi nahi hoga|nahi hu ghar pe
    parso|friday ko|subah|dopahar me|kab aaoge|kitna paisa|kyu|discount do|address galat hai
    call karo pehle|nahi chahiye|mil gaya already|abhi nahi|shayad|dekhta hu|raat ko|sunday ko"""
)
LOOKS_LIKE_A_YES = _list(
    """haan|ha|haan ji|ok|theek hai|thik h|sahi hai|done|ji|okay|acha|hmm|yes|bhej do|chalo
    haan bhai
    kal shaam|kal sham ko|kal shaam ko bhej do"""
)
# A day beside one of these is told and not asked for.
TELLS_OF_A_DAY = _list(
    """koi nahi aaya|koi nhi aya|main ghar pe tha|mai ghr pe hi tha|call aaya tha|wait kiya
    batata hu|bataunga|btata hu|bata dunga|call karna|phone karna|puch ke batata hu
    ghar pe nahi hu|nahi hu|busy hu|bahar hu|nahi ho payega|mat aana|mat bhejna|nahi|nhi
    possible nahi|koi nahi hoga|order kiya tha|cancel kiya tha|mil gaya tha|dekhte hai|dekhenge"""
)


def _opposites() -> Iterator[Message]:
    for words in _some(330, LOOKS_LIKE_A_YES, TAKES_IT_BACK):
        yield Message(_join(*words), "booking", "no_yes", "a yes and its opposite")
    days = [*DAYS[1][:9], *DAYS[2][:8], *DAYS[3][:4], *DAYS[0][:4]]
    for words in _some(
        260, days, [*NOTHING * 4, *SLOTS[EVENING][:7], *SLOTS[MORNING][:5]], TELLS_OF_A_DAY
    ):
        yield Message(_join(*words), "day_slot", "no_time", "a day in a story")


def every_message() -> tuple[Message, ...]:
    found: dict[tuple[str, str], Message] = {}
    for message in (*_times(), *_answers(), *_opposites()):
        found.setdefault((message.asked, message.text), message)
    return tuple(found.values())
