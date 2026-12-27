"""One key for the many spellings of a Hindi or a Tamil word.

There is no correct way to type Hindi or Tamil in Latin letters: "theek", "thik", "teek" and
"ठीक" are one word. A key keeps only what these spellings share, so a word list needs one
spelling, and it covers both scripts. Two different words can get the same key, so use the keys
for everyday words in a known context, and never to read a street name.
"""

import re
import unicodedata

_VIRAMA, _ANUSVARA, _VISARGA, _PULLI = "\u094d", "\u0902", "\u0903", "\u0bcd"


def _pairs(table: str) -> dict[str, str]:
    return dict(pair.split("=") for pair in table.split())


_HINDI_LETTERS = _pairs("""
क=k ख=k ग=g घ=g ङ=n च=ch छ=ch ज=j झ=j ञ=n ट=t ठ=t ड=d ढ=d ण=n त=t थ=t द=d ध=d
न=n प=p फ=f ब=b भ=b म=m य=y र=r ल=l ळ=l व=v श=s ष=s स=s ह=h
""")
_HINDI_VOWELS = _pairs("अ=a आ=a इ=i ई=i उ=u ऊ=u ऋ=ri ए=e ऐ=ai ऑ=o ओ=o औ=au ऍ=e")
_HINDI_SIGNS = {
    "\u093e": "a",
    "\u093f": "i",
    "\u0940": "i",
    "\u0941": "u",
    "\u0942": "u",
    "\u0943": "ri",
    "\u0945": "e",
    "\u0947": "e",
    "\u0948": "ai",
    "\u0949": "o",
    "\u094b": "o",
    "\u094c": "au",
}
_TAMIL_LETTERS = _pairs("""
க=k ங=n ச=s ஞ=n ட=t ண=n த=t ந=n ப=p ம=m ய=y ர=r ல=l வ=v ழ=l ள=l ற=r ன=n ஜ=s
ஷ=s ஸ=s ஹ=k
""")
_TAMIL_VOWELS = _pairs("அ=a ஆ=a இ=i ஈ=i உ=u ஊ=u எ=e ஏ=e ஐ=ai ஒ=o ஓ=o ஔ=au ஃ=")
_TAMIL_SIGNS = {
    "\u0bbe": "a",
    "\u0bbf": "i",
    "\u0bc0": "i",
    "\u0bc1": "u",
    "\u0bc2": "u",
    "\u0bc6": "e",
    "\u0bc7": "e",
    "\u0bc8": "ai",
    "\u0bca": "o",
    "\u0bcb": "o",
    "\u0bcc": "au",
}

_LONG_VOWELS = (("ee", "i"), ("oo", "u"), ("ou", "au"), ("ei", "e"))
_HINDI_SOUNDS = (
    ("chh", "ch"),
    # "अच्छा" and "achha"
    ("chch", "ch"),
    # "rehna" and "rahna", "pehle" and "pahle"
    ("eh", "ah"),
    ("sh", "s"),
    ("ph", "f"),
    ("th", "t"),
    ("dh", "d"),
    ("bh", "b"),
    ("kh", "k"),
    ("gh", "g"),
    ("jh", "j"),
    ("ck", "k"),
    ("w", "v"),
    ("z", "j"),
    ("q", "k"),
    ("x", "ks"),
)
# In Tamil script one letter is k, g and h, and another one is t and d.
_TAMIL_SOUNDS = (
    ("zh", "l"),
    ("ch", "s"),
    ("sh", "s"),
    ("th", "t"),
    ("dh", "t"),
    ("bh", "p"),
    ("kh", "k"),
    ("gh", "k"),
    ("ph", "p"),
    ("ck", "k"),
    ("d", "t"),
    ("b", "p"),
    ("g", "k"),
    ("j", "s"),
    ("c", "k"),
    ("q", "k"),
    ("w", "v"),
    ("z", "l"),
    ("x", "ks"),
    ("f", "p"),
    # "நன்றி" is said and typed "nandri".
    ("nr", "ntr"),
    # "adhey" and "adhe"
    ("ey", "e"),
)
_NASAL_ENDINGS = re.compile(r"^(ha|hu|ho|mai|me|nahi|hai|kyu|karu|jau|du|lu)n$")
_VOWELS = "aeiou"
_SHORTEST_WITH_A_VOWEL = 4


# English words that everybody uses, as they are heard and written in Hindi or Tamil.
_LOANS = """
online: onlain aanlain onlayn anlain|cash: kaish kesh kes|payment: pement pemant peyment paiment
message: mesej maisej mesaj messej mecej|reply: riplai riplay replai|phone: fon pon
number: nambar nambr namber|cancel: kainsil kainsal kansil kensil kensal kaansal kansal kainsel
return: ritarn ritan|manager: mainejar menejar maanejar mainejer|customer: kastamar kastmar
care: keyar ker|order: ardar aardar ordar|delivery: dilivari delivari telivari dilevari dilivri
address: edres adres attras atras edras|confirm: kanfarm kanpaarm konpaarm kanfirm
correct: karekt karekta karektu|parcel: parsal paarsal|booking: buking pukking|book: buk puk
late: let letta laetta|charge: chaarj charj|discount: diskaunt diskount|card: kard kaard
office: ofis aafis aapis|time: taim|ticket: tiket tikat|machine: mashin masin mesin meshin
watchman: vaatchmen vaachmain vochmain vaachman|agent: ejent ejant|staff: staaf
please: plij pliz plis|whatsapp: vaatsap vaatsaip vaatsaep vatsap vhatsap|problem: prablam piraplam
super: suppar soopar|final: fainal|ready: redi reddi|double: dabal tapul
intezaar: intzaar intjaar intajaar intejaar|leave: liv livu|call: kol kaul|loan: lon
perfect: perfekt parfekt perpekt|receive: risiv resiv|wait: veit veyit|arrange: arenj areng
schedule: sedyul sedul|proceed: prosid pirosid porosid|carela: kerla keyarla
prepaid: priped pripaid piripeyt piripeid|prepaidaa: pripeda piripeyta
deliver: dilivar dilevar diliwar delivar|update: apdet apdeit aptet aptet|google: gugal kukul gugul
"""


def _loans(sounds: tuple[tuple[str, str], ...]) -> dict[str, str]:
    said: dict[str, str] = {}
    for entry in _LOANS.strip().replace("\n", "|").split("|"):
        word, _, spellings = entry.partition(": ")
        said |= {_shorten(heard, sounds): _shorten(word, sounds) for heard in spellings.split()}
    return said


def hindi_key(word: str) -> str:
    """The key of a folded word, in Devanagari or in Latin letters."""
    if not word.isascii():
        word = _from_devanagari(word)
    word = _shorten(word, _HINDI_SOUNDS)
    word = _HINDI_LOANS.get(word, word)
    word = re.sub(r"y(?=[ei])", "", word)
    word = _NASAL_ENDINGS.sub(r"\1", word)
    # "Dino se" and "दिनों से"
    word = re.sub(r"(?<=[a-z]{2}o)n$", "", word)
    # "Subah" and "subha" end alike. "Yeh" and "yah" stay, because "ya" means "or".
    if len(word) > 3 and word.endswith("h") and word[-2] in _VOWELS:
        word = word[:-1]
    return word


def tamil_key(word: str) -> str:
    """The key of a folded word, in Tamil script or in Latin letters."""
    if not word.isascii():
        word = _from_tamil(word)
    word = _shorten(word, _TAMIL_SOUNDS)
    return _TAMIL_LOANS.get(word, word)


def _shorten(word: str, sounds: tuple[tuple[str, str], ...]) -> str:
    for spelling, sound in (*_LONG_VOWELS, *sounds):
        word = word.replace(spelling, sound)
    return re.sub(r"(.)\1+", r"\1", word)


_HINDI_LOANS = _loans(_HINDI_SOUNDS)
_TAMIL_LOANS = _loans(_TAMIL_SOUNDS)


def _from_devanagari(word: str) -> str:
    """Letters with a vowel each. The "a" that nobody writes is mostly not spoken either."""
    units: list[list[str]] = []
    for char in unicodedata.normalize("NFC", word):
        if char in _HINDI_LETTERS:
            # "~" is the vowel that is not written.
            units.append([_HINDI_LETTERS[char], "~"])
        elif char in _HINDI_VOWELS:
            units.append(["", _HINDI_VOWELS[char]])
        elif char in _HINDI_SIGNS and units:
            units[-1][1] = _HINDI_SIGNS[char]
        elif char == _VIRAMA and units:
            units[-1][1] = ""
        elif char == _ANUSVARA and units:
            units.append(["n", ""])
        elif char != _VISARGA:
            units.append([char, ""])
    if len(units) > 1 and units[-1][1] == "~":
        units[-1][1] = ""
    for i in range(len(units) - 2, 0, -1):
        if units[i][1] == "~" and units[i - 1][1] and units[i + 1][1] and units[i + 1][0]:
            # "करना" is "karna", not "karana".
            units[i][1] = ""
    return "".join(consonant + vowel for consonant, vowel in units).replace("~", "a")


def _from_tamil(word: str) -> str:
    sounds: list[str] = []
    # "மாற்றம்" is said and typed "maatram".
    for char in unicodedata.normalize("NFC", word).replace("ற்ற", "ட்ர"):
        if char in _TAMIL_LETTERS:
            sounds += [_TAMIL_LETTERS[char], "a"]
        elif char in _TAMIL_SIGNS and sounds:
            sounds[-1] = _TAMIL_SIGNS[char]
        elif char == _PULLI and sounds:
            sounds[-1] = ""
        else:
            sounds.append(_TAMIL_VOWELS.get(char, char))
    return "".join(sounds)


def is_shortened(typed: str, word: str) -> bool:
    """True for "krdo" and "kardo", or "thk" and "theek": the vowels were left out."""
    if len(typed) < 2 or len(typed) >= len(word) or typed[0] != word[0]:
        return False
    if len(typed) < _SHORTEST_WITH_A_VOWEL and not set(typed).isdisjoint(_VOWELS):
        # "Saw" is a word of its own, and no "save".
        return False
    if _consonants(typed) != _consonants(word) or len(_consonants(typed)) < 2:
        return False
    left = iter(word)
    return all(char in left for char in typed)


def _consonants(word: str) -> str:
    return "".join(char for char in word if char not in _VOWELS)
