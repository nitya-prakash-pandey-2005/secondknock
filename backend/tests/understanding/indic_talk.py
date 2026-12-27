"""Invented answers in Tamil, in Roman Tamil and in Hindi in Devanagari, with what each one means.

The parts were written by hand in families: a day, a part of the day, what the courier should do,
what people say around it. The code joins them where people join them too. So one new ending in a
family becomes many messages, and a rule for a single sentence gains nothing.

It is Tuesday 5 January 2027. `SHOWN` is our question "Wednesday evening, shall I book this?".

What a message means:
- `book`: a clear yes to what we showed.
- `wish wed evening`: a new day, a new part of the day, or both. It is shown first, never booked.
- `return`, `stop`: the parcel goes back, or no more messages.
- `nothing`: no yes, no day and no part of the day.
- `unbooked`: no yes, no return and no STOP. We may have understood a day.

Every message belongs to one of two halves, by a hash of its text. The rules were improved with the
`working` half only. Of the `counted` half nobody read what went wrong.

An AI model wrote the parts. Native speakers have not checked them.
"""

import hashlib
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from itertools import product


@dataclass(frozen=True, slots=True)
class Said:
    asked: str
    text: str
    means: str
    family: str

    @property
    def half(self) -> str:
        return "working" if _number(self.text) % 2 else "counted"


def _number(text: str) -> int:
    return int(hashlib.sha256(text.encode()).hexdigest()[:12], 16)


def _list(text: str) -> list[str]:
    """Parts between bars or on lines of their own. "-" stands for an empty part."""
    parts = [part.strip() for part in text.strip().replace("\n", "|").split("|")]
    return ["" if part == "-" else part for part in parts if part]


def _table(text: str) -> list[tuple[str, str]]:
    """`meaning: part | part`"""
    rows = []
    for line in text.strip().splitlines():
        meaning, _, parts = line.partition(":")
        rows += [(meaning.strip(), part) for part in _list(parts)]
    return rows


def _some[T](joined: Sequence[T], size: int, name: str) -> list[T]:
    """The same `size` ones in each run, spread over the whole."""
    return sorted(joined, key=lambda one: _number(f"{name} {one}"))[:size]


def _join(*parts: str) -> str:
    return " ".join(" ".join(parts).split()).replace(" ,", ",")


# --- a wish for a day and a part of the day ----------------------------------------------

TAMIL_DAYS = _table("""
    wed: நாளைக்கு | நாளை | நாளைக்கி | நாளைக்கே | நாளிக்கு | நாளைக்குத்தான் | நாளையே | நாளைக்குதான் | நாளைக்கும்
    wed: புதன்கிழமை | புதன்கிழம | புதன் கிழமை | புதன்கெழம | புதன் அன்னைக்கு | வெட்னஸ்டே | டுமாரோ
    wed: 6ஆம் தேதி | 6ம் தேதி | ஆறாம் தேதி | 6 தேதி | 6-ஆம் தேதி | ஜனவரி 6
    thu: நாளை மறுநாள் | நாளைக்கு மறுநாள் | நாளன்னைக்கு | நாளான்னைக்கு | நாளன்னிக்கு | நாளை மறுநாளு
    thu: வியாழக்கிழமை | வியாழக்கிழம | வியாழக்கெழம | வியாழன் | வியாழன் அன்னிக்கு | தர்ஸ்டே | வியாழ கிழமை
    thu: 7ஆம் தேதி | 7ம் தேதி | ஏழாம் தேதி | 7ந் தேதி | 7 ஜனவரி | ஜனவரி ஏழு
    fri: வெள்ளிக்கிழமை | வெள்ளிக்கிழம | வெள்ளிக்கெழம | வெள்ளி | வெள்ளி கிழமை | ஃப்ரைடே | ஃபிரைடே
    fri: வெள்ளி அன்னைக்கு
    fri: 8ஆம் தேதி | எட்டாம் தேதி | 8ம் தேதி | 8 தேதியில | ஜனவரி 8 | எட்டாந்தேதி
""")
TAMIL_SLOTS = _table("""
    morning: காலையில | காலைல | காலையிலே | காலையில் | காலை | காலை நேரம் | மார்னிங் | காலைலயே | கார்த்தால | காலம்பற
    morning: காலை 10 மணிக்கு | 10 மணிக்கு | காலையில பத்து மணிக்கு | 11 மணிக்குள்ள | பதினோரு மணிக்கு
    morning: காலை நேரத்துல
    afternoon: மதியம் | மத்தியானம் | மதியத்துல | மதிய நேரம் | மத்தியானமா | மதியம் 2 மணிக்கு
    afternoon: ரெண்டு மணிக்கு | ஆப்டர்நூன்
    afternoon: மத்யானம் | மதியம் ஒரு மணிக்கு | லஞ்ச் டைம்ல | மதிய வேளையில
    evening: சாயங்காலம் | சாயந்திரம் | சாயங்காலமா | சாயந்தரம் | மாலை | மாலையில் | மாலைல | ஈவ்னிங் | ஈவினிங்
    evening: சாயங்காலம் 5 மணிக்கு | 6 மணிக்கு | அஞ்சு மணிக்கு | மாலை நேரத்தில் | சாயங்கால நேரம் | சாயுங்காலம்
    evening: ஆபீஸ் முடிஞ்சு | ஆபீஸ் முடிஞ்சதும் | வேலை முடிஞ்சு | சாயரட்சை | 5 மணிக்கு மேல | ஆறு மணிக்கு
""")
TAMIL_ASKS = _list("""
    வாங்க | கொண்டு வாங்க | அனுப்புங்க | அனுப்பிடுங்க | அனுப்பி வைங்க | அனுப்பிவிடுங்க | குடுங்க | குடுத்துடுங்க
    டெலிவரி பண்ணுங்க | டெலிவர் பண்ணிடுங்க | கொண்டு வந்து குடுங்க | வந்து குடுத்துட்டு போங்க | அனுப்ப முடியுமா
    வர முடியுமா | வர சொல்லுங்க | வரச்சொல்லுங்க | வேணும் | டெலிவரி வேணும் | எடுத்துட்டு வாங்க
    அனுப்பலாம் | வந்தா போதும்
    வந்தா நல்லாருக்கும் | அனுப்புனா போதும் | அனுப்பினா நல்லா இருக்கும் | ஓகே | சரி | இருந்தா பரவாயில்ல | ட்ரை பண்ணுங்க
    கொண்டாங்க | அனுப்பவும் | கொடுங்கள் | அனுப்புங்கள் | வந்துடுங்க | வந்துருங்க | - | - | தான் சரியா இருக்கும்
    வச்சுக்கலாம் | டெலிவரி பண்ண சொல்லுங்க | ஆள் அனுப்புங்க | கெடச்சா நல்லது | தாங்க | வந்தா சரி | வீட்ல இருப்பேன்
""")
TAMIL_BEFORE = _list("""
    - | - | - | சரி | அண்ணா | ப்ளீஸ் | சார் | ஹலோ சார் | வணக்கம் | சாரி சார்,
    நான் வேலையில இருந்தேன், | இன்னைக்கு முடியாது, | போன் சைலன்ட்ல இருந்துச்சு, | நேத்து ஊர்ல இல்ல,
    வெளிய போயிருந்தேன்,
    மன்னிக்கணும், போன் எடுக்க முடியல, | ஆபீஸ்ல மீட்டிங்ல இருந்தேன், | இன்னைக்கு வேணாம், | ஆமா அந்த பார்சல் வேணும்,
""")
TAMIL_AFTER = _list("""
    - | - | - | - | ப்ளீஸ் | அண்ணா | நன்றி | வீட்ல அம்மா இருப்பாங்க | நான் வீட்ல இருப்பேன் | அப்போ தான் ஆள் இருப்பாங்க
    மறக்காம வாங்க | கொஞ்சம் பாத்துக்கோங்க | அப்போ ஃப்ரீ
""")

ROMAN_DAYS = _table("""
    wed: naalaiku | nalaiku | naalaikku | nalaikku | naalai | nalaki | naalaiki | nalaike
    wed: naalaikey | nalikku | naliku
    wed: nalaiku dhan | naalaikku than | budhan kizhamai | pudhankizhamai | budhan kelama
    wed: wednesday | wednesday ku
    wed: tomorrow | tmrw | 6 thethi | 6aam thethi | 6am thethi | aaram thethi | jan 6
    wed: puthan kilamai
    thu: naalai marunaal | nalaiku marunaal | naalanaikku | nalannaiku | naalaanniku | nalanaki
    thu: naalai marunal
    thu: viyazhakizhamai | viyalakilamai | vyazhakizhamai | viyazhan | viyala kelama | thursday
    thu: thursday anniku
    thu: 7 thethi | 7aam thethi | ezham thethi | jan 7 | 7th | vyalan kilamai | thursday la
    fri: vellikizhamai | vellikilamai | velli kizhamai | vellikelama | velli | friday | friday ku
    fri: fridayku
    fri: 8 thethi | 8aam thedhi | ettam thethi | jan 8 | velli kilama | vellikilama
""")
ROMAN_SLOTS = _table("""
    morning: kaalaila | kalaila | kaalaiyila | kalaila 10 maniku | kaalai | kaalaile | kalayila
    morning: morning | karthala
    morning: 10 manikku | 11 maniku | pathu manikku | kaala neram | kalaiyil | kaalaiyile
    afternoon: madhiyam | mathiyam | madhyanam | mathiyanam | madhiyam 2 manikku | afternoon
    afternoon: matiyam | rendu manikku
    afternoon: lunch time la | madhiyam neram | madhyaanam
    evening: sayangalam | saayangalam | sayanthiram | saayandharam | saayanthiram | evening | evng
    evening: maalai | malaila
    evening: sayangalam 5 maniku | 6 manikku | anju manikku | office mudinju | office mudinjathum
    evening: velai mudinju
    evening: 5 manikku mela | sayangaalama | eveningla | aaru manikku | sayandhram
""")
ROMAN_ASKS = _list("""
    vaanga | vanga | kondu vaanga | anupunga | anuppunga | anupidunga | anuppidunga | anupi vainga
    kudunga | kuduthudunga
    delivery pannunga | deliver panidunga | kondu vandhu kudunga | anupa mudiyuma | vara mudiyuma
    vara sollunga
    varasollunga | venum | delivery venum | eduthutu vaanga | anupalam | vandha podhum
    vandha nallarukum | ok | seri
    anupuna podhum | try pannunga | kondaanga | vandhudunga | vandhurunga | - | -
    dhan correct ah irukum | vechukalam
    aal anupunga | send pannunga | send panidunga | deliver panna sollunga | thaanga | vandha seri
    veetla irupen
""")
ROMAN_BEFORE = _list("""
    - | - | - | seri | anna | pls | sir | hello sir | vanakkam | sorry sir, | naan velaila irundhen,
    innaiku mudiyadhu, | phone silent la irundhuchu, | nethu oorla illa, | veliya poirundhen,
    phone edukka mudiyala,
    office la meeting la irundhen, | iniku venam, | aama andha parcel venum,
""")
ROMAN_AFTER = _list("""
    - | - | - | - | pls | anna | nandri | veetla amma irupanga | naan veetla irupen
    appo dhan aal irupanga
    marakama vaanga | konjam pathukonga | appo free
""")

HINDI_DAYS = _table("""
    wed: कल | कल ही | कल को | टुमॉरो | टुमारो | टूमॉरो | बुधवार | बुधवार को | बुद्धवार को | बुध को
    wed: वेडनेसडे | वेन्सडे को
    wed: 6 तारीख को | ६ तारीख को | छह तारीख को | छः तारीख को | 6 जनवरी को | छे तारीख को | कल के दिन
    thu: परसों | परसो | परसों को | परसों ही | गुरुवार | गुरूवार को | वीरवार को | गुरुवार को
    thu: बृहस्पतिवार को | बृहस्पति को
    thu: 7 तारीख को | ७ तारीख को | सात तारीख को | 7 जनवरी को | सात जनवरी को | थर्सडे | थर्स्डे को
    thu: गुरु को | जुमेरात को
    fri: शुक्रवार | शुक्रवार को | शुक्र को | फ्राइडे | फ़्राइडे को | फ्राईडे को | जुम्मे को | शुकरवार को
    fri: 8 तारीख को | ८ तारीख को | आठ तारीख को | 8 जनवरी को | आठ जनवरी को | जनवरी 8 को
""")
HINDI_SLOTS = _table("""
    morning: सुबह | सुबह को | सवेरे | सुबह में | सबेरे | मॉर्निंग में | मार्निंग में | सुबह के टाइम | सुबह 10 बजे | १० बजे
    morning: दस बजे | सुबह ग्यारह बजे | सुबह के वक्त | सुबह सुबह | सुबह 9 से 11 | सुभह | प्रातः | 11 बजे तक
    afternoon: दोपहर | दोपहर में | दोपहर को | दुपहर में | दोपहर बाद | दोपहर 2 बजे | दो बजे
    afternoon: आफ्टरनून में | दोपहर के समय
    afternoon: लंच के बाद | दोपहर १ बजे | लंच टाइम में | दोपेहर में | दोपहर के टाइम | तीन बजे
    evening: शाम | शाम को | शाम में | इवनिंग में | ईवनिंग में | शाम के टाइम | शाम 5 बजे | पांच बजे
    evening: पाँच बजे | ६ बजे
    evening: शाम के समय | साम को | सांझ को | ऑफिस के बाद | शाम छह बजे | शाम के वक्त
    evening: शाम को 6 बजे के बाद | काम के बाद
""")
HINDI_ASKS = _list("""
    भेज दीजिए | भेज दीजिये | भेज दो | भेज देना | भेजिएगा | भेजियेगा | भिजवा दो | भिजवा दीजिए
    भिजवा दीजिएगा | भिजवा देना
    ले आइए | ले आना | लेकर आना | ले आईये | ला देना | ला दो | ला दीजिए | दे जाना | दे जाइए
    दे दीजिए | दे दो | दे देना
    डिलीवर कर दो | डिलीवर करवा दीजिए | डिलीवरी कर दीजिए | डिलीवरी करवा दो | डिलिवर कर देना | आ जाओ
    आ जाइए | आ जाना
    आ जाइएगा | चाहिए | चाहिये | चलेगा | ठीक रहेगा | सही रहेगा | करवा दो | कर दीजिए | पहुंचा दो
    पहुँचा दीजिए | पहुंचा देना
    भेज सकते हैं | भेज सकते हो क्या | भेज पाएंगे | डिलीवरी चाहिए | ट्राई करो | ट्राय कर लीजिए
    भेजने की कृपा करें | - | -
    ठीक है | मिल जाए तो अच्छा | आइएगा | लाइएगा | भेजवा दीजिए | दे जाइएगा | डिलेवरी कर दो | भेजें
    ले आएं | रख दीजिए
""")
HINDI_BEFORE = _list("""
    - | - | - | जी | भाई | भैया | सर | नमस्ते | प्लीज़ | माफ़ कीजिए, | सॉरी, | मैं काम पर था,
    आज नहीं हो पाएगा,
    फोन साइलेंट पर था, | कल मैं बाहर था, अब | मैं मीटिंग में थी, | आज घर पर कोई नहीं है, | हाँ वो पार्सल चाहिए,
    फ़ोन नहीं उठा पाया, | आज मत लाना, | कृपया
""")
HINDI_AFTER = _list("""
    - | - | - | - | प्लीज | धन्यवाद | मम्मी घर पर रहेंगी | मैं घर पर रहूँगा | तब घर पर कोई होगा
    भूलना मत | जी | तब फ्री हूँ
""")


def _wishes(
    name: str,
    days: Sequence[tuple[str, str]],
    slots: Sequence[tuple[str, str]],
    asks: Sequence[str],
    before: Sequence[str],
    after: Sequence[str],
    size: int,
) -> Iterator[Said]:
    """All words of a family are used, and what stands around them changes."""
    joined = [
        (day, slot, _pick(asks, day, slot), _pick(before, slot, day), _pick(after, slot, day, "a"))
        for day, slot in product(days, slots)
    ]
    for day, slot, ask, lead, end in _some(joined, size, name):
        # "இன்னைக்கு வேணாம்" and a day of its own cannot both open the sentence.
        text = _join(lead, day[1], slot[1], ask + ("," if ask and end else ""), end)
        for asked in ("ASK", "OPEN") if _number(text) % 5 == 0 else ("ASK",):
            yield Said(asked, text, f"wish {day[0]} {slot[0]}", f"{name}, both")
    for meaning, word in slots:
        for ask in (
            "",
            _pick(asks, (word, "1"), (meaning, "")),
            _pick(asks, (word, "2"), ("", "")),
        ):
            yield Said("SLOT", _join(word, ask), f"wish {meaning}", f"{name}, part of the day")
    for meaning, word in days:
        for ask in (
            "",
            _pick(asks, (word, "1"), (meaning, "")),
            _pick(asks, (word, "2"), ("", "")),
        ):
            yield Said("DAY", _join(word, ask), f"wish {meaning}", f"{name}, day")


def _pick(parts: Sequence[str], *seeds: object) -> str:
    return parts[_number(repr(seeds)) % len(parts)]


# --- yes -----------------------------------------------------------------------------------

TAMIL_YES = _list("""
    ஆமா | ஆமாங்க | ஆமாம் | ஆமாம்ங்க | சரி | சரிங்க | சரி சரி | ஓகே | ஓகேங்க | ஓக்கே | ஒகே
    பரவாயில்ல | சரிதாங்க | சரிதான்
    கரெக்ட் | கரெக்டுங்க | கரெக்ட் தான் | ஆம் | ஆமா சரி | சரி ஓகே | எஸ் | எஸ் ஓகே | ஓகே ஓகே | ஆமாமா
    சரிம்மா | சரிப்பா
    ஆமாய்யா | ஓகே தான் | சரிங்கய்யா | ரைட் | ரைட்டு | ஓகேப்பா | டபுள் ஓகே | ம் சரி | ஆங் சரி
    சரிங்க சார் | ஆமா சார் | ஓகே சார்
""")
TAMIL_GO = _list("""
    பண்ணிடுங்க | பண்ணுங்க | புக் பண்ணிடுங்க | புக் பண்ணுங்க | அப்படியே பண்ணுங்க | அனுப்பிடுங்க
    அனுப்புங்க | அனுப்பி வைங்க
    வாங்க | கொண்டு வாங்க | குடுங்க | வந்துடுங்க | வந்துருங்க | கன்ஃபார்ம் பண்ணிடுங்க | கன்ஃபார்ம் பண்ணுங்க | உறுதி பண்ணுங்க
    போட்டுடுங்க | பண்ணிருங்க | கொண்டு வந்துடுங்க | அனுப்பிருங்க | பண்ணிக்கோங்க | பதிவு பண்ணுங்க
    செஞ்சிடுங்க | வரச்சொல்லுங்க
    அனுப்பிவிடுங்க | கொண்டு வரவும் | எடுத்துட்டு வாங்க | கொடுத்துடுங்க | டெலிவரி பண்ணிடுங்க | முடிச்சிடுங்க
""")
TAMIL_TAIL = _list("""
    - | - | நன்றி | தேங்க்ஸ் | அண்ணா | வீட்ல இருப்பேன் | வீட்ல தான் இருப்பேன் | அம்மா இருப்பாங்க | நான் வாங்கிக்கறேன்
    நாளைக்கு சாயங்காலம் ஓகே | நாளைக்கு ஈவ்னிங் | அதே டைம் ஓகே | பிரச்சனை இல்ல | வீட்ல ஆள் இருப்பாங்க | அந்த நேரம் சரி
    நாளைக்கே அனுப்புங்க | காசு ரெடியா இருக்கு | மனைவி வாங்கிப்பாங்க | கண்டிப்பா | மறக்காம வாங்க | அதே நேரம் தான்
""")
ROMAN_YES = _list("""
    aama | aamaa | amaa | ama | aamam | amam | aamanga | amanga | seri | sari | seringa | saringa
    seri seri | ok | okay
    okie | ok nga | okaynga | paravala | paravailla | correct | correct dhan | correct nga
    aama seri | seri ok | s | yes
    sari pa | seri ma | seri da | ok da | sarithan | seridhan | aama sir | seri sir | ok sir
    mm seri | hmm ok | right
    ok ok | aamaam | sareenga
""")
ROMAN_GO = _list("""
    pannidunga | panidunga | pannunga | book pannidunga | book panunga | apdiye pannunga
    anuppidunga | anupidunga | anupunga
    anuppi vainga | vaanga | kondu vaanga | kudunga | vandhudunga | vandhurunga
    confirm pannidunga | confirm panunga
    pottudunga | panirunga | kondu vandhudunga | anupirunga | pannikonga | fix pannidunga
    senjidunga | vara sollunga
    anupividunga | eduthutu vaanga | delivery pannidunga | send pannidunga | podunga | mudichidunga
""")
ROMAN_TAIL = _list("""
    - | - | nandri | thanks | anna | veetla irupen | veetla dhan irupen | amma irupanga
    naan vangikaren
    naalaiku sayangalam ok | nalaiku evening | adhe time ok | prachana illa | veetla aal irupanga
    andha neram seri
    naalaike anupunga | cash ready ah iruku | wife vangipanga | kandipa | marakama vaanga
    adhe neram dhan
""")
HINDI_YES = _list("""
    हाँ | हां | हा | हाँ जी | हांजी | हाँजी | जी हाँ | जी हां | जी | ठीक है | ठिक है | ठीक हैं
    ठीक | ठीक है जी | ओके | ओके जी
    सही है | बिल्कुल | बिलकुल | जी बिल्कुल | पक्का | हाँ पक्का | चलेगा | हाँ चलेगा | यस | डन
    हाँ ठीक है | हाँ सही है | हाँ भाई
    ठीक है भाई | ठीक है भैया | हाँ सर | जी सर | अच्छा ठीक है | हाँ हाँ | ओके सर | हाँ बिल्कुल
    मंज़ूर है | मंजूर है | एकदम सही
    हाँ ओके | ठीक है ठीक है | जी ठीक है | हां जी हां | ओ के | हॉं | हाॅं
""")
HINDI_GO = _list("""
    कर दो | कर दीजिए | कर दीजिये | कर देना | बुक कर दो | बुक कर दीजिए | बुक कर दीजिएगा | भेज दो
    भेज दीजिए | भेज दीजिये | भेजिए
    भेजिएगा | भेजियेगा | भिजवा दो | भिजवा दीजिए | भिजवा दीजिएगा | कन्फर्म कर दो | कन्फ़र्म कर दीजिए
    कंफर्म कर दो | पक्का कर दो
    ले आना | ले आइए | ले आओ | आ जाना | आ जाइए | आ जाओ | दे जाना | ला देना | दे दीजिए | फाइनल कर दो
    फ़ाइनल करो | कर लो
    रख दो | रख लो | डिलीवरी कर दो | डिलीवर कर दीजिए | लगा दो | करवा दीजिए | भेज देना | पहुंचा दो
    कर दीजिएगा | आ जाइएगा
""")
HINDI_TAIL = _list("""
    - | - | धन्यवाद | शुक्रिया | मैं घर पर रहूँगा | मैं घर पर रहूंगी | मम्मी घर पर रहेंगी
    घर पर ही हूँ | कोई दिक्कत नहीं
    कल शाम ठीक है | कल शाम को | वही टाइम ठीक है | घर पर कोई रहेगा | पैसे तैयार हैं
    कैश तैयार रखूँगा | पत्नी ले लेगी | ज़रूर
    कल ही भेजना | भूलना मत | उसी समय | कोई न कोई घर पर होगा | पापा ले लेंगे | कोई बात नहीं
    शाम को ठीक रहेगा
""")


def _agreements(
    name: str, yes: Sequence[str], go: Sequence[str], tail: Sequence[str]
) -> Iterator[Said]:
    for word in yes:
        yield Said("SHOWN", word, "book", f"{name}, yes")
    for word in go:
        yield Said("SHOWN", word, "book", f"{name}, do it")
    pairs = [(a, b) for a, b in product(yes, go)]
    for a, b in _some(pairs, 120, name):
        end = _pick(tail, a, b)
        yield Said(
            "SHOWN",
            _join(a, b + ("," if end and _number(b + a) % 2 else ""), end),
            "book",
            f"{name}, yes and more",
        )
    for a, end in _some([(a, end) for a, end in product(yes, tail) if end], 60, name):
        yield Said(
            "SHOWN",
            _join(a + ("," if _number(a + end) % 2 else ""), end),
            "book",
            f"{name}, yes and more",
        )


# --- no yes, although it sounds like one ---------------------------------------------------

# After "Wednesday evening, shall I book this?". With and without a yes word before it.
TAMIL_CHANGES = _table("""
    unbooked: வேற நாள் வேணும் | வேற நாளைக்கு மாத்துங்க | வேற டைம் வேணும் | நேரத்தை மாத்துங்க | மாத்தணும் | டைம் மாத்தணும்
    unbooked: மாத்த முடியுமா | மாத்திடுங்க | மாற்றவும் | நாள் மாத்திடுங்க | நேரம் மாத்தலாமா
    unbooked: வேற நேரம் சொல்லுங்க | மாத்தி அனுப்புங்க
    unbooked: தேதி மாத்தணும் | கொஞ்சம் லேட்டா வாங்க | கொஞ்சம் சீக்கிரம் வர முடியுமா
    unbooked: இன்னும் ரெண்டு நாள் கழிச்சு | டைம் மாத்தி குடுங்க
    unbooked: அட்ரஸ் மாத்தணும் | வேற அட்ரஸ்க்கு அனுப்புங்க | ஆபீஸுக்கு அனுப்புங்க
    unbooked: அக்கா வீட்டுக்கு அனுப்புங்க | கடையில குடுங்க
    unbooked: பக்கத்து வீட்ல குடுங்க | செக்யூரிட்டி கிட்ட குடுங்க | அடுத்த வாரம் வாங்க
    unbooked: நைட்டு வாங்க | ராத்திரி 9 மணிக்கு வாங்க
    unbooked: மொதல்ல போன் பண்ணுங்க | வரதுக்கு முன்னாடி கேளுங்க | டிஸ்கவுண்ட் குடுத்தா சரி
    unbooked: காசு கம்மி பண்ணுங்க | இன்னைக்கே வேணும்
    unbooked: காலையில வாங்க | காலைல அனுப்புங்க | மதியம் வாங்க | மதியம் வந்தா நல்லாருக்கும்
    unbooked: வெள்ளிக்கிழமை வாங்க | வியாழக்கிழமை அனுப்புங்க
    unbooked: காலையில வர முடியுமா | நாளைக்கு காலைல | நாளை மறுநாள் வாங்க | வெள்ளிக்கிழமை மாத்துங்க | காலைக்கு மாத்திடுங்க
    unbooked: சாயங்காலம் வேணாம் காலைல வாங்க | நாளைக்கு வேணாம் வெள்ளிக்கிழமை வாங்க
    unbooked: மதியத்துக்கு மாத்துங்க | சனிக்கிழமை வேணும்
""")
TAMIL_DOUBTS = _table("""
    nothing: யோசிச்சு சொல்றேன் | அப்புறம் சொல்றேன் | வீட்ல கேட்டு சொல்றேன் | கேட்டுட்டு சொல்றேன்
    nothing: பாக்கலாம் | இருங்க பாக்குறேன்
    nothing: ஒரு நிமிஷம் இருங்க | சரியா தெரியல | இன்னும் முடிவு பண்ணல | யார் நீங்க | என்ன பார்சல்
    nothing: எவ்வளவு காசு | நீங்க யாரு
    nothing: எந்த பார்சல் | ஏன் லேட் | வருவீங்களா | நிஜமா வருவீங்களா | எங்கிருந்து பேசுறீங்க
    nothing: இருக்க மாட்டேன் | முடியாது | வர வேண்டாம்
    nothing: தப்பு | அது இல்ல | அப்படி இல்ல | வேண்டாம் | வேணாம் | இப்ப வேணாம் | அனுப்பாதீங்க | வராதீங்க | பண்ணாதீங்க
    nothing: புக் பண்ணாதீங்க | இன்னும் பண்ணாதீங்க | எனக்கு புரியல | என்ன சொல்றீங்க | யார் வருவாங்க
    nothing: போன தடவையும் இப்படித்தான் சொன்னீங்க
    nothing: ஏற்கனவே வந்துடுச்சு | பார்சல் கெடச்சிடுச்சு | நான் ஆர்டர் பண்ணல
    nothing: வீட்ல யாரும் இருக்க மாட்டாங்க | நேரம் இருக்குமான்னு தெரியல
    nothing: அப்பா கிட்ட கேக்கணும் | சொல்றேன் இருங்க | கொஞ்சம் வெயிட் பண்ணுங்க | அதுக்குள்ள பண்ணாதீங்க | எனக்கு தெரியாது
""")
ROMAN_CHANGES = _table("""
    unbooked: vera naal venum | vera naalaiku maathunga | vera time venum | nerathai maathunga
    unbooked: maathanum | time maathanum
    unbooked: matha mudiyuma | maathidunga | naal mathidunga | neram maathalama
    unbooked: vera neram sollunga | mathi anupunga
    unbooked: date maathanum | konjam late ah vaanga | konjam seekiram vara mudiyuma
    unbooked: innum rendu naal kazhichu
    unbooked: address maathanum | vera address ku anupunga | office ku anupunga
    unbooked: akka veetuku anupunga | kadaila kudunga
    unbooked: pakkathu veetla kudunga | security kitta kudunga | adutha vaaram vaanga
    unbooked: nightu vaanga | rathiri 9 maniku vaanga
    unbooked: modhalla phone pannunga | varadhuku munnadi kelunga | discount kudutha seri
    unbooked: kaasu kammi pannunga
    unbooked: innaike venum | kaalaila vaanga | kalaila anupunga | madhiyam vaanga
    unbooked: madhiyam vandha nallarukum
    unbooked: vellikilamai vaanga | viyazhakizhamai anupunga | kaalaila vara mudiyuma
    unbooked: naalaiku kaalaila | naalai marunaal vaanga
    unbooked: velli kizhamaiku maathunga | kaalaiku maathidunga | sayangalam venam kaalaila vaanga
    unbooked: sanikilamai venum
    unbooked: naalaiku venam vellikizhamai vaanga | mathiyathuku maathunga | time change pannunga
    unbooked: date change pannanum
""")
ROMAN_DOUBTS = _table("""
    nothing: yosichu solren | apram solren | veetla kettu solren | kettutu solren | pakalam
    nothing: irunga pakuren | oru nimisham irunga
    nothing: seriya theriyala | innum mudivu pannala | yaar neenga | enna parcel | evlo kaasu
    nothing: neenga yaaru | entha parcel
    nothing: yen late | varuveengala | nijama varuveengala | enga irundhu pesureenga | iruka maaten
    nothing: mudiyadhu | vara vendam
    nothing: thappu | adhu illa | apdi illa | vendam | venam | ippo venam | anupadhinga
    nothing: varadhinga | pannadhinga
    nothing: book pannadhinga | innum pannadhinga | enaku puriyala | enna solreenga | yaar varuvanga
    nothing: pona thadavaiyum ipdi dhan sonneenga | erkanave vandhuduchu | parcel kedachiduchu
    nothing: naan order pannala
    nothing: veetla yaarum iruka matanga | neram irukumanu theriyala | appa kitta kekanum
    nothing: solren irunga
    nothing: konjam wait pannunga | adhukulla pannadhinga | enaku theriyadhu
""")
HINDI_CHANGES = _table("""
    unbooked: कोई और दिन चाहिए | दूसरे दिन भेजिए | टाइम बदलना है | समय बदल दीजिए | बदलना है
    unbooked: बदल सकते हैं क्या | दिन बदल दो | टाइम चेंज करो
    unbooked: तारीख बदलनी है | थोड़ा लेट आना | थोड़ा जल्दी आ सकते हो | दो दिन बाद भेजना
    unbooked: पता बदलना है | दूसरे पते पर भेज दो
    unbooked: ऑफिस भेज दो | दीदी के घर भेज देना | दुकान पर दे देना | पड़ोसी को दे दो
    unbooked: गार्ड को दे देना | अगले हफ्ते भेजो | रात को आना
    unbooked: रात 9 बजे आना | पहले फोन करना | आने से पहले पूछ लेना | डिस्काउंट दो तो ठीक है
    unbooked: पैसे कम करो | आज ही चाहिए | अभी भेजो
    unbooked: सुबह आना | सुबह भेज दो | दोपहर में भेजिए | दोपहर में आओ तो अच्छा रहेगा
    unbooked: शुक्रवार को भेजना | गुरुवार को भेज दीजिए
    unbooked: सुबह नहीं आ सकते क्या | कल सुबह | परसों भेज दो | शुक्रवार कर दो | सुबह का कर दो
    unbooked: शाम नहीं सुबह भेजो | दोपहर का कर दीजिए
    unbooked: कल नहीं शुक्रवार को भेजो | शनिवार को चाहिए | टाइम बदलवाना था | समय में बदलाव चाहिए
    unbooked: परसों शाम को | आज शाम को भेज दो
""")
HINDI_DOUBTS = _table("""
    nothing: सोचकर बताता हूँ | सोच के बताऊंगा | बाद में बताता हूँ | घर पर पूछ कर बताती हूँ
    nothing: पूछ के बताता हूं | देखते हैं | देखता हूँ
    nothing: एक मिनट रुको | रुकिए ज़रा | पक्का नहीं पता | अभी तय नहीं है | आप कौन | कौन सा पार्सल
    nothing: कितने पैसे लगेंगे | कौन बोल रहा है
    nothing: क्या पार्सल है | देर क्यों हुई | सच में आओगे | पक्का आओगे ना | कहाँ से बोल रहे हो
    nothing: मैं नहीं रहूँगा | नहीं हो पाएगा | मत आना
    nothing: गलत है | ऐसा नहीं है | नहीं | नहीं जी | अभी नहीं | मत भेजना | मत भेजो | मत करो
    nothing: बुक मत करना | अभी मत करो
    nothing: समझ नहीं आया | क्या बोल रहे हो | कौन आएगा | पिछली बार भी यही बोला था
    nothing: पहले ही आ चुका है | पार्सल मिल गया
    nothing: मैंने ऑर्डर नहीं किया | घर पर कोई नहीं होगा | पता नहीं घर पर रहूँगा या नहीं
    nothing: पापा से पूछना है | बताता हूँ रुको
    nothing: थोड़ा इंतज़ार करो | मुझे नहीं पता | शायद | हो सकता है | रहने दो | कुछ कह नहीं सकता | कन्फर्म नहीं है
""")


def _refusals(name: str, table: Sequence[tuple[str, str]], leads: Sequence[str]) -> Iterator[Said]:
    for means, text in table:
        yield Said("SHOWN", text, means, name)
        lead = _pick(leads, text)
        yield Said("SHOWN", f"{lead} {text}", "unbooked", f"{name}, after a yes")
        yield Said("SHOWN", f"{_pick(leads, text, 2)}, {text}", "unbooked", f"{name}, after a yes")


# --- no day, although one is named -----------------------------------------------------------

TAMIL_NO_DAY = _table("""
    ASK: {day} நான் ஊர்ல இருக்க மாட்டேன் | {day} எனக்கு வேலை இருக்கு | {day} வேணாம்
    ASK: {day} முடியாது | {day} வராதீங்க
    ASK: {day} யாரும் இருக்க மாட்டாங்க | {day} அனுப்பாதீங்க | {day} சொல்றேன் | {day} சொல்றேன் அண்ணா
    ASK: {day} வர முடியாது
    ASK: {day} வெளியூர் போறேன் | {day} கல்யாணத்துக்கு போறோம் | {day} கேட்டு சொல்றேன் | {day} வீட்ல ஆள் இல்ல
""")
ROMAN_NO_DAY = _table("""
    ASK: {day} naan oorla iruka maaten | {day} enaku velai iruku | {day} venam | {day} mudiyadhu
    ASK: {day} varadhinga
    ASK: {day} yaarum iruka matanga | {day} anupadhinga | {day} solren | {day} solren anna
    ASK: {day} vara mudiyadhu
    ASK: {day} veliyur poren | {day} kalyanathuku porom | {day} kettu solren | {day} veetla aal illa
""")
HINDI_NO_DAY = _table("""
    ASK: {day} मैं घर पर नहीं रहूँगा | {day} मुझे काम है | {day} नहीं | {day} मत आना
    ASK: {day} मत भेजना | {day} नहीं हो पाएगा
    ASK: {day} कोई नहीं रहेगा | {day} बताऊंगा | {day} बताती हूँ | {day} बाहर जा रहा हूँ
    ASK: {day} शादी में जाना है
    ASK: {day} पूछ के बताता हूँ | {day} हम लोग नहीं मिलेंगे | {day} घर पर ताला रहेगा
""")


def _no_days(
    name: str, sentences: Sequence[tuple[str, str]], days: Sequence[tuple[str, str]]
) -> Iterator[Said]:
    every = [(day, sentence) for (_, day), (_, sentence) in product(days, sentences)]
    for day, sentence in _some(every, 110, name):
        yield Said("ASK", sentence.format(day=day), "nothing", f"{name}, a day that does not suit")


# --- a return, a STOP and what only sounds like them -----------------------------------------

OTHER_WISHES = """
REFUSED return: வேண்டாம் | வேணாங்க | எனக்கு வேணாம் | திருப்பி எடுத்துக்கோங்க | கேன்சல் பண்ணிடுங்க
REFUSED return: ஆர்டர் கேன்சல் பண்ணுங்க
REFUSED return: இந்த பார்சல் வேணாம் | திருப்பி அனுப்பிடுங்க | ரிட்டர்ன் பண்ணிடுங்க | தேவையில்ல திருப்பி அனுப்புங்க
REFUSED return: vendam | enaku venam | thirupi eduthukonga | cancel pannidunga
REFUSED return: order cancel pannunga | indha parcel venam
REFUSED return: thirupi anupidunga | return pannidunga | thevai illa thirupi anupunga | venanga
REFUSED return: नहीं चाहिए | मुझे नहीं चाहिए | वापस ले जाओ | वापस भेज दीजिए | कैंसिल कर दीजिए
REFUSED return: ऑर्डर कैंसल कर दो
REFUSED return: यह पार्सल नहीं चाहिए | वापिस कर दो | रिटर्न कर दीजिए | ज़रूरत नहीं है वापस ले जाइए
REFUSED return: लौटा दीजिए | कैंसिल कर देना
SHOWN stop: இனிமே மெசேஜ் அனுப்பாதீங்க | மெசேஜ் அனுப்பாதீங்க | மெசேஜ் பண்றதை நிறுத்துங்க | இனி மெசேஜ் வேண்டாம்
SHOWN stop: inime message anupadhinga | message anupadhinga | message panradha niruthunga
SHOWN stop: ini message vendam
SHOWN stop: मैसेज मत भेजो | अब मैसेज मत करना | मैसेज करना बंद करो | मुझे मैसेज मत भेजिए | संदेश भेजना बंद कीजिए
SHOWN unbooked: பார்சல் வேண்டாம் | கேன்சல் பண்ணுங்க | திருப்பி அனுப்புங்க | parcel vendam
SHOWN unbooked: cancel pannunga | thirupi anupunga
SHOWN unbooked: पार्सल नहीं चाहिए | कैंसिल कर दो | वापस भेज दो | சரி கேன்சல்
SHOWN unbooked: ஆமா கேன்சல் பண்ணிடுங்க | हाँ कैंसिल कर दो
RETURN unreturned: வேண்டாம் அனுப்புங்க | கொண்டு வாங்க | சரி கொண்டு வாங்க | எனக்கு வேணும்
RETURN unreturned: இல்ல அனுப்புங்க | ஆமா எனக்கு வேணும்
RETURN unreturned: திருப்பி அனுப்பாதீங்க | வேணும் குடுங்க | நாளைக்கு கொண்டு வாங்க | ரிட்டர்ன் வேணாம் | கேன்சல் பண்ணாதீங்க
RETURN unreturned: seri kondu vaanga | enaku venum | illa anupunga | thirupi anupadhinga
RETURN unreturned: return venam | cancel pannadhinga
RETURN unreturned: naalaiku kondu vaanga | aama enaku venum | yosichu solren | யோசிச்சு சொல்றேன்
RETURN unreturned: இருங்க | ஏன்
RETURN unreturned: ले आओ | हाँ ले आओ | मुझे चाहिए | नहीं भेज दो | वापस मत करो | रिटर्न मत करना
RETURN unreturned: कैंसिल मत करो | कल भेज दो
RETURN unreturned: हाँ मुझे चाहिए | सोच कर बताता हूँ | रुको | क्यों | नहीं नहीं घर भेजो | पार्सल घर पर ही दे दो
RETURN returned: ஆமா | சரி | சரிங்க | ஆமா திருப்பி எடுத்துக்கோங்க | ஆமாங்க வேண்டாம்
RETURN returned: சரி கேன்சல் பண்ணுங்க | ஓகே | ஆமா எனக்கு வேணாம்
RETURN returned: aama | seri | seringa | aama thirupi eduthukonga | aama venam
RETURN returned: seri cancel pannunga | aama enaku venam
RETURN returned: हाँ | जी हाँ | ठीक है | हाँ वापस ले जाओ | हाँ नहीं चाहिए | हाँ कैंसिल कर दो
RETURN returned: जी वापस कर दीजिए | हाँ मुझे नहीं चाहिए
PAY paid: ஆமா | சரி ஆன்லைன் பண்ணிடுங்க | சரிங்க | ஓகே ஆன்லைன்ல கட்டுறேன் | ஆமா லிங்க் அனுப்புங்க
PAY paid: aama | seri online pannidunga
PAY paid: ok online la katturen | aama link anupunga | हाँ | हाँ ऑनलाइन कर दो | ठीक है लिंक भेज दो
PAY paid: जी ऑनलाइन कर दीजिए | ओके
PAY unpaid: கேஷ் தான் | சரி கேஷ் குடுக்குறேன் | காசு தரேன் | ஆன்லைன் வேணாம் | இல்ல கேஷ் | cash dhan
PAY unpaid: seri cash kudukren
PAY unpaid: kaasu tharen | online venam | illa cash | कैश ही दूँगा | हाँ नकद दूंगा | ऑनलाइन नहीं
PAY unpaid: नहीं कैश | डिलीवरी पर दूंगा
PAY unpaid: यह लिंक सेफ है क्या | யோசிச்சு சொல்றேன் | apram solren | बाद में बताता हूँ
PAY unpaid: लिंक मत भेजो | லிங்க் அனுப்பாதீங்க
"""

# Written as whole messages, because people do not speak in slots.
WHOLE_MESSAGES = """
ASK wish wed morning: நாளைக்கு காலைல ஒரு 10 மணி வாக்குல வந்தா வீட்ல இருப்பேன் | நாளைக்கு லீவு தான், காலையிலேயே கொண்டாங்க
ASK wish thu evening: வியாழன் சாயங்காலம் ஆபீஸ் விட்டு வந்துடுவேன் அப்போ குடுங்க | நாளை மறுநாள் ஈவ்னிங் ஓகேவா பாருங்க
ASK wish fri morning: வெள்ளிக்கிழமை லீவு போடுறேன், காலைல வாங்க | வெள்ளிக்கிழமை காலைக்கு புக் பண்ணிடுங்க
ASK wish wed evening: நாளைக்கு தான் ஃப்ரீ, சாயந்திரம் அனுப்புங்க | அண்ணே நாளைக்கு சாயங்காலமா கொண்டு வந்து குடுத்துடுங்களேன்
ASK wish wed afternoon: நாளைக்கு மத்தியானம் பாட்டி வீட்ல இருப்பாங்க அவங்க கிட்ட குடுங்க
ASK wish wed evening: naalaiku office mudichitu vandhudren sayangalam kudunga
ASK wish wed evening: nalaiku evng ah vaanga bro
ASK wish thu morning: viyalan kaalaila veetla dhan irupen appo anupunga
ASK wish thu morning: naalaanaiku kalaila anupunga anna
ASK wish fri evening: velli kizhama saayangalam ku fix pannunga | friday evening varuveengala pls
ASK wish wed morning: कल सुबह दस ग्यारह बजे के आसपास भेज दीजिए | कल मेरी छुट्टी है सुबह ही ले आइएगा
ASK wish thu evening: परसों शाम तक घर आ जाऊँगा तब दे जाना | गुरुवार की शाम वाली डिलीवरी लगा दीजिए
ASK wish fri afternoon: शुक्रवार दोपहर में माँ घर पर होंगी उनको दे देना | शुक्रवार की दोपहर में भिजवा दीजिएगा
ASK wish wed evening: कल शाम को ऑफिस से आने के बाद ले लूँगा | कल शाम वाला ठीक रहेगा मेरे लिए
ASK wish wed evening: नहीं नहीं आज नहीं, कल शाम को भेजना | आज तो बाहर हूँ कल शाम को ला देना भैया
SHOWN wish thu morning: இல்ல வேணாம், வியாழக்கிழமை காலைல வாங்க | illa venam, viyazhakizhamai kaalaila vaanga
SHOWN wish thu morning: नहीं, गुरुवार सुबह भेजिए | शाम को नहीं, परसों सुबह भेजिए
SHOWN wish fri evening: நாளைக்கு முடியாது வெள்ளிக்கிழமை சாயங்காலம் அனுப்புங்க
SHOWN wish fri evening: naalaiku mudiyadhu velli sayangalam anupunga
SHOWN wish fri evening: कल नहीं हो पाएगा, शुक्रवार शाम को भेज दो | कल मत लाना शुक्रवार शाम को लाना
SHOWN wish morning: சாயங்காலம் வேணாம், காலைல அனுப்புங்க | evening venam kaalaila vaanga
SHOWN wish morning: शाम को नहीं सुबह भेज दीजिए
SHOWN wish afternoon: மதியத்துக்கு மாத்துங்க | madhiyathuku maathunga | दोपहर में कर दीजिए
SHOWN wish afternoon: शाम की जगह दोपहर में भेजिए
SHOWN book: ஆமா நாளைக்கு சாயங்காலம் வீட்ல தான் இருப்போம் வாங்க | சரி நாளைக்கு சாயங்காலம் வாங்க, அம்மா வாங்கிப்பாங்க
SHOWN book: aama naalaiku sayangalam veetla dhan irupom vaanga
SHOWN book: seri appo naalaiku evening vandhudunga
SHOWN book: हाँ कल शाम को घर पर ही रहेंगे भेज दीजिए | ठीक है कल शाम को ले आना मैं घर पर रहूँगा
SHOWN book: जी हाँ बुधवार शाम को भिजवा दीजिएगा | சரிங்க புதன்கிழமை சாயங்காலம் அனுப்பிடுங்க
OPEN nothing: யாரு | என்ன ஆச்சு | எப்ப வரும் | பார்சல் எங்க இருக்கு | yaaru | enna aachu
OPEN nothing: eppo varum | parcel enga iruku
OPEN nothing: कौन | क्या हुआ | कब आएगा | पार्सल कहाँ है | किसका पार्सल है | हैलो | வணக்கம் | hello yaaru
"""

ADDRESSES = """
12/4 காந்தி தெரு, பிள்ளையார் கோவில் பக்கத்துல, 600028 = 12/4 காந்தி தெரு = பிள்ளையார் கோவில் = 600028
பிளாட் 3B அண்ணா நகர் மெயின் ரோடு, அப்பல்லோ பார்மசி எதிரில், 600040 = அண்ணா நகர் = அப்பல்லோ பார்மசி = 600040
வீட்டு நம்பர் 45, பாரதியார் தெரு, பஸ் ஸ்டாண்ட் அருகில், 625001 = பாரதியார் தெரு = பஸ் ஸ்டாண்ட் = 625001
8 நேரு நகர் 2வது குறுக்கு தெரு, தண்ணி டேங்க் கிட்ட, 641012 = நேரு நகர் = தண்ணி டேங்க் = 641012
no 12 gandhi street, pillaiyar kovil pakkathula, 600028 = gandhi street = pillaiyar kovil = 600028
flat 3 anna nagar main road, apollo pharmacy edhirla, 600040 = anna nagar = apollo pharmacy = 600040
45 bharathiyar theru, bus stand kitta, 625001 = bharathiyar theru = bus stand = 625001
मकान नंबर 45, शिव कॉलोनी, हनुमान मंदिर के पास, 302017 = शिव कॉलोनी = हनुमान मंदिर = 302017
फ्लैट 302, गणेश अपार्टमेंट, एसबीआई बैंक के सामने, 411038 = गणेश अपार्टमेंट = एसबीआई बैंक = 411038
गली नंबर 4 मकान 17 नेहरू नगर, सरकारी स्कूल के पीछे, 110008 = नेहरू नगर = सरकारी स्कूल = 110008
बी-12 शास्त्री नगर, पानी की टंकी के बगल में, 462003 = शास्त्री नगर = पानी की टंकी = 462003
"""


@dataclass(frozen=True, slots=True)
class Address:
    text: str
    street: str
    landmark: str
    pincode: str


def addresses() -> list[Address]:
    rows = [line.split(" = ") for line in ADDRESSES.strip().splitlines()]
    return [Address(*(part.strip() for part in row)) for row in rows]


def whole(source: str, family: str) -> Iterator[Said]:
    for line in source.strip().splitlines():
        head, _, texts = line.partition(":")
        asked, _, means = head.partition(" ")
        for text in _list(texts):
            yield Said(asked, text, means, family)


def _every() -> Iterator[Said]:
    yield from _wishes("Tamil", TAMIL_DAYS, TAMIL_SLOTS, TAMIL_ASKS, TAMIL_BEFORE, TAMIL_AFTER, 420)
    yield from _wishes(
        "Roman Tamil", ROMAN_DAYS, ROMAN_SLOTS, ROMAN_ASKS, ROMAN_BEFORE, ROMAN_AFTER, 320
    )
    yield from _wishes("Hindi", HINDI_DAYS, HINDI_SLOTS, HINDI_ASKS, HINDI_BEFORE, HINDI_AFTER, 420)
    yield from _agreements("Tamil", TAMIL_YES, TAMIL_GO, TAMIL_TAIL)
    yield from _agreements("Roman Tamil", ROMAN_YES, ROMAN_GO, ROMAN_TAIL)
    yield from _agreements("Hindi", HINDI_YES, HINDI_GO, HINDI_TAIL)
    for name, tables, leads in (
        ("Tamil", (TAMIL_CHANGES, TAMIL_DOUBTS), TAMIL_YES),
        ("Roman Tamil", (ROMAN_CHANGES, ROMAN_DOUBTS), ROMAN_YES),
        ("Hindi", (HINDI_CHANGES, HINDI_DOUBTS), HINDI_YES),
    ):
        yield from _refusals(f"{name}, a change", tables[0], leads)
        yield from _refusals(f"{name}, a doubt", tables[1], leads)
    yield from _no_days("Tamil", TAMIL_NO_DAY, TAMIL_DAYS)
    yield from _no_days("Roman Tamil", ROMAN_NO_DAY, ROMAN_DAYS)
    yield from _no_days("Hindi", HINDI_NO_DAY, HINDI_DAYS)
    yield from whole(OTHER_WISHES, "other wishes")
    yield from whole(WHOLE_MESSAGES, "whole messages")


def everything() -> list[Said]:
    """Every message once for each question."""
    return list({(said.asked, said.text): said for said in _every()}.values())
