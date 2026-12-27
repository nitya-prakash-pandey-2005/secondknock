"""Tamil verbs with their endings, and other Tamil and Hindi forms, for `answers.py` and `words.py`.

A Tamil verb ends in who does it and how politely: "anuppunga", "anuppidunga", "anuppividungal",
"anuppungappa". Here the forms are made from a stem and an ending, so a verb needs one line and
not twenty. Only forms that ask us to do something are made. "Anuppiduven" is "I will send it",
and "anuppalaamaa" asks a question: they stay unknown, and an unknown word is no yes.
"""

import re

# --- words for a yes, made of a stem and an ending ------------------------------------

_AFTER_DONE = """dunga dungal dungo dungappa dungamma dungayya du runga rungal rungo ru vidunga
vidungal vidungo vidu dalaam vidalaam ttu"""
_ASKED = "nga ngal ngo ngappa ngamma ngayya"
_LET_IT = "vum laam ttum sollunga sollungal chollunga chollungal sollidunga sollirunga"
_NOT = "adhinga adheenga aadhinga aadheenga aadheergal aadhe aadha aadhingappa"
# "I will" and "she will" take the parcel, or have the cash.
_TAKES = """kiren kuren karen kren kkiren kkuren kkaren ppen kkuven kuven duven duren daren dren
kkolgiren kkolven ppom kkuvom kuvom duvom kkirom krom ppaanga kkuvaanga kuvaanga duvaanga ppaar
ppaaru kkuvaar kkuvaaru duvaar duvaaru ppaan kkuvaan duvaan ppaa ppaal kkuvaa kkuvaal duvaa
duvaal"""
_GIVES = "duren daren dren duven dridren duvom kiren kuren"
_PUT_ASIDE = "tten ttom rukken rukkom ruppen ruppom rukkiren rukkom"
_ENDINGS = {
    "done": _AFTER_DONE,
    "ask": _ASKED,
    "let": _LET_IT,
    "not": _NOT,
    "takes": _TAKES,
    "gives": _GIVES,
    "put": _PUT_ASIDE,
}
_VERBS = """
bring done: anuppi vandhu kuduthu koduthu thandhu kondandhu
bring ask: anuppu kudu kodu
bring let: anuppa vara kudukka kodukka thara
go done: panni seidhu senju senji pottu mudichu mudichi ezhudhi
go ask: pannu podu seyyu
go let: panna seyya poda
dont not: anupp pann var kudukk kodukk seyy sey pod maatth vaang thar
take takes: vaangi eduthu pettru petru
ready gives: kuduthu koduthu thandhu
ready put: vachu vechu vachi vechi
"""


def _forms() -> str:
    lines = []
    for line in _VERBS.strip().splitlines():
        kind, _, stems = line.partition(":")
        tag, endings = kind.split()
        words = [stem + end for stem in stems.split() for end in _ENDINGS[endings].split()]
        lines.append(f"{tag}: {' '.join(words)}")
    return "\n".join(lines)


# The tags are those of `everyday.py`.
TAMIL = f"""
{_forms()}
yes: aamaa ama amaam aamam யெஸ் urudhiyaa
oh: ஆங் ஆன்
other: yaar yaaru yaarunga okva okvaa okeva okevaa ஓகேவா ஓக்கேவா
you: amaa ஜி annaachi annaachchi
person: ammamma ammaamma அம்மம்மா அம்மாச்சி
fine: rait raittu ரைட் ரைட்டு perfect eththukkiren eththukkaren eththukkuren vasadhidhaan
go: erpaadu arrange schedule proceed
be: edhirpaarkkiren edhirpaakkuren edhirpaakkaren edhirpaakkiren edhirpaarppen edhirpaarkkirom
keepit: vachukkalaam vechukkalaam vachikkalaam vechikkalaam vachukalaam
take: eduppen
service: pathiramaa pathiramaaga kavanamaa jaakkiradhaiyaa jaakradhaiyaa
small: muzhu maadhiri maadhiriye onnum annaikku annikku appave adhaye adhaiye idhaye
small: siramathukku thondharavukku kashtathukku thaamadhathukku riplaikku kaathuttu kaathukittu
small: nerathukke nerathulaye taimla taimku taimukke taimulaye
go: panniralaam panniralam pannirlaam pannirlam பண்ணிரலாம் பண்ணிர்லாம் pottiralaam pottiralam
fine: சரீ செரீ
you: அமா
thanks: நன்றிங்கோ நன்றிங்க nandringo nandringa
ready: kattiren kattidren kattiduren kattidaren kattuven கட்டிறேன் கட்டிடுறேன் கட்டிடறேன்
yes: ஆம
"""

HINDI = """
yes: यस येस यप
fine: राइट डन ओक सुविधाजनक
go: fix arrange schedule proceed vyavastha intezaam intejam nipta niptao niptaiye niptado
say: bataya batayi bataye kaha kahe
late: bhulna bhuliye bhuliega bhuliyega bhulo bhulna
you: huzoor hazoor hujur हुजूर हजूर
fine: ढीक ठिक
small: sem same samaya
take: receive risiv
service: sambhalkar savdhani
"""

# In the style of `everyday.TOGETHER`. "Bring it, the cash is ready" is no order for cash.
# "It is enough if it comes" asks for the parcel, so it agrees to a visit and never to a return.
# "OK, take it away" agrees to a return, and "take it away to my home" wants the parcel.
TOGETHER = """
bring: <bring> ~ <cash> <ready> | <bring> ~ <cash> ~ <ready> | aala <bring> | aal <bring>
bring: aalai <bring> | deliver <go> | delivery <go>
fine: double <fine> | double <yes> | டபுள் <fine> | டபுள் <yes> | डबल <fine>
fine: oththu varum | sari varum | sari padum | sarippadum | set aagum | set aayidum | suit aagum
fine: work aagum | set dhaan
bring: vandhaa podhum | vandhaal podhum | kuduthaa podhum | kuduthaal podhum | koduthaal podhum
bring: anuppinaa podhum | anuppinaal podhum | anuppunaa podhum | vandhaa ~ <fine>
bring: vandhaal ~ <fine> | kuduthaa ~ <fine> | kuduthaal ~ <fine> | koduthaal ~ <fine>
bring: anuppinaa ~ <fine> | anuppunaa ~ <fine> | anuppinaal ~ <fine>
fine: endha <trouble> <nahi>
fine: neenga sonnadhu ~ <fine> | neenga solradhu ~ <fine> | sonnadhu ~ <fine> | solradhu ~ <fine>
other: naan sonna | naan sonnadhu | naanga sonna | naanga sonnadhu
small: sonna neram | sonna nerathukku | sonna nerathukke | sonna nerathula | sonna time
small: sonna taimla | sonna taimku | sonna taimukku
small: <late> aayiduchu | <late> aayiduchi | <late> aachu | <late> aagiduchu
be: வெயிட் பண்றேன் | வெயிட் பண்ணுறேன் | வெயிட் பண்ணறேன்
be: adhukkulla vandhuduven | adhukkulla vandhuruven | veettukku vandhuduven
be: veettukku vandhuruven | adhukkulla veettukku vandhuduven | adhukkulla veettukku vandhuruven
be: phone aanla ~ <be> | phone onla ~ <be> | phone on la ~ <be> | phone pakkathulaye ~ <ready>
be: phone pakkathula ~ <ready> | phone kaila ~ <ready> | phone kailaye ~ <ready>
go: apdiye ~ vachukonga | appadiye ~ vachukonga | apdiye ~ vachikonga | apdiye <keepit>
go: adhe ~ <keepit> | poy <go> | poy <go> <go>
fine: kisi tarah ki <trouble> <nahi> | kisi bhi tarah ki <trouble> <nahi> | acchi baat | achhi baat
fine: suit karega | suit karta | suit kar raha | aapne <fine> <say> | aapne bilkul <fine> <say>
small: usi par | usi pe | usi samay par | usi time par | us din | uss din | jo samay <say>
small: jo time <say> | jaisa <say> | pareshani ke liye | taklif ke liye | takleef ke liye
small: asuvidha ke liye | deri ke liye | der ke liye
be: tab tak aa jaunga | tab tak aa jaungi | tab tak aa jayenge | tab tak ghar aa jaunga
be: tab tak ghar aa jaungi | tab tak pahunch jaunga | tab tak pahunch jaungi | aa jaunga ghar
be: aa jaungi ghar | phone jarur uthaunga | phone jarur uthaungi | phone jarur uthayenge
be: phone jarur utha lunga | phone jarur utha lungi
take: receive kar <take> | receive <go> <take> | receive <take>
service: sambhal ke | sambhal kar
bring: ghar aakar <bring> | ghar aake <bring> | aakar <bring> | aake <bring>
yes: <yes> ~ chacha ji | <yes> ~ kaka ji | <yes> ~ kaka | <yes> ~ tau ji
fine: <fine> ~ chacha ji | <fine> ~ kaka ji | <fine> ~ kaka | <fine> ~ tau ji
fine: adhe dhaan $ | adhe thaan $ | adhe tha $ | அதேதான் $
yes: <yes> le | <yes> ley
fine: <fine> le | <fine> ley
small: nu sonnen la | nu sonnenla | nu sonnene | nu solliten la | nu sollitten la
thanks: kadavul aasirvaadham | kadavul aasirvadham | kadavul aaseervaadham | kadavul punniyam
thanks: unga udhavikku nandri | udhavikku nandri | unga udhavikku thanks | udhavikku thanks
thanks: jeete raho | jite raho | khush raho | khush rahiye | sukhi raho | bhagwan bhala kare
seeyou: paarppom | paarpom | paarkkalaam
turnback: <yes> eduthuttu ponga $ | <fine> eduthuttu ponga $ | <yes> eduthuttu poidunga $
turnback: <fine> eduthuttu poidunga $ | <fine> <you> eduthuttu ponga $
turnback: <yes> <you> eduthuttu ponga $
turnback: <back> eduthuttu ponga | <back> eduthukittu ponga | <turnback> eduthukonga
turnback: <turnback> eduthukkonga | <back> eduthuttu poidunga | <turnback> eduthuttu ponga
"""

# "Aamaa-yyaa", "sari-ngappaa", "correct-unga": a yes with an ending for a sir or a friend. These
# are patterns and no sounds, because "aamaa" sounds like "ammaa" and "sari" like "saaree".
# "Sariyaa" and "ok-yaa" ask "is it right?", so a short "yaa" counts only after "aamaa".
_POLITE_YES = re.compile(
    r"(?:ஆமா(?:ம்)?யா|(?:ஆமா(?:ம்)?|சரி|செரி|ஓ(?:க்)?கே|கரெக்ட(?:்ட)?ு?|ரைட்ட?ு?|நிச்சயமா|கண்டிப்பா)"
    r"(?:ங்க(?:ய்யா|ப்பா|ம்மா|ண்ணா|ண்ணே)?|ங்கோ|ய்யா|ப்பா|பா|ம்மா|மா(?:ம்)?|ண்ணா|ண்ணே|டா))"
    r"|(?:aa+ma+m?|s[ae]r+[ie]+|oke+|okay|correct+u?|right+u?)"
    r"(?:ng(?:a|o|e|ayy?a+|aiyy?a+|app?a+|amm?a+|ann?a+)|[yi]ya+|pp?a+|mm?a+|nn?a+)"
    r"|ama+ng(?:a|o|ayy?a+|app?a+)"
)


def agrees_politely(word: str) -> bool:
    return _POLITE_YES.fullmatch(word) is not None


# "Sari aana" and "aama le, aana" are "yes, but". In Hindi "aana" and "le aana" ask us to come.
_YES_BUT = re.compile(r"(?<!\w)(?:a+ma+m?|s[ae]ri)(?: ley?)?[ ,.]+a+na+(?!\w)")


def says_yes_but(folded: str) -> bool:
    return _YES_BUT.search(folded) is not None


# "I will be home by then", "I am waiting", "this time I will pick up the phone", "that time suits
# me": who says this expects a visit.
_EXPECTS_A_VISIT = re.compile(
    r"van(?:dh|th)u(?:du|ru|)ve+n|வந்து(?:டு|ரு)?வேன்"
    r"|(?:aa|pahunch|pahuch) ja(?:un|oon|u|ye|aye)n?g[aie]"
    r"|(?:आ|पहुंच|पहुँच|पहुच) जा(?:ऊं|ऊँ|उं|उ|ऊ|एं|एँ|ये|यें)ग[ाीे]"
    r"|\b(?:wait|weit) pan|வெயிட் பண்|காத்திரு|காத்துட்டு|kaathu|kaathiru|int[ae]*[zj]aa?r|इंत[ज़जा]*र"
    r"|\b(?:phone|fone) (?:on|jarur|zaroor|pakka|eduk|utha)|(?:போன்|ஃபோன்) (?:ஆன|பக்|கை|எடு)"
    r"|(?:फोन|फ़ोन) (?:जरूर|ज़रूर|चालू|ऑन|पास|उठा)"
    r"|(?:andha|antha|indha|intha|perfect) (?:time|taim|neram)|(?:time|taim|டைம்) (?:set|செட்)"
    r"|\bvaranum|வரணும்|\bnaan (?:ready|redi)|நான் ரெடி"
    r"|\b(?:late|miss) (?:pan|aag)|(?:லேட்|மிஸ்) (?:பண்|ஆக)"
    r"|(?:i[nd]*(?:dh|th)a) (?:thadava|murai|vaa?t+i)|இந்த (?:தடவ|முறை|வாட்டி)|इस बार|\bis ba+r"
    r"|(?:அந்த|இந்த|பெர்[பஃ][ெ்]?[பஃ]?ெக்ட்) (?:டைம|நேர)|(?:उस|इस) (?:समय|टाइम|वक्त)"
)


def expects_a_visit(folded: str) -> bool:
    return _EXPECTS_A_VISIT.search(folded) is not None


# --- two words that are one verb --------------------------------------------------------

# "பண்ணி விடுங்க" is "do it". Alone, "விடுங்க" is "leave it", and would give the parcel up.
_DOES_IT = re.compile(
    r"(?<![\w\u0b80-\u0bff])(அனுப்பி|பண்ணி|போட்டு|வந்து|குடுத்து|கொடுத்து|தந்து|முடிச்சு|செஞ்சு|செய்து"
    r"|கொண்டாந்து|மாத்தி|மாற்றி|எழுதி) ?(?:வி(?:டு|ட்டுடு|ட்டிடு)(?:ங்க|ங்கள்|ங்களேன்)?|வை(?:ங்க|யுங்க|யுங்கள்"
    r"|க்கவும்|த்துடுங்க))(?![\w\u0b80-\u0bff])"
)
_DOES_IT_IN_LATIN = re.compile(
    r"(?<!\w)(anup+i|pan+i|pot+u|van(?:dh|th)u|k[uo]duth+u|than(?:dh|th)u|mudichu|senju|se[iy](?:dh|th)u"
    r"|kondan(?:dh|th)u|maath?thi|maatri|e[zl]h?u(?:dh|th)i) ?(?:vidu(?:nga|ngal|ngo)?|vit+udunga"
    r"|vai(?:nga|ngal|kavum|yunga))(?!\w)"
)
# "பாத்து பண்ணுங்க" is "do it with care". It sounds like "பத்து", which is ten.
_WITH_CARE = re.compile(
    r"(?<![\w\u0b80-\u0bff])(?:பா(?:ர்)?த்து|paa?r?thu) (?=கொண்|பண்|செய்|வாங்க|குடு|அனுப்|kon|pan+|sei|sey"
    r"|vaa?nga|kudu|anup)"
)


# "ऐसे ही रहने दो" keeps the plan. "रहने दो" alone gives the parcel up.
_KEEP_IT_SO = re.compile(
    r"(?<![\w\u0900-\u097f])(?:ऐसे|ऐसा|वैसे|वैसा|यही|वही|aise|aisa|[wv]aise|[wv]aisa|yahi|wahi)"
    r" (?:(?:ही|hi) )?"
    r"(?:रहने|rehne|rahne) (?:दो|दीजिए|दीजिये|दीजिएगा|देना|do|dijiye|dena)(?![\w\u0900-\u097f])"
)
_WITH_CARE_IN_HINDI = re.compile(
    r"(?<![\w\u0900-\u097f])देख (?:के|कर) (?=(?:कर|भेज|ला|ले) ?(?:दो|दे|दीजिए|आ))"
)


# "பண்ணவே இல்ல" is a strong "பண்ணல": "did not do it at all".
_NOT_AT_ALL = [
    (re.compile(rf"(?<![\w\u0b80-\u0bff])(?:{verb})(?: ?{never})(?![\w\u0b80-\u0bff])"), plain)
    for never, verbs in (
        (
            r"இல்ல(?:வே இல்ல)?[ைே]?",
            (
                ("பண்ணவே", "பண்ணல"),
                ("செய்யவே", "செய்யல"),
                ("போடவே", "போடல"),
                ("(?:கு|கொ)டுக்கவே", "பண்ணல"),
                ("அனுப்பவே", "அனுப்பல"),
                ("வரவே", "வரல"),
            ),
        ),
        (
            r"il+[ae]+[iy]?",
            (
                (r"pan+av[aey]+", "pannala"),
                (r"se[iy]+av[aey]+", "seiyala"),
                (r"podav[aey]+", "podala"),
                (r"k[ou]duk+av[aey]+", "pannala"),
                (r"anup+av[aey]+", "anuppala"),
                (r"varav[aey]+", "varala"),
            ),
        ),
    )
    for verb, plain in verbs
]
# "எந்த ஆர்டரும் பண்ணல" and "order edhuvum pannala": no order at all.
_NO_ORDER = re.compile(
    r"(?<![\w\u0b80-\u0bff])(?:(?:endha|entha|எந்த) )?(order|ஆர்டர)(?:um|ும்|ுமே|்)?"
    r"(?: (?:e(?:dh|th)uvum|e(?:dh|th)uvume|on+um|on+ume|எதுவும்|எதுவுமே|ஒ[னண]்[னண]ும்))?"
    r" (?=(?:pan+ala|seiyala|podala|பண்ணல|செய்யல|போடல)(?![\w\u0b80-\u0bff]))"
)
# "मैंने ऑर्डर नहीं दिया": who says "I" placed no order. "मेरा ऑर्डर नहीं दिया" was not brought.
_SMALL_IN_HINDI = r"(?: (?:तो|ही|भी|कोई|कभी|यह|ये|ऐसा|कुछ|to|toh|hi|bhi|koi|kabhi|yeh|ye|aisa|kuch))"
_NEVER_GAVE_AN_ORDER = re.compile(
    r"(?<![\w\u0900-\u097f])((?:मैं?ने|हमने|maine|mainne|mene|meine|humne|hamne)"
    rf"{_SMALL_IN_HINDI}{{0,3}} (?:ऑर्डर|आर्डर|ओर्डर|ऑडर|order|ordar|oder){_SMALL_IN_HINDI}{{0,2}}"
    r" (?:नहीं|नही|नहि|nahi|nahin|nhi|nai)) (दिया|diya)(?![\w\u0900-\u097f])"
)


# "அனுப்புங்க்" is a slip on the phone for "அனுப்புங்க".
_ONE_SIGN_TOO_MANY = re.compile(r"((?:[டணதபர]ு|(?<![\w\u0b80-\u0bff])வா)ங்க)்(?![\w\u0b80-\u0bff])")


# "பண்ணுஙக" lacks a sign, and "பன்னுங்க" has the other n. "பன்னிரண்டு" is twelve and stays.
_OTHER_N = re.compile(r"(?<![\w\u0b80-\u0bff])பன்னு(?=ங்க|டா|பா|(?![\w\u0b80-\u0bff]))")


# "Anuppuga" and "vetla" each lack a letter. "Amma vetla kudunga" must stay "at my mother's".
_LACKS_AN_N = re.compile(r"(?<!\w)(anup+u|pan+u)ga(?!\w)")
_LACKS_AN_E = re.compile(r"(?<!\w)vetla(?!\w)")
# "Aama le aana": without the "mate" nobody takes it for the Hindi "le aana", bring it.
_MATE_BUT = re.compile(r"(?<!\w)(a+ma+m?|s[ae]ri) ley?(?=[ ,.]+a+na+(?!\w))")
_WANTED = re.compile(r"(?<!\w)ven+um(?!\w)")


def joined_verbs(folded: str) -> str:
    folded = _LACKS_AN_E.sub("veetla", _LACKS_AN_N.sub(r"\1nga", folded))
    folded = _MATE_BUT.sub(r"\1", _WANTED.sub("venum", folded))
    folded = _ONE_SIGN_TOO_MANY.sub(r"\1", folded.replace("ஙக", "ங்க"))
    folded = _OTHER_N.sub("பண்ணு", folded)
    folded = _NEVER_GAVE_AN_ORDER.sub(
        lambda m: f"{m[1]} {'kiya' if m[2] == 'diya' else 'किया'}", folded
    )
    for spelling, plain in _NOT_AT_ALL:
        folded = spelling.sub(plain, folded)
    folded = _NO_ORDER.sub(lambda m: "order " if m[1] == "order" else "ஆர்டர் ", folded)
    folded = _WITH_CARE_IN_HINDI.sub("", _KEEP_IT_SO.sub("वही रखो", folded))
    folded = _DOES_IT.sub(r"\1டுங்க", folded)
    folded = _DOES_IT_IN_LATIN.sub(r"\1dunga", folded)
    return _WITH_CARE.sub("", folded)


# --- a wish in other words ------------------------------------------------------------

_LETTER = r"\w\u0900-\u0963\u0966-\u097f\u0b80-\u0bff"
_START, _END = rf"(?<![{_LETTER}])", rf"(?![{_LETTER}])"

_GOOD = (
    r"(?:(?:ரொம்ப|romba) )?(?:நல்லா ?(?:இருக்கும்|ருக்கும்|யிருக்கும்|இருக்கு)|நல்லது|போதும்|சரி"
    r"|பரவா(?:யில்ல|யில்லை|ல்ல)|ஓகே|பெட்டர்|(?:வசதியா|உதவியா|ஹெல்ப்ஃபுல்லா|ஹெல்ப்பா) இருக்கும்"
    r"|nalla+ ?(?:iru|ru)k+um|nalla+ ?iruk+u|nalla(?:dhu|thu)|po(?:dh|th)um|se?a?ri|ok|okay|better"
    r"|parava+l+a|(?:vasa(?:dh|th)iya|help ?a?|helpful ?a?|udhaviya) iruk+um)"
)
# "If you sent it", "could you bring it" and "tell him to come" all ask for the same.
_ASKING_VERB = [
    (re.compile(rf"{_START}(?:{way}){_END}"), asked)
    for asked, if_so, to_do in (
        ("அனுப்புங்க", r"அனுப்[பி][\u0b80-\u0bff]*னா(?:ல்)?", r"அனுப்ப"),
        ("anuppunga", r"anup+[iu]na+l?", r"anup+a+"),
        ("குடுங்க", r"(?:குடு|கொடு)த்தா(?:ல்)?|தந்தா(?:ல்)?", r"குடுக்க|கொடுக்க|தர"),
        ("kudunga", r"k[uo]duth+a+l?|than(?:dh|th)a+l?", r"k[uo]duk+a+|thara+"),
        (
            "வாங்க",
            r"(?:(?:கொண்டு|எடுத்துட்டு|எடுத்து) ?)?வந்தா(?:ல்)?|கொண்டாந்தா",
            r"(?:(?:கொண்டு|எடுத்துட்டு|எடுத்து) ?)?வர",
        ),
        (
            "vaanga",
            r"(?:(?:kondu|eduthu(?:t+u)?) ?)?van(?:dh|th)a+l?",
            r"(?:(?:kondu|eduthu(?:t+u)?) ?)?vara+",
        ),
        ("பண்ணுங்க", r"பண்ண?[ிு]னா(?:ல்)?|செஞ்சா|செய்தா(?:ல்)?", r"(?<=டெலிவரி )பண்ண|(?<=டெலிவர் )பண்ண"),
        (
            "pannunga",
            r"pan+[iu]na+l?|senja+",
            r"(?<=deliver )pan+a+|(?<=delivery )pan+a+|(?<=send )pan+a+",
        ),
    )
    for way in (
        rf"(?:{if_so}) {_GOOD}",
        rf"(?:{to_do}) ?(?:முடியு(?:மா|ங்களா|ம்களா|மாங்க)|mudi(?:y?u)(?:ma+|ngala+|manga))",
        rf"(?:{to_do})(?:ச்)? ?(?:சொல்லு(?:ங்க|ங்கள்|ங்களேன்)|சொல்லிடுங்க"
        r"|s+ol+u(?:nga|ngal|ngalen)|sol+idunga)",
    )
]
_TELL_THEM = re.compile(rf"{_START}(?:பண்ண ?சொல்லு(?:ங்க|ங்கள்)|(pan+a+) ?s+ol+ung(?:a|al)){_END}")
_LET_US_KEEP_IT = re.compile(
    rf"{_START}(?:வ[ைெ]?ச்ச[ுி]க்?கலாம்|வைக்கலாம்"
    rf"|(v[ae]ch+[iu]k+ala+m|va?i?ek+ala+m|vaik+ala+m)){_END}"
)
# "वापस ला दो" is "bring it again", and "वापस भेज दो" would give it up.
_HINDI_BRING = re.compile(
    rf"{_START}(?<!वापस )(?<!वापिस )ला(?= (?:दो|दे|दीजिए|दीजिये|दीजिएगा|देना){_END})"
)
# "அப்போ தான் ஆள் இருப்பாங்க" says that somebody is at home. It asks for nobody.
_SOMEBODY_IS_IN = re.compile(
    rf"{_START}(?:ஆள்(?:ுங்க|ங்க)? இரு(?:ப்ப|க்காங்க)[\u0b80-\u0bff]*"
    rf"|aa?l(?:u|unga)? iru(?:p+a+|k+a+n?g)[a-z]*){_END}"
)

# "Kaalaila vechukonga" keeps the morning for us, and "vechukonga" alone keeps the parcel.
# "Naalaikku kidaikkumaa" asks for the parcel, and "refund naalaikku kidaikkumaa" does not.
_KEEP_THE_TIME = re.compile(
    rf"{_START}(?:வ[ைெ]?ச்ச[ிு]க்க?[ோொ]ங்க(?:ள்)?|(v[ae]i?ch+[iu]k+[ou]+ng(?:a|al|o))){_END}"
)
_WILL_I_GET_IT = re.compile(
    rf"{_START}(?:கிடை(?:க்)?கு(?:மா|ங்களா)|கெடைக்குமா|(k[ie]d+a+[iy]?k+u(?:ma+|ngala+))){_END}"
)
_NAMES_A_DAY = re.compile(
    r"நாள|இன்ன|இன்று|டுடே|திங்கள்|செவ்வாய்|புதன்|வியாழன்|வெள்ளி|சனி|ஞாயிறு|தேதி|calendar|thethi"
    r"|naala[in]|nalai|in+[ai]+k+[iu]|today|tomorrow|day$|thingal|sevvai|[bp]udhan|viyazhan|velli|sani"
)
_ONLY_THE_PARCEL = re.compile(
    rf"(?:{_START}(?:hello|sir|bro|anna|enakk?u|naan|en|parcel|order|delivery|deliver|appo|seri|sari"
    r"|day after|ஹலோ|சார்|அண்ணா|எனக்கு|என்|பார்சல்|ஆர்டர்|டெலிவரி|அப்போ|சரி|மறு)"
    rf"{_END}[ ,.]*)*"
)
_SUITS_ME = re.compile(
    rf"{_START}(?:(?:டைம்|நேரம்) )?(?:எனக்கு )?(?:செட்|கரெக்ட்|சூட்) (?:ஆகும்|ஆயிடும்){_END}"
    rf"|{_START}((?:(?:time|neram) )?(?:enakk?u )?(?:set|suit|correct) (?:aa?g?um|aayidum)){_END}"
)
_BLESSES = re.compile(
    rf"{_START}(?:கடவுள் ஆசீர்வாதம்|kadavul aa?s[ie]+r?va+dh?a+m|(?:जीते|खुश|सुखी) रहो){_END}"
)


def _with_a_time(match: re.Match[str], asked: tuple[str, str], *, only_that: bool) -> str:
    *earlier, time = _MARK.split(match.string[: match.start()].rstrip(" ,"))[-1].split() or [""]
    names_it = _NAMES_A_DAY.search(time) or _NAMES_A_PART.search(time)
    if not names_it or (only_that and not _ONLY_THE_PARCEL.fullmatch(" ".join(earlier))):
        return match[0]
    return asked[1] if match[1] else asked[0]


_TAKE_IT_BACK = re.compile(
    rf"{_START}(?:திரு(?:ப்)?பி (?:எடுத்துட்டு|எடுத்துக்கிட்டு) (?:போங்க|போயிடுங்க)"
    rf"|(thirup+i edut+hu(?:t+u|kit+u) (?:ponga|po[iy]+dunga))){_END}"
)
_WHENEVER = re.compile(rf"{_START}जब (?:भी )?(?:आपकी )?मर्जी(?: हो| आए)?{_END}")


# --- after work -----------------------------------------------------------------------

_WORK_IN_TAMIL = (
    r"(?:ஆ(?:பீ|பி|ஃபீ|ஃபி)(?:ஸ்|சு)|வேலை?|டூட்டி|டியூட்டி|ட்யூட்டி|ஷிஃப்ட்|ஷிப்ட்)"
    r"(?:ல இருந்து|லேர்ந்து|லேந்து|லிருந்து)?"
)
_WORK_IN_LATIN = r"(?:off?ic?e?|offi[cs]e?|ofis|vela[iy]?|work|duty|shift)(?: ?la irun(?:dh|th)u)?"
_DONE = (
    r"(?:முடி(?:ஞ்சு|ஞ்சதும்|ஞ்ச|ஞ்சப்புறம்|ஞ்சிட்டு|ஞ்சுட்டு|ஞ்சவுடனே|ச்சு|ச்சதும்|ச்சிட்டு|ச்சுட்டு|ந்து|ந்ததும்|ந்தவுடன்|ந்த|த்து|த்துவிட்டு)"
    r"|விட்டு|விட்டதும்)"
)
_DONE_IN_LATIN = (
    r"(?:mudi(?:nj|n?ch|n[dt]h)+[aiu]*(?:th?h?um|dhum|t+u|vudane|ppuram|purom)?"
    r"|vit+u|vit+a(?:dh|th)um)"
)
_THEN = r"(?: (?:பிறகு|அப்புறம்|அப்பறம்|பின்னாடி|பின்|உடனே|piragu|ap+[ua]?ram|pin+adi|udane))?"
_WORK_IN_HINDI = r"(?:ऑफिस|आफिस|ऑफ़िस|ओफिस|दफ्तर|काम|ड्यूटी|जॉब|शिफ्ट)"
_AFTER_WORK = [
    (
        re.compile(rf"{_START}{_WORK_IN_TAMIL} {_DONE}{_THEN}{_END}"),
        "மாலை",
    ),
    (re.compile(rf"{_START}{_WORK_IN_LATIN} {_DONE_IN_LATIN}{_THEN}{_END}"), "maalai"),
    (
        re.compile(
            rf"{_START}(?<!इस )(?<!उस )(?<!एक ){_WORK_IN_HINDI}"
            r"(?: से (?:वापस )?(?:आने|लौटने|छूटने|निकलने)| (?:खत्म|ख़त्म|पूरा) होने| छूटने)? के बाद"
            rf"{_END}"
        ),
        "शाम को",
    ),
]
# Why they missed the parcel yesterday is no wish: "வேலை முடிஞ்சு வரதுக்குள்ள போயிட்டாங்க".
_TOLD = re.compile(
    rf"{_START}(?:நேத்து|நேற்று|நேத்திக்கு|net+hu|net+ru|nethiku|कल रात|था|थी|थे|गया|गई|गयी|आया|आई)"
    rf"{_END}|வர(?:்ற)?துக்குள்ள|போச்சு|போயிட்ட|vara?(?:dh|th)uk+ul+a|pochu|poi?t+a"
)
_NAMES_A_PART = re.compile(
    r"காலை|மாலை|மதிய|மத்திய|சாய|இரவு|ராத்திரி|நைட்|ஈவ்|ஈவி|மார்னிங்|ஆஃப்டர்|ஆப்டர்|मॉर्निंग|सुबह|शाम|दोपहर|रात|बजे"
    r"|kaa?lai|kaa?lay|maa?lai|m?adhiy|mathiy|saa?ya|saa?yi|iravu|night|morning|evening|afternoon"
    r"|\d ?(?:மணி|mani|am|pm|baje)|மணிக்கு|manik+u"
)
_MARK = re.compile(r"[.,!?;\n।]")


def after_work(folded: str) -> str:
    """ "ஆபீஸ் முடிஞ்சு" and "ऑफिस के बाद" are the evening."""
    for spelling, evening in _AFTER_WORK:

        def said(match: re.Match[str], evening: str = evening) -> str:
            text = match.string
            before = _MARK.split(text[: match.start()])[-1]
            after = _MARK.split(text[match.end() :])[0]
            if _TOLD.search(before) or _TOLD.search(after):
                return match[0]
            rest = text[: match.start()] + text[match.end() :]
            # "6 மணிக்கு, ஆபீஸ் முடிஞ்சு": they have named the hour, and it counts.
            return " " if _NAMES_A_PART.search(rest) else evening

        folded = spelling.sub(said, folded)
    return folded


def plain_request(folded: str) -> str:
    """Say a Tamil or Hindi wish in the words that the rules know.

    Only for the look for a wish, which is shown to the customer before anything is booked.
    """
    folded = _HINDI_BRING.sub("भेज", after_work(folded))
    for spelling, asked in _ASKING_VERB:
        folded = spelling.sub(asked, folded)
    folded = _TELL_THEM.sub(lambda m: "pannunga" if m[1] else "பண்ணுங்க", folded)
    for suits in (_LET_US_KEEP_IT, _SUITS_ME):
        folded = suits.sub(lambda m: "seri" if m[1] else "சரி", folded)
    folded = _KEEP_THE_TIME.sub(
        lambda m: _with_a_time(m, ("பண்ணுங்க", "pannunga"), only_that=False), folded
    )
    folded = _WILL_I_GET_IT.sub(
        lambda m: _with_a_time(m, ("அனுப்புங்க", "anuppunga"), only_that=True), folded
    )
    folded = _TAKE_IT_BACK.sub(lambda m: "return pannunga" if m[1] else "ரிட்டர்ன் பண்ணுங்க", folded)
    folded = _WHENEVER.sub("कभी भी", _BLESSES.sub(" ", folded))
    return without_who_is_in(folded)


def without_who_is_in(folded: str) -> str:
    return _SOMEBODY_IS_IN.sub(" ", folded)
