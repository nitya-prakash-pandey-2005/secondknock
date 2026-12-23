"""Find wording that promises money: refunds, discounts, free delivery and the like.

The check errs on the safe side. Naming such a thing counts as a promise unless the words
right beside it clearly turn it down, as in "we cannot give a discount". A "no" elsewhere
in the message does not count, because "no problem, you get a refund" is a promise. The
cost is an occasional false alarm, which a member of staff clears by rephrasing.
"""

import re
import unicodedata

_TERMS = [
    # English, also used in Hinglish
    r"refund(?:s|ed|ing|able)?",
    r"reimburse\w*",
    r"discount(?:s|ed)?",
    r"cash ?-?back",
    r"coupons?",
    r"vouchers?",
    r"promo(?: ?codes?)?",
    r"compensat\w+",
    r"money[ -]back",
    r"pay you back",
    r"return your money",
    r"free (?:home )?(?:delivery|shipping|gift|of (?:cost|charge))",
    r"(?:for|delivery|shipping|deliver(?:ed)? it) free",
    r"free (?:mein|me)",
    r"no (?:delivery|shipping) (?:charges?|fees?|costs?)",
    r"waive\w*",
    r"(?:store|wallet) credit",
    r"(?:special|lower|reduced) (?:offer|price)",
    r"\d+ ?(?:%|percent|per cent|pratishat|प्रतिशत|फीसदी|சதவீதம்)(?: (?:off|discount))?",
    r"(?:(?:rs\.?|inr|₹) ?\d+|\d+ ?(?:rs|rupees|rupaye|rupay|रुपये|ரூபாய்)) "
    r"(?:off|less|back|kam|wapas|कम|वापस|குறைவாக)",
    # Hinglish. "chhoot gayi" means "was missed".
    r"(?:chhoot|chhut|choot)(?! (?:ga|ja|gya))",
    r"(?:paise|paisa|rakam) (?:wapas|vapas|waapas|wapis|lauta\w*)",
    r"muft|mufat",
    r"mua+[vw]a?[jz]a|harjana",
    # Hindi. "छूट गई" means "was missed".
    r"रिफंड|रीफंड|रिफन्ड",
    r"छूट(?! (?:ग|जा))",
    r"डिस्काउंट",
    r"कैश ?बैक",
    r"कूपन|वाउचर",
    r"मुआवजा|हर्जाना",
    r"मुफ्त",
    r"फ्री (?:डिलीवरी|में)|डिलीवरी फ्री",
    r"(?:पैसे|पैसा|रकम|राशि) (?:वापस|लौटा\S*)",
    # Tamil, in both scripts. \S* takes the case ending.
    r"தள்ளுபடி\S*",
    r"டிஸ்கவுண்ட்\S*",
    r"(?:ரீ|ரி)ஃ?ப(?:ண்ட்|ன்ட்)\S*",
    r"கேஷ் ?பேக்\S*",
    r"கூப்பன்\S*",
    r"இழப்பீ\S*",
    r"இலவச\S*",
    r"பண(?:ம்|த்தை|த்தைத்) (?:திரும்ப|திருப்பி)\S*",
    r"சலுகை\S*",
    r"thallupadi\w*|tallupadi\w*|ilavasa\w*|pana(?:m|tha) thiru\w*",
]
# Hindi and Tamil vowel signs are not letters to \w, so both ends are checked by hand.
_INDIAN = "[\\u0900-\\u0963\\u0b80-\\u0bff]"
_TERM = re.compile(
    rf"(?<![^\W_])(?<!{_INDIAN})(?:{'|'.join(_TERMS)})(?![^\W_])(?!{_INDIAN})"
)

# Found terms are replaced by this mark and a number, so the patterns below stay short.
_MARK = "\ue000"
_LIST = re.compile(
    rf"{_MARK}(\d+){_MARK}(?:\s*[,/&]\s*|\s+)"
    rf"(?:(?:or|and|nor|any|a|ya|aur|या|और|அல்லது|மற்றும்)\s+)*{_MARK}(\d+){_MARK}"
)

_GIVE = (
    r"(?:give|giving|offer|offering|promise|promising|provide|providing|arrange|process|issue"
    r"|approve|do|make|guarantee|have)"
)
_DECLINED_BEFORE = re.compile(
    r"(?:"
    # "we cannot give you any ..."
    r"\b(?:cannot|can ?not|can't|could not|do not|don't|does not|will not|won't|not|never|unable)"
    rf"(?: (?:be|able|to|allowed|going|currently))* {_GIVE}(?: (?:or|and) {_GIVE})*"
    r"(?: (?:you|a|any|the|for|such|kind|of))*"
    # "there is no ..."
    r"|\bno"
    # "hum nahi de sakte ..."
    r"|\b(?:nahi|nahin|nhi) (?:de|kar)\w* sak\w*"
    r"|(?:नहीं|नही) (?:दे|कर) सक\S*"
    r") $"
)
_FILLER = (
    r"(?:(?:ka|ki|ke|ko|vaada|wada|waada|promise|hum|ham|yahan|abhi|bhi|koi|de|dena|dene|par"
    r"|का|की|के|को|वादा|हम|यहाँ|अभी|भी|कोई|दे|देना|देने|पर"
    r"|வழங்க|தர|தருவது|தருவதாக|தருவதாகவோ|கொடுக்க|அளிக்க|எங்களால்|உறுதியளிக்க|எதுவும்|இப்போது"
    r"|thara|tara|kudukka|kodukka) )*"
)
_DECLINED_AFTER = re.compile(
    r"^ (?:"
    r"(?:is|are|was) (?:not|never) (?:possible|available|allowed|offered|given|provided)"
    r"|(?:cannot|can ?not|can't|will not|won't) be (?:given|offered|promised|provided|arranged)"
    rf"|{_FILLER}(?:"
    r"(?:possible |available |allowed )?(?:nahi|nahin|nhi) (?:de|di|kar|mil|hai|ho)\w*"
    r"|(?:possible|available|allowed) (?:nahi|nahin|nhi)"
    r"|(?:संभव |उपलब्ध )?(?:नहीं|नही) (?:दे|दी|कर|मिल|है|हो)\S*"
    r"|(?:முடியாது|இயலாது|இல்லை|கிடையாது|மாட்டோம்)"
    r"|(?:mudiyathu|mudiyadhu|illa|illai|kidaiyathu)"
    r"))"
)
# "Why can't we give a discount?" is an offer, not a refusal.
_RHETORICAL = re.compile(r"\b(?:why|kyun|kyu|kyon)\b|क्यों|ஏன்")
_CLAUSE_END = re.compile(r"[.!?;:\n।,]")


def find_promises(text: str) -> list[str]:
    """Return the promising words in `text`, in order. An empty list means it is safe."""
    found: list[str] = []

    def mark(match: re.Match[str]) -> str:
        found.append(match.group())
        return f"{_MARK}{len(found) - 1}{_MARK}"

    marked = _TERM.sub(mark, _plain(text))
    declined: set[int] = set()
    # "discounts, refunds or cashback" is turned down as one thing.
    groups = {n: {n} for n in range(len(found))}
    while joined := _LIST.search(marked):
        first, second = int(joined[1]), int(joined[2])
        groups[first] |= groups[second]
        marked = f"{marked[: joined.start()]}{_MARK}{first}{_MARK}{marked[joined.end() :]}"
    for term in re.finditer(rf"{_MARK}(\d+){_MARK}", marked):
        before = _CLAUSE_END.split(marked[: term.start()])[-1]
        after = _CLAUSE_END.split(marked[term.end() :])[0]
        if _RHETORICAL.search(before + after):
            continue
        if _DECLINED_BEFORE.search(before) or _DECLINED_AFTER.search(after):
            declined |= groups[int(term[1])]
    return [word for n, word in enumerate(found) if n not in declined]


def _plain(text: str) -> str:
    """Remove differences that a reader cannot see or does not notice."""
    text = unicodedata.normalize("NFKC", text).casefold().replace("’", "'")
    # Invisible characters, and the dot that many people leave out: रिफ़ंड, रिफंड.
    kept = (c for c in text if unicodedata.category(c) != "Cf" and c != "\u093c")
    return re.sub(r"[^\S\n]+", " ", "".join(kept))
