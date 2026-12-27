"""Hindi and English as people type them on a phone, in Latin letters.

The word lists know one or a few spellings of each word, and nobody can list them all: "sbh",
"suba" and "subeh" are one morning, "kalsubah" is two words, and "6 k bad" is "after 6". So before
the rules read a message, this module writes it in the spelling that they know. It works in
families of sounds and not with single sentences:

1. A day, a part of the day or an hour by its sound: "saam", "dophr", "parsu", "8 bj".
2. Chat English: "dlvr", "aftr", "tym", "b4".
3. Two or three words that were typed as one: "kalsubah", "shaamko", "okbhejdo".
4. Small words and turns of phrase: "k baad", "office ke baad", "lunch se pehle", "agle din".
5. A few words from Mumbai, Punjab and Bihar: "udya sakali", "bhej deo", "thik ba".

Nothing here decides anything. Its result is read by the same strict rules as any other message.
An address and a STOP are never touched: a street can be called "Shyam Nagar".
"""

import re
from collections.abc import Callable, Sequence
from datetime import date, timedelta

from secondknock.contracts import Slot, TemplateRef
from secondknock.understanding.address import split_address
from secondknock.understanding.everyday import ENGLISH, HINDI
from secondknock.understanding.optout import is_opt_out
from secondknock.understanding.words import TIME_WORDS, fold, meaning_of, split_words

_LETTER = r"\w\u0900-\u097f\u0b80-\u0bff"
_START, _END = rf"(?<![{_LETTER}])", rf"(?![{_LETTER}])"
_LATIN_WORD = re.compile(rf"{_START}[a-z0-9]+{_END}")


def _set(words: str) -> frozenset[str]:
    return frozenset(words.split())


def _table(source: str) -> dict[str, str]:
    """`word: spellings`"""
    lines = (line.partition(":") for line in source.strip().splitlines())
    return {said: word.strip() for word, _, spellings in lines for said in spellings.split()}


_EVERYDAY = {
    word
    for line in (*ENGLISH.strip().splitlines(), *HINDI.strip().splitlines())
    for word in line.partition(":")[2].split()
}


def _is_known(word: str) -> bool:
    return word in _EVERYDAY or meaning_of(word) is not None


# --- 1. a time by its sound -------------------------------------------------------------------

# Only for a word that has no other meaning here, so that "sab" and "severe" stay what they are.
_SOUNDS = tuple(
    (re.compile(pattern), word)
    for pattern, word in (
        (r"s[ueo]?b+(?:h|ah?|eh?|ha|he|hah|heh)", "subah"),
        (r"sa?[vw]e+r+(?:e+|a+y?)|sakaa?li|saka+l|sakalchya", "subah"),
        (r"d[ouh]*p+[aeiou]*h?[aeiou]*r+(?:[aeiou]|chya|la)?", "dopahar"),
        (r"(?:sh|s)a+a?h?m+|sha+n?j[he]*|sa+n?jh[ae]*|sandhya(?:kali)?", "shaam"),
        (r"ka+a?l+|kl+|udyaa?|udyach|bhalke", "kal"),
        (r"p[aeu]?r+(?:s|z)+(?:o+|u+|a|au|on|oo+n|un|ou)", "parso"),
        (r"a+j+|a+z", "aaj"),
        (r"t[ou]?m+[oae]?r*[oae]*w+|t[ou]?m+[oae]?r+[oae]+|tomoz?|2m+[oa]?r+[oa]*w?", "tomorrow"),
        (r"ju+m+(?:a+h?|e+|ah)|shukk?a?r(?:v|w|b)a+a?r|su?k+r(?:v|w|b)a+r", "friday"),
        (r"jum+e?raa?t|bris?h?aspat|bh?ispatwa+r|bis?h?patwa+r|bee?rwa+r|bee?fe", "thursday"),
        (r"(?:ch+|s|sh)ani+ch?ar+|(?:s|sh)ani(?:v|w|b)a+r", "saturday"),
        (r"som(?:v|w|b)a+r", "monday"),
        (r"mangal?(?:v|w|b)a+r", "tuesday"),
        (r"bud+h?(?:v|w|b)a+r", "wednesday"),
        (r"gur+u?(?:v|w|b)a+r|veer(?:v|w)?a+r", "thursday"),
        (r"(?:r|ro|ra)(?:v|b)i(?:v|w|b)a+r|a?[ie]i?t(?:v|w)a+r", "sunday"),
    )
)
# These are names or words of their own, so something beside them must tell of a time.
_ONLY_BESIDE_A_TIME = {
    **dict.fromkeys(_set("shyam syam sam shem shaami shami shamme shyaam"), "shaam"),
    **dict.fromkeys(_set("tom tomm"), "tomorrow"),
    **dict.fromkeys(_set("morn mor moning"), "morning"),
    **dict.fromkeys(_set("even evn"), "evening"),
}
_KO = _set("ko nu la tak ke k me mein tk")
_WEEKDAY_IN_TWO = re.compile(
    rf"{_START}(som|mangal|budh|bud|guru|shukra|shukr|sukra|shani|sani|ravi|veer|it)"
    rf" (?:v|w|b)aa?r{_END}"
)
_DAY_AND_KAR = _set("kall kaal kaall")
_CALLS = _set("me us kar karo karna kr kro krna u you back on karke krke karein kare")

# "Sat ko", "fri morning". Alone "sun" is also "listen", and "sat" a greeting.
_SHORT_DAY = re.compile(
    rf"{_START}(mon|tue|tues|wed|thu|thur|thurs|fri|sat|sun)"
    r"(?= (?:ko|morning|afternoon|evening|subah|dopahar|shaam|sham|after|before|mrng|evng|aftn)"
    rf"{_END})"
)
_FULL_DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]

_AFTER_AN_HOUR = re.compile(
    rf"(?P<hour>\d{{1,2}}(?:[:.]\d\d)?) ?(?:b[aei]?j+[aeiy]*|ba[jz]+e+y?|vaje|vajta|bjy|bjay){_END}"
)
_TWO_HOURS = re.compile(rf"{_START}(\d{{1,2}}) (?=(\d{{1,2}}) ?(?:baje|bje|pm|am){_END})")
_FROM_TO = re.compile(
    rf"{_START}(\d{{1,2}})(?: baje)? ke baad (?:aur |and |or )?(\d{{1,2}})(?: baje)?"
    rf" (?:se|ke) (?:pehle|pahle|phle){_END}"
)
_ASKS_TO_COME = (
    r"(?:bhej|aa|le|la|de|deliver|delivery|kar|kr|ko|tak|ke bee?ch|ke bich|chale|theek|thik|ok|mein"
    r"|me"
    r"|send|come|pls|please|plz|free|available|ghar|time|wala|book|schedule|sahi|chahiye)\w*"
)
_BARE_HOURS = re.compile(
    rf"(?<![{_LETTER}/.:-])(\d{{1,2}}) ?(?:se|to|-|–) ?(\d{{1,2}})"
    rf"(?= ?$|[ ,]+{_ASKS_TO_COME}{_END})"
    rf"(?! ?(?:baje|am|pm|ko{_END}))"
)

# --- 2. chat English --------------------------------------------------------------------------

_CHAT = _table(
    """
    send: snd sned sendd sen
    deliver: dlvr dlver delvr delivr dliver delever delivar dilivar dlivr dilever diliver
    delivery: dlvry delivry delvry delevery dilevery dilivery delivary delevry dlvery delivey dilvry
    come: cum
    available: avlbl avlb availble aval avail avlable avaliable avalable availabl
    time: tym tme tiem taym
    next: nxt nex
    after: aftr aftre afta
    before: b4 befor bfore bfr
    around: arnd aroun
    please: plaese plss pleese pleas pliz plij plzzz pleez
    parcel: prcl parcl parsal percel parcle parsel pracel
    order: ordr oder
    morning: moring mornng mornig mrning monin
    evening: evenng evnin eveing evning evenin
    afternoon: afternun aftrnun aftrnon aftenoon
    february: februay februray feburary febuary febrary feburay
    january: janury januray janaury
    can: cn
    theek: theel thekk theekk
    shaam: shsam
    subah: sibah
    yes: yees
    home: hme
    venum: vennum
    anuppunga: anupuga anuppuga anupponga anuppunag
    veetla: vetla vitla veettla
    yaaravadhu: yaaraavdhu yaaravdhu
    thats: tats thts
    """
)
_BETWEEN = re.compile(rf"{_START}(?:btw|bw|btwn|b/w|betn|betwn|in between) (?=\d)")

# --- 3. words typed as one --------------------------------------------------------------------

_TIMES_IN_ONE = _set(
    "kal kl parso prso aaj aj subah sbh subha dopahar shaam sham sam sham friday monday tomorrow"
)
_ENDINGS_IN_ONE = _set(
    """ko me mein tak hi ke ka bhejdo bhejdena bhej bhejna bhejo do dena kardo krdo kar aana aajana
    aao aajao aa jana jao lao ledo lana chalega theek thik hai h pe pr par rahunga hu hoon milunga
    done ok pakka"""
)
_OPENINGS_IN_ONE = _set("ok okay haan han theek thik sahi yes ghar ghr parcel delivery bhej kar aa")
_SHORTEST_IN_ONE = 5
_MOST_IN_ONE = 4


# "Call karke aana" is one wish, and `questions.py` knows it in this spelling.
_ONE_WORD = _set("karke krke samajh")


def _apart(word: str) -> list[str] | None:
    """ "Kalsubah" as "kal" and "subah". None if a piece of it is unknown."""
    if len(word) < _SHORTEST_IN_ONE or not word.isalpha() or word in _ONE_WORD:
        return None
    for size in range(len(word) - 1, 1, -1):
        first = word[:size]
        if first not in _TIMES_IN_ONE and first not in _OPENINGS_IN_ONE:
            continue
        if rest := _pieces(word[size:], _MOST_IN_ONE - 1):
            return [first, *rest]
    return None


def _pieces(word: str, most: int) -> list[str] | None:
    if not most:
        return None
    if word in _TIMES_IN_ONE or word in _ENDINGS_IN_ONE:
        return [word]
    for size in range(len(word) - 1, 0, -1):
        first = word[:size]
        if (first in _TIMES_IN_ONE or first in _ENDINGS_IN_ONE) and (
            rest := _pieces(word[size:], most - 1)
        ):
            return [first, *rest]
    return None


# --- 4. small words and turns of phrase -------------------------------------------------------

_BAAD = r"(?:baad|bad|baadh|bd|baat)"
_PEHLE = r"(?:pehle|pahle|phle|pehele|phele|pahile|pehla|pehl)"
_KE = r"(?:ke|k|se|sy)"
# Not school or college: they end at any time between noon and five.
_WORK = r"(?:office|ofc|offc|ofis|offis|kaam|work|job|duty|shift)"
_MEAL = r"(?:lunch|khane|khana|khaane|lunch break)"
_BACK_FROM = (
    r"(?: (?:se )?(?:aane|aa ne|ane|lautne|wapas aane|nikalne|chhutne|chutne|chootne|khatam hone"
    r"|over hone|free hone|jane|aa jane))"
)


def _phrase(pattern: str) -> re.Pattern[str]:
    return re.compile(f"{_START}(?:{pattern}){_END}")


_OF_THE_DAY = (
    r"(?: of (?:the )?day| (?:me|mein|main|ke time|time))?"
    r"(?! (?:of|payment|amount|paise|money|price))"
)
_ANY_DAY = (
    r"(?:kal|parso|aaj|tomorrow|today|(?:mon|tues|wednes|thurs|fri|satur|sun)day"
    r"|(?:som|mangal|budh|guru|shukra|shani|ravi)var)"
)
_SLOT = r"(?:subah|dopahar|shaam|morning|afternoon|evening)"
_SLOT_IN_TAMIL = (
    r"(?:morning|afternoon|evening|night|kaa?lai(?:la)?|kaa?laila|ma(?:th|dh)iya+n?a*m"
    r"|saa?ya[nm]g?h?aa?lam|maa?lai(?:la)?)"
)
_ABOUT = " "  # Dropped like an empty text, but not from an answer without a word of a yes.
_PHRASES: tuple[tuple[re.Pattern[str], str], ...] = (
    (_phrase(r"day after (?:tmrw|tmr|tmrow|tmw|2moro|tomo)"), "day after tomorrow"),
    # "Bhejdoo" is one long "do", and "kardo" no card.
    (_phrase(r"bhe?j ?doo+"), "bhej do"),
    (_phrase(r"k[ae]?r ?doo*"), "kar do"),
    (re.compile(rf"^a+m+a* s[ae]r+[iy]+(?:nga)?{_END}"), "aama sari"),
    # "Let us do it", "yes da" and "I said yes, didn't I": the plain words have their rules already.
    (_phrase(r"pann?i[rd]a?la+m"), "pannunga"),
    (_phrase(r"a+ma+ ?n?nu (?:dhan |than )?sonnen(?: ?l[ae])?|aama+ l[ae]"), "aama"),
    (re.compile(r"^a+m+a*(?=,? (?:amma|appa|anna|akka|yaar[a-z]+|anup+|pann|correct))"), "aama"),
    # "Send na bhaiya" begs. The "na" refuses nothing.
    (
        _phrase(
            r"(?P<go>send|bring|deliver|come|bhejo|bhejdo|lao) na"
            r"(?= (?:bhai|bhaiya|please|sir|yaar)|$|[.,!])"
        ),
        r"\g<go>",
    ),
    # Thanks and a blessing at the end, in the ways of older people.
    (
        _phrase(
            r"thanking you|(?:thanks|thank you|thankyou) (?:so much )?in advance"
            r"|(?:jee?te|jee?ti) rah?o|khush rah?o|bhagwan (?:aapka )?bhala kare"
            r"|kadavul aa?sir?vaa?dh?am"
        ),
        "thanks",
    ),
    # "I'd go for evening" chooses, and so does "subah ko hi milta hoon ghar par".
    (
        _phrase(rf"i(?:d| would|ll| will)? (?:go for|prefer)(?= (?:the )?{_SLOT})"),
        "",
    ),
    (
        _phrase(
            rf"(?P<slot>{_SLOT}|sham|saam|dophar|duphar) (?:ko |me |mein )?hi"
            r" mil(?:ta|ti|te|unga|ungi|enge)"
            r"(?: (?:hoon|hu|hun|hain|hai))?(?: ghar (?:par|pe|pr|me))?"
        ),
        r"\g<slot> ko ghar par rahunga",
    ),
    (_phrase(rf"busy(?= do (?:it )?(?:{_SLOT}|today|tomorrow|day after|on |[a-z]+day))"), "busy,"),
    # "Kaalaila vechukonga": put it in the morning. "Kaalaila time enaku set aagum": it suits me.
    (
        _phrase(
            rf"(?P<slot>{_SLOT_IN_TAMIL}) (?:v[ae]ch[iu]k+o+nga|(?:time )?(?:enak+u )?set a+g?um)"
        ),
        r"\g<slot> anuppunga",
    ),
    # "Mummy k ghar" and "6 k bad"
    (
        _phrase(rf"k(?= (?:{_BAAD}|{_PEHLE}|time|tym|aas|pass?|din|bee?ch|bich|liye|ghar|andar))"),
        "ke",
    ),
    (_phrase(rf"(?P<hour>[1-9]|1[0-2]) (?:baje )?ke {_BAAD}"), r"\g<hour> baje ke baad"),
    (_phrase(r"(?<=\d din )(?:bad|baadh|bd|ke bad|ke baad)"), "baad"),
    (_phrase(r"(?<=din )(?:bad|baadh)"), "baad"),
    (_phrase(r"(?<=baje )(?:ke )?(?:bad|baadh|bd)"), "ke baad"),
    (_phrase(r"(?<=baje )ke (?:aas ?paas|as ?pas|aaspas|around|kareeb|karib)"), _ABOUT),
    (_phrase(r"bad (?:me|mein|mai|m)"), "baad me"),
    (_phrase(r"tarik|tareek|tarikh|taareekh|tarekh|tareeq|tarek|tarkh|tarrikh"), "tarikh"),
    # The part of the day that a workday leaves open.
    (_phrase(rf"{_WORK} (?:ke time|time|timing) {_KE} {_BAAD}"), "shaam ko"),
    (
        _phrase(
            rf"(?<!day )(?:after|aftr) (?:the |my )?"
            rf"(?:{_WORK}|office hours|working hours)(?: hours)?"
        ),
        "shaam ko",
    ),
    (_phrase(rf"{_WORK}{_BACK_FROM}? {_KE} {_BAAD}"), "shaam ko"),
    (_phrase(rf"{_WORK}{_BACK_FROM}? {_KE} {_PEHLE}"), "subah"),
    (_phrase(rf"(?:before|b4) (?:{_WORK}|school|college|lunch(?: time)?|noon)"), "subah"),
    (_phrase(rf"{_MEAL} {_KE} {_PEHLE}"), "subah"),
    (_phrase(rf"(?:nashte|naashte|breakfast|nashta) {_KE} {_BAAD}|after breakfast"), "subah"),
    (_phrase(rf"{_MEAL} {_KE} {_BAAD}|(?<!day )(?:after|post) lunch"), "dopahar"),
    (_phrase(r"(?:chal|chl) (?:jayega|jaega|jaayega|jayegi|jyega|jega)"), "chalega"),
    (_phrase(r"lunch (?:ke )?(?:time|tym|break|hour|hours)(?: (?:me|mein|pe|par|ko))?"), "dopahar"),
    (_phrase(r"(?:before|b4) 12(?: baje)?|12 se pehle|12 baje se pehle"), "subah"),
    # "Subah ke time", "morning time me"
    (
        _phrase(
            r"(?P<slot>subah|dopahar|dophar|shaam|sham|morning|afternoon|evening)"
            r" (?:(?:ke|ka|ki) )?(?:time|tym|waqt|samay|taim|wakt)(?: (?:me|mein|pe|par|ko))?"
        ),
        r"\g<slot>",
    ),
    (_phrase(r"after noon"), "afternoon"),
    # Beside a day. Alone, `short_answers.py` reads it.
    (_phrase(rf"(?:in )?(?:the )?(?:first|1st) half{_OF_THE_DAY}"), "subah"),
    (_phrase(rf"(?:in )?(?:the )?(?:second|2nd|secnd) half{_OF_THE_DAY}"), "dopahar"),
    # No comma: "i dont want it take it back". "I don't want to return it" says the opposite.
    (
        re.compile(
            rf"({_START}(?:dont|do not|didnt) (?:want|need)"
            r"(?: (?!(?:to|you|u|him|them|anyone)(?!\w))[a-z]+){1,5})"
            r"(?= (?:(?:just|please|pls|plz) )?(?:take|send|return|collect)"
            rf" (?:it|this|that|(?:your|the) [a-z]+)(?: back)?{_END})"
        ),
        r"\1,",
    ),
    # No comma: "kal nahi rahunga parso aao" is "kal nahi rahunga, parso aao". Only after a day,
    # because "koi nahi hoga kal" has no second one.
    (
        re.compile(
            rf"({_START}{_ANY_DAY}(?: [a-z]+){{0,4}} (?:nahi|nhi|nai|nahin)"
            r" (?:rahunga|rahungi|rahenge|milunga|milungi|milenge|hounga|hoga|hogi|honge|hu|hoon"
            r"|hai|ho payega|ho paega|ho sakta|hoga koi|chalega|aana|bhejna))"
            rf"(?= {_ANY_DAY}{_END})"
        ),
        r"\1,",
    ),
    # "Nahi bhai mujhe chahiye": the no is one word, and they want it.
    (
        re.compile(
            r"^(?:nahi|nhi|nai|nahin|no)(?: (?:nahi|nhi|no|bhai|bhaiya|bhaiyya|ji|yaar|sir))+"
            r"(?= (?:mujhe|muje|mereko|mere ko|hame|hume|humko)"
            r"(?: (?:to|toh|ye|yeh|wo|parcel|order|saman|saaman))* (?:chahiye|chaiye|chahie|chaie))"
        ),
        "no,",
    ),
    # "Thik h", "milte h"
    (re.compile(rf"(?<=\w )h{_END}"), "hai"),
    (_phrase(r"(?:ab|abb|iss) ki (?:baar|bar)|ab?ki (?:baar|bar)|iss (?:baar|bar)"), "is baar"),
    # "Send it in the morning na" asks nicely. Only a "na" before the verb says no.
    (
        re.compile(
            rf"({_START}(?:send|bring|deliver|come|book|bhej|bhejo|bhejna|bhejdo|aana|aao|aa jao"
            r"|aa jana|lana|laana|le aana|kar do|karo|kardo|krdo|de do|dedo)"
            r"(?: [a-z0-9]+){0,5}) na$"
        ),
        r"\1",
    ),
    # "Haan, par pakka aana": the "but" takes nothing back.
    (
        _phrase(
            r"(?:par|pr|but|lekin|magar|bas)(?= (?:(?:is baar|please|plz|pls|zara) )?"
            r"(?:(?:pakka|time pe|time par|time se|zaroor|jarur|sahi time pe|dhyan se) "
            r"(?:aana|aa jana|bhejna|lana|laana|bhej dena)|(?:be|come|reach) on time"
            r"|dont be late|late mat (?:karna|aana|hona)|der mat karna|miss mat karna"
            r"|bhool mat jana|mat bhoolna|bhoolna mat|dont forget)"
            r"(?: (?:is baar|please|plz|pls|bhai|bhaiya|yaar|ok|ji|haan))*(?:$|[.!]))"
        ),
        "",
    ),
    (_phrase(rf"day after(?= {_SLOT})"), "parso"),
    (
        _phrase(r"(?P<n>[2-9]|\d\d|do|teen|two|three) (?:din|days?) (?:bad|baadh|later|aftr)"),
        r"\g<n> din baad",
    ),
    # "Kal shaam sure ho" asks us.
    (re.compile(rf"{_START}sure ho(?: na| kya)?$"), "sure ho?"),
    # "Koi na koi" is somebody, and its "na" refuses nothing.
    (_phrase(r"koi na koi|koi n koi|koi ya koi"), "koi"),
    (_phrase(r"(?:mangwana|mangana|mangwani|mangvana|mangwaana) (?:hai|h|he|tha)"), "chahiye"),
    # "Hmm ok" agrees as much as "ok" does.
    (
        _phrase(
            r"h+m+(?= (?:ok|okay|okk|k|theek|thik|tik|teek|haan|ha|han|haa|sahi|done|chalo|yes"
            r"|kar do|krdo"
            r"|bhej do|bhejdo)(?!\w))"
        ),
        "",
    ),
    (_phrase(r"(?:oki|okie|okey|okay|ok) (?:doki|dokie|dokey)"), "ok"),
    (
        _phrase(
            r"(?P<yes>ok|okay|haan|ha|han|yes|theek hai|thik hai|thik h|theek h) (?:g|jii|jee)"
        ),
        r"\g<yes> ji",
    ),
    (
        _phrase(
            r"(?P<fine>theek|thik|teek|tik|sahi|changa) (?:aa|ba|baa|ae|ahe|aahe|e)"
            r"(?= *(?:$|[,.!]|ji|g|bhai|bhaiya|sir|ok))"
        ),
        r"\g<fine> hai",
    ),
    (_phrase(r"changa(?: hai)?|vadhiya|wadiya|vadiya"), "badhiya"),
    (_phrase(r"(?:pls|plz|please|plss) do(?= *(?:$|[,.!]))"), "please do it"),
    # Polite and rude endings from Punjab and Delhi: "bhej deo", "kar diyo", "le aaiyo".
    (
        _phrase(
            r"(?P<verb>bhej|kar|kr|de|la|rakh|bhijwa|bhejwa|karwa|laga|pahucha|pahuncha)"
            r" (?:deo|dyo|deyo|diyo|dio|dijo|dijiyo|diyoo|dya)"
        ),
        r"\g<verb> do",
    ),
    (_phrase(r"(?P<verb>bhej|le aa|aa|kar)(?:iyo|jaiyo|io)"), r"\g<verb> jana"),
    # Mumbai
    (_phrase(r"(?:pathva|pathwa|pathav|pathavun dya|pathvun dya|pathavaa)(?: na)?"), "bhej do"),
    (_phrase(r"nako|nakko|nakoy"), "nahi"),
    (_phrase(r"pahije|pahijet|paahije|hava|havay|havi"), "chahiye"),
    (_phrase(r"chalel|chaalel|challel"), "chalega"),
    # "Kar dein" is the polite "kar do".
    (
        _phrase(
            r"(?P<verb>bhej|kar|kr|krwa|karwa|bhijwa|bhejwa|pahuncha|pahucha|rakh|book|confirm kar)"
            r" (?:dein|den|dain|dijiyega|dijiega|dijyega|dijie|dijye|dijiyo|dijeye|dejiye)"
        ),
        r"\g<verb> do",
    ),
    # "Achha? Monday is fine" wonders, and then says what they want.
    (
        re.compile(
            r"^(?:o+h? |are |arre )?(?:a+c+h+a+|really|sach|sachi|oh)\s*\?+\s+(?=\w)"
            r"(?=(?:.*\W)?(?:haan|ha|yes|ok|okay|theek|thik|sure|done|bhej do|kar do|book)(?!\w))"
        ),
        "oh ",
    ),
    # "No morning is hard for me" refuses the morning, and nothing after it.
    (
        _phrase(
            rf"(?:(?:no|nahi|nope),? )?(?:in |at )?(?:the )?(?P<slot>{_SLOT})"
            r"(?: (?:me|mein|ko|time))?"
            r" (?:is |will be |would be |wala )?"
            r"(?:(?:a bit|a little|very|too|really|thoda|bahut|bohot) )*"
            r"(?:hard|difficult|tough|tricky|inconvenient|mushkil|a problem|not convenient"
            r"|not suitable|dikkat|problem|muskil)"
            r"(?: (?:hai|h|hoga|hogi|for me|for us|mere liye|se))*"
            r"(?! (?:nahi|nhi|nahin|nai|na|mat|hoga|hogi|hai|h)(?!\w))"
        ),
        r"\g<slot> not possible,",
    ),
)

# --- "the next day" ---------------------------------------------------------------------------

_NEXT_DAY = _phrase(
    r"(?:(?:uske|us ke|uss ke|usse|us se|iske) (?:agle|dusre|next|baad wale|baad ke)"
    r" (?:din|day|roz)"
    r"|(?:the )?(?:next|following) day|agle (?:din|roz|day))"
)
_A_DAY_BEFORE = _phrase(
    r"(?:ek|1) din pehle|(?:one|a|1) day (?:before|earlier)|us(?:se|ke)? pehle wale din"
)
_NEXT_DAY_OF = re.compile(
    r"(?:kal|parso|tomorrow|yesterday|aaj|today|\d|day) ?(?:ke |of |se )?(?:the )?$"
)
_DAY_NAMED = re.compile(
    rf"{_START}(aaj|today|kal|tomorrow|parso|(?:mon|tues|wednes|thurs|fri|satur|sun)day"
    r"|(?:som|mangal|budh|guru|shukra|shani|ravi)var|\d{1,2}(?:st|nd|rd|th)?"
    rf"(?= (?:ko|tarikh|jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec))){_END}"
)
_DAY_AFTER = {
    "aaj": "kal",
    "today": "kal",
    "kal": "parso",
    "tomorrow": "parso",
    "parso": "3 din baad",
}
_MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]


def _shown_day(question: Sequence[TemplateRef]) -> date | None:
    refs = {ref.key: ref.params for ref in question}
    if "confirm" not in refs or "detail_reattempt" not in refs:
        return None
    return date.fromisoformat(refs["detail_reattempt"]["date"])


def _with_next_day(folded: str, question: Sequence[TemplateRef]) -> str:
    """ "Uske agle din", after we have shown a day, is the day after that one."""
    shown = _shown_day(question)

    def named(days: int) -> Callable[[re.Match[str]], str]:
        def word(match: re.Match[str]) -> str:
            before = match.string[: match.start()]
            if _NEXT_DAY_OF.search(before):
                return match[0]
            if days > 0 and (days_named := _DAY_NAMED.findall(before)):
                # "Not tomorrow, the day after it"
                return _DAY_AFTER.get(days_named[-1], match[0])
            if shown is None:
                return "kal" if days > 0 else match[0]
            day = shown + timedelta(days=days)
            return f"{day.day} {_MONTHS[day.month - 1]}"

        return word

    return _A_DAY_BEFORE.sub(named(-1), _NEXT_DAY.sub(named(1), folded))


# --- the whole message ------------------------------------------------------------------------


def _is_time(word: str) -> bool:
    return meaning_of(word) in TIME_WORDS


_AFTER_A_DAY = _set("ko hi ke k din baad bad only wale tarikh tarik tareek tareekh tarek")
_TARIKH = re.compile(r"ta+r(?:i|ee|e)kh?")


def _follows_a_time(words: Sequence[str], i: int) -> bool:
    """True after "kal", "7 jan ko" and "do din baad"."""
    while i and words[i - 1] in _AFTER_A_DAY:
        if words[i - 1] in ("baad", "bad", "ko") and i > 1 and words[i - 2][:1].isdigit():
            return True
        if _TARIKH.fullmatch(words[i - 1]) and i > 1 and words[i - 2].isdigit():
            return True
        if words[i - 1] == "din" and i > 1 and words[i - 2] in ("do", "teen", "ek"):
            return True
        i -= 1
    return i > 0 and (_is_time(words[i - 1]) or meaning_of(words[i - 1]) == "far")


def _respelled(words: Sequence[str], i: int) -> str:
    word = words[i]
    before = words[i - 1] if i else ""
    after = words[i + 1] if i + 1 < len(words) else ""
    if word in _CHAT:
        return _CHAT[word]
    if word in _DAY_AND_KAR:
        return word if after in _CALLS else "kal"
    if slot := _ONLY_BESIDE_A_TIME.get(word):
        # "Kal shyam ko" is an evening, and "Shyam ko de dena" gives the parcel to him.
        beside = _follows_a_time(words, i) or (slot == "tomorrow" and _is_time(after))
        # The whole message, after "Which part of the day?"
        alone = len(words) == 1 or (len(words) == 2 and after in _KO and slot != "tomorrow")
        return slot if beside or (alone and before == "") else word
    if _is_known(word):
        return word
    for sound, meant in _SOUNDS:
        if sound.fullmatch(word):
            return meant
    if apart := _apart(word):
        return " ".join(apart)
    return word


def in_known_spelling(
    text: str, question: Sequence[TemplateRef], *, expecting_address: bool = False
) -> str:
    """The same message in the spelling of our word lists. Unchanged if there is nothing to do."""
    if not re.search(r"[a-zA-Z]", text):
        return text
    folded = fold(text)
    is_about_address = not _FOR_THE_ADDRESS.isdisjoint(ref.key for ref in question)
    if is_about_address and _SAME_ADDRESS.fullmatch(folded):
        # "That's my only address" is no new one.
        return "address is correct"
    if expecting_address:
        return text
    spelled = _spelled(folded, question)
    if spelled == folded or is_opt_out(text) or split_address(text, False)[0] is not None:
        return text
    return spelled


# --- anger beside a refusal -------------------------------------------------------------------

_REFUSES = re.compile(
    rf"{_START}(?:(?:nahi|nhi|nai|nahin) (?:chahiye|chaiye|chahie|lena|lunga|lungi|lenge|mangta)"
    r"|(?:chahiye|chaiye|lena) (?:hi )?(?:nahi|nhi|nai|nahin)"
    r"|(?:dont|do not|didnt|never) (?:want|need|wanted)"
    r"|take (?:it|this|that|(?:your|ur|the)(?: [a-z]+){1,2}) back"
    rf"|(?:wapas|vapas|waapas|wapis) (?:le|lo|lelo|kar|karo|kardo|krdo|bhej)){_END}"
)
_SENT_AWAY = _phrase(r"(?:fuck|piss|bugger) off|fuck you|get lost|go to hell|shut up")
_YOUR_PARCEL = re.compile(
    rf"{_START}(?:tera|tere|tumhara|tumara|tumhare|apna|apne|aapka) "
    r"(?=(?:parcel|order|sama+n|saama+n|product|item|maal|delivery)(?!\w))"
)
_MORE_INSULTS = _table(
    """
    shit: shitty shity shitt fukin fcking fking fuckin
    saale: sala saaley saley saalo
    """
)


def _without_anger_inside(folded: str) -> str:
    """ "Shit. I dont want your parcel" for "I dont want your shitty parcel".

    They are angry, and they also say what to do with the parcel.
    """
    if not _REFUSES.search(folded):
        return folded
    anger: list[str] = []

    def taken_out(match: re.Match[str]) -> str:
        word = _MORE_INSULTS.get(match[0], match[0])
        if meaning_of(word.split()[0]) != "insult" and " " not in word:
            return match[0]
        anger.append(word)
        return ""

    rest = _LATIN_WORD.sub(taken_out, _SENT_AWAY.sub(taken_out, folded))
    if not anger:
        return folded
    rest = _YOUR_PARCEL.sub("", rest)
    return f"{'. '.join(anger)}. {re.sub(r' {2,}', ' ', rest).strip(' ,.!')}"


# --- the address that we have -----------------------------------------------------------------

_FOR_THE_ADDRESS = frozenset(
    {"open_address", "open_address_house", "open_address_landmark", "ask_address"}
)
_ADDRESS = r"(?:address|adress|addres|addrs|addr|pata)"
_IS = r"(?:hai|h|he|hain)"
_SAME_ADDRESS = re.compile(
    r"(?:(?:yes|yeah|haan|ha|han|ji|ok|okay|bhai|bhaiya|sir|hello|hi)[ ,.]+){0,3}(?:"
    rf"(?:thats?|this|it|its)(?: is)? (?:my|our|the) only(?: one)? {_ADDRESS}(?: (?:i|we) have)?"
    rf"|(?:thats?|this|it|its)(?: is)? (?:my|our|the)(?: (?:correct|right|same|full|complete))?"
    rf" {_ADDRESS}(?: only)?"
    rf"|only this {_ADDRESS}|this {_ADDRESS} only|this only(?: is)?(?: my)? {_ADDRESS}"
    rf"|(?:i|we) (?:only have|have only)(?: (?:one|this|that|a single))? {_ADDRESS}(?: only)?"
    rf"|(?:there is |i have |we have )?no other {_ADDRESS}(?: (?:i|we) have)?"
    rf"|(?:my |the )?{_ADDRESS} is (?:the )?(?:same|correct|right|fine) only"
    rf"|(?:my|our) {_ADDRESS} is (?:the )?same"
    rf"|(?:yahi|yehi|yhi|wahi|vahi|wohi)(?: (?:mera|hamara|to|hi|sahi|ek))* {_ADDRESS} {_IS}"
    rf"|(?:mera |hamara )?(?:to )?(?:ek hi|bas yahi|bas ek|sirf yahi|yahi ek|sirf ek|bas ek hi)"
    rf" {_ADDRESS} {_IS}"
    rf"|(?:mera |hamara )?{_ADDRESS} (?:(?:to|toh|bhi|bas|bilkul) )*"
    rf"(?:wahi|same|yahi|yehi|ek hi|sahi)(?: hi)? {_IS}"
    rf"|(?:mera |mere paas |hamara )?(?:koi )?(?:aur|dusra|doosra|dusara|or|other)(?: koi)?"
    rf" {_ADDRESS} (?:nahi|nhi|nai|nahin) {_IS}"
    r")(?:[ ,.]+(?:mera|hamara|bas|only|bhai|bhaiya|sir|ji|yaar|please|bro))*[ .!]*"
)


def _full_day(match: re.Match[str]) -> str:
    return next(day for day in _FULL_DAYS if day.startswith(match[1][:3]))


# "No need", after "Shall we deliver it again or return it?", wants no parcel. "No need to return
# it" is something else.
_NO_NEED = re.compile(
    rf"{_START}no need(?: (?:it|this|of it|of this|for it|now|any ?more|yaar|bro|bhai|sir))*"
    r"(?=\s*(?:$|[.,!]))"
)
_DELIVER_OR_RETURN = frozenset({"open_refused", "ask_deliver_or_return"})


_GUESSED_PARTS = {"morning": "subah", "afternoon": "dopahar", "evening": "shaam ko"}
_WORD_OF_A_YES = re.compile(
    rf"{_START}(?:ha+n*|haan|yes|yess|yep|yeah|ya|ok|okay|okk|k|ji|theek|thik|thk|sahi|done|fine"
    rf"|perfect|great|good|chalega|confirm|confirmed|pakka|sure|works){_END}"
)


def _guesses_to_leave_out(folded: str, question: Sequence[TemplateRef]) -> frozenset[str]:
    """After "tomorrow evening, shall I book it?", "come after office" has no word of a yes.

    To read it as "come in the evening" would book on our own guess. So it stays as it is written,
    and we ask again. The same goes for the "around" of "around five", which we drop elsewhere.
    """
    if _shown_day(question) is None or _WORD_OF_A_YES.search(folded):
        return frozenset()
    shown = next(ref.params.get("slot") for ref in question if ref.key == "detail_reattempt")
    return frozenset({_ABOUT, _GUESSED_PARTS.get(shown or "", _ABOUT)})


def _spelled(folded: str, question: Sequence[TemplateRef]) -> str:
    folded = _without_anger_inside(folded)
    folded = _BETWEEN.sub("between ", folded)
    folded = _WEEKDAY_IN_TWO.sub(r"\1var", folded)
    folded = _SHORT_DAY.sub(_full_day, folded)
    folded = _AFTER_AN_HOUR.sub(r"\g<hour> baje", folded)
    found = list(_LATIN_WORD.finditer(folded))
    words = [match.group() for match in found]
    for i in range(len(found) - 1, -1, -1):
        word = _respelled(words, i)
        folded = f"{folded[: found[i].start()]}{word}{folded[found[i].end() :]}"
    guesses = _guesses_to_leave_out(folded, question)
    for pattern, plain in _PHRASES:
        if plain not in guesses:
            folded = pattern.sub(plain, folded)
    if not _DELIVER_OR_RETURN.isdisjoint(ref.key for ref in question):
        folded = _NO_NEED.sub("i dont want it", folded)
    folded = _with_hours(folded)
    folded = _with_next_day(folded, question)
    return re.sub(r" {2,}", " ", folded).strip()


def _with_hours(folded: str) -> str:
    def both(match: re.Match[str]) -> str:
        first, last = int(match[1]), int(match[2])
        # "10 11 baje" is from ten to eleven. "6 10 baje" may be the 6th at ten.
        return f"{first} se " if (last - first) % 12 in (1, 2) and last <= 12 else match[0]

    def bare(match: re.Match[str]) -> str:
        first, last = int(match[1]), int(match[2])
        is_hours = 1 <= first <= 12 and 1 <= last <= 12 and 1 <= (last - first) % 12 <= 5
        return f"{first} se {last} baje" if is_hours else match[0]

    folded = _FROM_TO.sub(r"\1 se \2 baje", folded)
    return _BARE_HOURS.sub(bare, _TWO_HOURS.sub(both, folded))


_PARTS_OF_THE_DAY = frozenset(slot.value for slot in Slot)


def names_two_parts_of_the_day(text: str) -> bool:
    return len(_PARTS_OF_THE_DAY & set(map(meaning_of, split_words(fold(text))))) > 1
