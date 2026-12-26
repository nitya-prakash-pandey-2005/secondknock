"""Which language and script the customer writes in."""

from collections import Counter

from secondknock.contracts import Language
from secondknock.understanding.words import ENGLISH, HINDI, TAMIL, fold, split_words, word_set

# English words that Hindi and Tamil speakers use every day. Alone they prove nothing.
_BORROWED = word_set(
    """ok okay okey okie oke k kk yes yeah yep ya no stop please plz pls sorry thanks thank thx
    hello hi hey sir madam bro cancel cancle delivery deliver order orders parcel parcels
    package product item address adress location phone call message msg sms whatsapp mail
    online upi gpay googlepay phonepe paytm qr card debit credit link cash cod payment pay
    discount refund cashback coupon return home house number time change free busy late
    ready driver boy agent man courier problem wait done confirm confirmed sure right good
    great perfect fine possible offer percent price rate match movie song cricket a u me the
    to is in on by dear one book reject stp stopp unsubscribe slot slotmorning slotafternoon
    slotevening prepaid video idiot stupid useless anna or off rupees rupee rs issue"""
)
# Written the same in Hinglish and in English or Roman Tamil.
_SHARED = word_set("he are bar band tab to me the main do hi is us par log na en than")
# English, although the tables use them as the name of a meaning.
_ENGLISH_ONLY = word_set("tell forget")
# Hindi, although the table of words keeps them beside the English word that they mean.
_HINGLISH = word_set(
    "lunga lungi loonga lenge lena lelo lijiye lijiyega insaan insan acha accha achha"
)
_ENOUGH_BORROWED = 3


def detect_language(text: str) -> Language | None:
    """Return the language, or None if the text could come from any customer."""
    words = split_words(fold(text))
    tamil = sum(_in_block(word, "\u0b80", "\u0bff") for word in words)
    hindi = sum(_in_block(word, "\u0900", "\u097f") for word in words)
    if tamil or hindi:
        # Latin words next to these scripts are mostly address parts or brand names.
        return Language.TA if tamil >= hindi else Language.HI

    votes: Counter[Language] = Counter()
    borrowed = 0
    for word in words:
        if word in _BORROWED:
            borrowed += 1
        elif word in _SHARED:
            continue
        elif word in _ENGLISH_ONLY:
            votes[Language.EN] += 1
        elif word in _HINGLISH or _knows(HINDI, word):
            # One Hindi word among English ones already means Hinglish.
            votes[Language.HINGLISH] += 2
        elif _knows(TAMIL, word):
            votes[Language.TA] += 2
        elif word in ENGLISH and word.isascii():
            votes[Language.EN] += 1
    if votes:
        # On a tie, the mixed languages win: they contain English words, not the reverse.
        order = (Language.HINGLISH, Language.TA, Language.EN)
        return max(order, key=lambda language: votes[language])
    return Language.EN if borrowed >= _ENOUGH_BORROWED else None


def _in_block(word: str, first: str, last: str) -> bool:
    return any(first <= char <= last for char in word)


def _knows(table: dict[str, str], word: str) -> bool:
    return word in table or any(f"{word[:n]}*" in table for n in range(4, len(word) + 1))
