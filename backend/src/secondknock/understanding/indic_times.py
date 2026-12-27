"""Days, dates and parts of the day as people write them in Tamil and in Hindi letters.

Tamil joins its endings to the word and is typed as it is spoken, so one Thursday has dozens of
spellings: "வியாழக்கிழமை", "வியாழ கெழம", "viyazhakizhamai", "vyalan kilamai". A list of whole words
always misses the next one. Here a pattern describes the stem and the ending, and one plain word
that the vocabulary knows takes the place of both.

All functions take text that `fold` has cleaned. They only give a day a better known name, and
nothing here makes a yes out of a message.
"""

import re

_LETTER = r"\w\u0900-\u0963\u0966-\u097f\u0b80-\u0bff"
_START, _END = rf"(?<![{_LETTER}])", rf"(?![{_LETTER}])"
# Any Tamil ending, but not "before", "from" and "until": they say more than the time itself.
_ENDING = r"(?:(?!குள்|லேர்ந்து|லிருந்து|லேந்து|வரை)[\u0b80-\u0bff])*"


def _whole(*ways: str) -> re.Pattern[str]:
    return re.compile(rf"{_START}(?:{'|'.join(ways)}){_END}")


# --- dates ----------------------------------------------------------------------------

_LATIN_DATE = r"(?:[td]h?e+(?:th|dh|d)i)(?:yila|yil|la|le|k?ku|andru)?"
_AT_A_NUMBER = r"(?:ஆம்|ஆந்|ாம்|ாந்|ம்|ந்|ன்|ஆவது|ாவது|வது|aa?m|aa?n|m|n|a*(?:vadhu|vathu)|th)"
# "7ம் தேதி", "7-ஆம் தேதி", "7ந்தேதி", "7aam thethi", "7am thedhi".
_NUMBERED_DATE = re.compile(
    rf"{_START}(\d{{1,2}}) ?-? ?{_AT_A_NUMBER}? ?-? ?(?:(தேதி){_ENDING}|{_LATIN_DATE}){_END}"
)
# "எட்டாந்தேதி" and "ettaandhethi" are two words that are said as one.
_JOINED_DATE = re.compile(rf"{_START}([\u0b80-\u0bff]{{1,12}}ா)[நம]்(?=தேதி)")
_JOINED_LATIN_DATE = re.compile(rf"{_START}([a-z]{{2,12}}?a+)[mn](?={_LATIN_DATE}{_END})")
# "7th vandhurunga", "7th anju manikku": before a verb or an hour, and not before a floor.
_ORDINAL_AS_DATE = re.compile(
    rf"{_START}(\d{{1,2}})(?:st|nd|rd|th) (?=(?:van|vaan|anup|kond|kud|kod|kedu|send|thaa?ng)|"
    r"\S+ manik+u)"
)
_HINDI_DATE = _whole("तारिख", "तारीक", "तारिक", "तरीख", "तारीख़")
_THAT_DAY = (
    r"(?:அன்னிக்க[ுி]|அன்னைக்க[ுி]|அன்றைக்கு|அன்னக்க[ுி]|அன்று|ann?[ai]+k+[iu]|andru|anru"
    r"|andraikku)"
)

# --- days of the week -----------------------------------------------------------------

_KIZHAMAI = r"k+[iey]{1,2}(?:zh|lz|l|z|r)h?[aeiu]?m+[aeiy]*(?:yila|yile|yil|ila|la|le|k?k[iu]|nu)?"
_KIZHAMAI_IN_TAMIL = rf"(?:க்)?[ -]?க[ிெீ][ழளல]ம{_ENDING}"
_WEEKDAYS = {
    ("திங்கள்", "thingal"): (r"திங்க(?:ள்|ட்|ல்)?", r"th?inga?[lt]*"),
    ("செவ்வாய்", "sevvai"): (r"செவ்?வ(?:ாய்|ா)?", r"(?:s|ch)h?ev+a+[iy]?"),
    ("புதன்", "budhan"): (r"புத(?:ன்|ங்)?", r"[pb]u(?:dh|th|d|t)[aeh]*n?"),
    ("வியாழன்", "viyazhan"): (
        r"வியா?[ழளல](?:ன்|ங்)?|விழாய(?:ன்)?",
        r"v[iey]*[iy]a+(?:zh|lz|l|z)h?a*[nk]?",
    ),
    ("வெள்ளி", "velli"): (r"வெ[ளல]்[ளல]ி?", r"vel+[iy]+"),
    ("சனி", "sani"): (r"ச[னண]ி", r"(?:s|ch)h?a+n+[iy]+"),
    ("ஞாயிறு", "nyayiru"): (
        r"[ஞந]ாயி(?:று|ற்று|த்து|ட்டு|ரு)?",
        r"(?:ny|nj|gn|ng|n)y?a+[iy]+(?:[rt]+[iu]?)?",
    ),
}
_WEEKDAY = [
    (name, _whole(rf"(?:{stem}){joined}"))
    for names, stems in _WEEKDAYS.items()
    for name, stem, joined in zip(
        names, stems, (_KIZHAMAI_IN_TAMIL, rf"[ -]?{_KIZHAMAI}"), strict=True
    )
]
_VYAZHAN = _whole("vyalan", "viyaalan", "viyaazhan", "vyaazhan", "veyazhan")
_DAY_NAMES = (
    "monday|tuesday|wednesday|thursday|friday|saturday|sunday|tomorrow|வியாழன்|திங்கள்|செவ்வாய்"
    "|புதன்|வெள்ளி|சனி|ஞாயிறு|thingal|sevvai|sevvaai|budhan|pudhan|puthan|viyazhan|velli|sani"
    "|nyayiru|தேதி|thethi"
)
# "Fridayku" and "thursday anniku": the ending adds nothing to the day.
_DAY_WITH_ENDING = re.compile(rf"{_START}({_DAY_NAMES})(?:k?ku|k?ki|la|le)?(?: {_THAT_DAY})?{_END}")

# --- other days, and parts of the day -------------------------------------------------

_TOMORROW = r"(?:naa?l+a+[iy]*(?:k+[iu])?|நா[ளல]ை?(?:க்க[ுி])?)"
_THE_NEXT = r"(?:maru ?naa?l+u*(?:k?ku|la)?|மறு ?நா(?:ள்|ளு|ள்ல|ளைக்கு))"
_AFTER = r"(?:ap+[ua]?r[aou]+m|pira[gk]u|pin+a+[dl]i|அப்புறம்|அப்பறம்|பிறகு|பின்னாடி|மேல)"
_PLAIN = [
    (_whole(*ways), word)
    for word, ways in (
        ("நாளன்று", (rf"{_TOMORROW} {_THE_NEXT}", r"நா[ளல]ா?ன்ன[ிை]?க்க[ுி]")),
        ("naalanaikku", (r"naa?l+a+n+[aeiy]*k+[iu]",)),
        ("naalaikku", (r"naa?l+a+(?:[iy]+k+(?:[iu]|e+y?)|k+[ie]+)(?: ?(?:dh|th)a+n)?",)),
        ("நாளைக்கு", (r"நா[ளல]ை?க்க[ுிே](?:த்தான்|தான்)?",)),
        ("day after tomorrow", (r"डे (?:आफ्टर|ऑफ्टर|आफटर) ट[ुू]म[ाॉो]रो",)),
        ("tomorrow", (r"ट[ुू]म[ाॉो]रो", r"[டத][ுூ]ம[ாோொ]ர[ோொ](?:வுக்கு|க்கு|ல)?")),
        ("today", (r"ट[ुू]डे", r"டுடே")),
        ("monday", (r"म(?:ं|न्)डे",)),
        ("tuesday", (r"ट्यू(?:ज|स|ज्|स्)डे",)),
        ("wednesday", (r"बुद्धवार", r"वे(?:डने|ड्ने|ड्न|न|न्|डन|नेस|डेन)[सज]्?डे")),
        ("thursday", (r"थर्?[सज]्?डे", r"जुम[ेा]रात", r"ब(?:ी|ि)रवार|वीरवार")),
        ("thursday", (r"[बव](?:ृ|्र|्रि|ि)हस्पति(?:वार| वार| को| के दिन)", r"गुरु (?:को|के दिन)")),
        ("friday", (r"फ्रा(?:इ|य|ई)डे", r"जुम्?म[ाे](?: (?:को|के दिन))?")),
        ("saturday", (r"स[ैे]ट[रा](?:्|र)?डे", r"स[ैे]टर्डे", r"[शस]न[िी]?(?:च्?चर|श्चर)(?:वार)?")),
        ("sunday", (r"स(?:ं|न्)डे", r"[एइ]तवार")),
        # The early morning of the villages, and the endings of the towns.
        (
            "காலை",
            (
                r"கார்த்தா[லை](?:யே|ேயே|ே)?|காத்தால",
                r"காலம்[பப]?[றர](?:வே|வேயே)?|கால[ாங்க]*ங்காத்தால",
                r"விடி(?:ய|யற்)?கா(?:லை|ல)(?:யில|ல)?",
            ),
        ),
        (
            "kaalai",
            (
                r"kaa?rth?t?h?aa?la(?:ye|iye|e|i)?|kaath?thaa?la(?:ye)?",
                r"kaa?lam ?[pb]ara(?:ve)?|kaa?langaa?r?thaa?la|vidi(?:ya)? ?kaa?la[iy]?",
                r"kaa?la[iy]*(?:yila|ila|yile|ile|yil|laye)",
            ),
        ),
        ("सुबह", (r"म[ॉोा]र्निं?ग", r"प्रातः?(?: ?काल)?", r"(?:सुबह )?स[वब]ेरे")),
        ("மாலை", (r"சாய ?ர(?:ட்ச|ச்ச)ை?(?:யில|ல)?", rf"சா?ய[ுி்]?[ஙந]்[கத](?:்ர|ி?ர|ா[லள]){_ENDING}")),
        ("maalai", (r"saa?ya ?ra(?:t|k|c|tc|ch|t ?c)?(?:sh|ch|h)a+i?",)),
        (
            "शाम",
            (r"साम|सां?झ", r"संध्या (?:समय|काल|के समय)", r"सायं(?: ?काल)?", r"[इई]व(?:न|नि|निं|नीं)ग"),
        ),
        (
            "மதியம்",
            (
                rf"லஞ்ச்ச?ு?(?:க்கு)? {_AFTER}",
                r"(?:உச்சி|லஞ்ச்|சாப்பாட்டு|மதிய) (?:நேர|டைம|வேள)" + _ENDING,
                r"மத(?:்தி|்|ி)யா[னண]" + _ENDING,
            ),
        ),
        (
            "madhiyam",
            (
                r"lunch (?:time|neram|nerathula)(?: ?la| ?ku)?|saa?ppaa?ttu nera(?:m|thula)",
                rf"lunch ?(?:k?ku|k)? {_AFTER}",
                r"ma(?:th|dh|d|t)h?i?ya+n+a+m+a*",
                r"ma(?:th|dh)iya(?:th?uk+u|th?ula|th?il)",
            ),
        ),
        (
            "दोपहर",
            (
                r"दोपेहे?र|दोपहेर|दुपहेर|दुपहर[ीि]?|दोपहरी|दोहपर|दुपेहर",
                r"आफ्?टर ?नू?न",
                r"लंच (?:के )?(?:टाइम|टाईम|समय|वक्त)",
            ),
        ),
    )
]
# "காலை நேரத்துல" and "kaala neram": the word for the time of the day adds nothing to it.
_TIME_OF = (
    rf"(?:நேர{_ENDING}|வேள{_ENDING}|டைம்{_ENDING}|பக்கம்|வாக்கில"
    r"|nera(?:m|thula|thil|thuku|thukku|mla)|time ?la|pakkam)"
)
_SLOT_AND_TIME = [
    (name, _whole(rf"(?:{word}) {_TIME_OF}"))
    for name, word in (
        ("காலை", "காலை|கால"),
        ("மாலை", "மாலை|மால|சாயங்கால|சாயந்தர|சாயந்திர"),
        ("மதியம்", "மதிய|மதியம்|மத்தியான"),
        ("இரவு", "இரவு|நைட்"),
        ("kaalai", "kaa?lai|kaa?la|morning"),
        ("maalai", "maa?lai|saa?yang?kaa?la|saa?yandhira|evening"),
        ("madhiyam", "ma(?:th|dh)iyam?|afternoon"),
        ("iravu", "iravu|raa?thiri|night"),
    )
]
_HINDI_TIME_OF = re.compile(rf"{_START}(सुबह|शाम|दोपहर) (?:के|की) (?:वक्त|समय|टाइम|टाईम){_END}")


# "Rendu naal kalichu", "naalai kalichu": without a day before it the word can mean other things.
_DAYS_LATER = re.compile(
    rf"{_START}(naa?l(?:a+[iy]*(?:k+[iu])?)?|days?) ?ka+(?:zh|lz|l|z)h?i(?:ch|th|tch)+[iu]{_END}"
)
_DAYS_LATER_IN_TAMIL = re.compile(rf"{_START}(நா(?:ள்|ளு|ள|ளை|ளைக்கு)) ?க[ழளல]ி(?:ச்ச|த்த)[ுி]{_END}")


# "शााम": the same vowel sign twice.
_TWICE = re.compile(r"([\u093e-\u094c\u0bbe-\u0bcc])\1+")


def usual_times(folded: str) -> str:
    """ "எட்டாந்தேதி கார்த்தால" becomes "எட்டாம் தேதி காலை"."""
    folded = _TWICE.sub(r"\1", folded)
    folded = _DAYS_LATER_IN_TAMIL.sub(r"\1 கழிச்சு", _DAYS_LATER.sub(r"\1 kazhichu", folded))
    folded = _JOINED_LATIN_DATE.sub(r"\1m ", _JOINED_DATE.sub(r"\1ம் ", folded))
    folded = _NUMBERED_DATE.sub(lambda m: f"{m[1]} {'தேதி' if m[2] else 'thethi'}", folded)
    folded = _HINDI_DATE.sub("तारीख", _ORDINAL_AS_DATE.sub(r"\1 thethi ", folded))
    for day, spelling in _WEEKDAY:
        folded = spelling.sub(day, folded)
    folded = _DAY_WITH_ENDING.sub(r"\1", _VYAZHAN.sub("viyazhan", folded))
    for spelling, word in _PLAIN:
        folded = spelling.sub(word, folded)
    for slot, spelling in _SLOT_AND_TIME:
        folded = spelling.sub(slot, folded)
    return _HINDI_TIME_OF.sub(r"\1 को", folded)
