"""Find wording that promises money: refunds, discounts, free delivery and the like.

The check errs on the safe side. Naming such a thing counts as a promise unless the words
right beside it clearly turn it down, as in "we cannot give a discount". A "no" elsewhere
in the message does not count, because "no problem, you get a refund" is a promise. The
cost is an occasional false alarm, which a member of staff clears by rephrasing.

"We will not charge you" is a promise that is made of a "no". So those phrases are looked for
as a whole, and nothing turns them down.
"""

import re
import unicodedata

# One more word may stand in between, such as "bilkul" or "உங்களுக்கு". Never a comma.
_WORD = r"(?: [^\s,.!?;:।]+)"
_FEE = (
    r"(?:(?:delivery|shipping|courier|cod|extra|additional|service|handling) )*(?:charges?|fees?)"
)
# A telephone is charged too.
_NO_PHONE = r"(?<!phone )(?<!mobile )(?<!battery )(?<!फोन )(?<!मोबाइल )(?<!போன் )"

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
    r"free (?:(?:next|second|doorstep|express|re) ?-?)?"
    r"(?:delivery|redelivery|replacement|returns?)",
    r"(?:delivery|shipping|redelivery|this|that|it|everything)(?:'s| is| are| will be| would be)"
    r"(?: (?:absolutely|completely|totally|fully|all))? free"
    r"(?! (?:at|from|after|before|on|in|to)\b)",
    r"(?:absolutely|completely|totally) free",
    r"complimentary",
    r"(?:remove|cancel|drop|skip|reduce|lower|cut|cover|bear|absorb)"
    rf"(?: the| your| any| all)* {_FEE}",
    r"(?:reduce|lower|cut|bring down)(?: the| your)* (?:price|amount|bill|cost)",
    r"(?:cover|bear|absorb)(?: the| your| all| any)* costs?",
    r"(?:amount|payment)(?: will be| is| gets)? (?:returned|credited)",
    r"half (?:the )?price",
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
    rf"(?:paise|paisa|rakam|amount){_WORD}{{0,2}} (?:wapas|vapas|waapas|wapis|refund|lauta\w*)",
    rf"(?:charges?|fees?|paise|paisa|bill|amount){_WORD}? (?:maaf|maf|muaf|mafi)",
    rf"(?:charges?|fees?|paise|paisa|bill|amount|daam|rate|price){_WORD}? kam kar\w*",
    r"(?:ye|yeh|bilkul|ekdum)(?: aapke liye)? free",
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
    rf"(?:पैसे|पैसा|रकम|राशि){_WORD}{{0,3}} (?:वापस|लौटा\S*)",
    r"नि(?:ः|:)?शुल्क",
    r"(?:यह|ये|बिल्कुल|एकदम)(?: आपके लिए)? फ्री",
    rf"डिलीवरी{_WORD} फ्री",
    rf"(?:चार्ज|शुल्क|फीस|पैसे|पैसा|रकम|बिल){_WORD}? माफ",
    rf"(?:चार्ज|शुल्क|फीस|पैसे|पैसा|रकम|बिल|दाम|कीमत){_WORD}? कम कर\S*",
    # Tamil, in both scripts. \S* takes the case ending.
    r"தள்ளுபடி\S*",
    r"டிஸ்கவுண்ட்\S*",
    r"(?:ரீ|ரி)ஃ?ப(?:ண்ட்|ன்ட்)\S*",
    r"கேஷ் ?பேக்\S*",
    r"கூப்பன்\S*",
    r"இழப்பீ\S*",
    r"இலவச\S*",
    rf"பண(?:ம்|த்தை|த்தைத்){_WORD}? (?:திரும்ப|திருப்பி)\S*",
    r"சலுகை\S*",
    rf"கட்டண(?:ம்|த்தை|த்தைத்|த்தைக்){_WORD}? (?:ரத்து|நீக்|குறை)\S*",
    r"(?:விலை|தொகை)(?:யை|யைக்)? குறை\S*",
    rf"டெலிவரி{_WORD}? ஃ?ப்ரீ\S*",
    r"thallupadi\w*|tallupadi\w*|ilavasa\w*|salugai\w*",
    r"izhapp?eedu\w*|ilapp?eedu\w*|nashta ?eedu\w*",
    rf"(?:panam|panatha\w*|kaasu|kaasa|kasu){_WORD}? (?:thiru\w*|return|refund)",
    r"free(?: ?ah| ?ya| ?a)? (?:kudu\w*|kodu\w*|thar\w*|pann\w*|anupp\w*)",
]
# Hindi and Tamil vowel signs are not letters to \w, so both ends are checked by hand.
_INDIAN = "[\\u0900-\\u0963\\u0b80-\\u0bff]"
_TERM = re.compile(rf"(?<![^\W_])(?<!{_INDIAN})(?:{'|'.join(_TERMS)})(?![^\W_])(?!{_INDIAN})")

_NOT = r"(?:not|never|won't|don't|can't|cannot|doesn't|didn't|needn't)"
_NAHI = r"(?:nahi|nahin|nhi|nai)"
_NAHI_HINDI = r"(?:नहीं|नही)"
# What we would not take. Each of these is a whole promise.
_NO_CHARGES = [
    # English
    rf"{_NOT}(?: (?:be|going|to|have|ever|even|want))* (?:charge|bill)(?! (?:your|the) phone)",
    rf"{_NOT}(?: (?:be|going|to|have|get|ever))* (?:charged|billed)"
    r"(?= (?:for|any|extra|a|again)\b)",
    r"(?:you|customer|customers)(?: will| are| is)? not (?:be |get )?(?:charged|billed)",
    r"(?:not|aren't|isn't) charging (?:you|for|any|anything|extra)",
    rf"{_NOT}(?: (?:have|need|to|be|going))* pay (?:anything|for|any|extra|delivery|shipping|a)",
    r"no need to pay (?:anything|for|any|extra)",
    rf"(?:no|zero|without)(?: (?:any|more|further|other|hidden))* (?:{_FEE}|cost)",
    r"nothing (?:more |extra |else )?to pay|pay nothing|costs? (?:you )?nothing",
    r"(?:delivery|it|this|that|cost|charge)(?:'s| is| will be) on (?:us|the house)",
    # Hinglish
    rf"{_NO_PHONE}(?:charges?|fees?|shulk|kharcha){_WORD}? {_NAHI} (?:le|lu|lag|ho|hai|den|pad)\w*",
    rf"(?:paise|paisa|pese|rupaye){_WORD}? {_NAHI} (?:lag|le|lun|den[aei])\w*",
    r"bina (?:kisi )?(?:extra |delivery )?(?:charges?|fees?|shulk|paise|paiso)"
    r"(?![^,.!?;:\n]* (?:nahi|nahin|nhi))",
    # Hindi
    rf"{_NO_PHONE}(?:चार्ज|शुल्क|फीस){_WORD}? {_NAHI_HINDI} (?:ले|लू|लग|हो|है|दे|पड)\S*",
    rf"(?:पैसे|पैसा|रुपये){_WORD}? {_NAHI_HINDI} (?:लग|ले|लू|देन)\S*",
    r"बिना (?:किसी )?(?:अतिरिक्त |एक्स्ट्रा |डिलीवरी )?(?:चार्ज|शुल्क|फीस|पैसे|पैसों)"
    r"(?![^,.!?;:\n।]* (?:नहीं|नही))",
    # Tamil, in both scripts
    rf"(?:கட்டண|சார்ஜ்)\S*{_WORD}? (?:இல்லை|இல்லாமல்|கிடையாது|வேண்டாம்|மாட்டோம்|தேவையில்லை)",
    rf"பண(?:ம்|த்தை){_WORD}? (?:வேண்டாம்|தேவையில்லை|வாங்க மாட்டோம்|கேட்க மாட்டோம்)",
    rf"{_NO_PHONE}(?:kattanam|charges?|fees?|selavu){_WORD}?"
    r" (?:illa\w*|kidai?[yj]a\w*|vend\w*|venam|maat+om|mat+om)",
    rf"(?:panam|kaasu|kasu){_WORD}? (?:vend\w*|venam|thevai ?illa\w*|vaa?nga ?maa?t+om)",
]
_NO_CHARGE = re.compile(
    rf"(?<![^\W_])(?<!{_INDIAN})(?:{'|'.join(_NO_CHARGES)})(?![^\W_])(?!{_INDIAN})"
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
    rf"(?: (?:be|able|to|allowed|going|currently))*(?: {_GIVE}(?: (?:or|and) {_GIVE})*"
    r"(?: (?:you|a|any|the|for|such|kind|of))*)?"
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

    text = _plain(text)
    marked = _TERM.sub(mark, text)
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
    offered = [word for n, word in enumerate(found) if n not in declined]
    return offered + [match.group() for match in _NO_CHARGE.finditer(text)]


def _plain(text: str) -> str:
    """Remove differences that a reader cannot see or does not notice."""
    text = unicodedata.normalize("NFKC", text).casefold().replace("’", "'")
    # Invisible characters, and the dot that many people leave out: रिफ़ंड, रिफंड.
    kept = (c for c in text if unicodedata.category(c) != "Cf" and c != "\u093c")
    return re.sub(r"[^\S\n]+", " ", "".join(kept))
