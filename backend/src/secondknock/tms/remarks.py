"""A name for what the courier noted at the door.

The remark itself is free text from outside. It may name a person or hold a phone number, so we
keep and show only one of these names. Text that fits none of them is left out, not guessed.
"""

import re
from enum import StrEnum

from secondknock.contracts import AddressPart, Reason


class Remark(StrEnum):
    NOT_ORDERED = "not_ordered"
    REFUSED_AT_DOOR = "refused_at_door"
    WRONG_PINCODE = "wrong_pincode"
    INCOMPLETE_ADDRESS = "incomplete_address"
    PLACE_NOT_FOUND = "place_not_found"
    NO_CASH = "no_cash"
    ASKED_FOR_LATER = "asked_for_later"
    NO_ANSWER = "no_answer"


# The first that fits wins, so the narrow ones come first.
_WORDS = {
    Remark.NOT_ORDERED: r"not order|never order|did ?n.t order",
    Remark.WRONG_PINCODE: r"pin ?code",
    Remark.INCOMPLETE_ADDRESS: r"incomplete|house (?:no|num)|(?:no|missing) (?:house|flat|door)",
    Remark.PLACE_NOT_FOUND: r"landmark|locate|not found|could not find",
    Remark.REFUSED_AT_DOOR: r"refus|reject",
    Remark.NO_CASH: r"\bcash\b|\bcod\b",
    Remark.ASKED_FOR_LATER: r"\blater\b|another day|resched|future",
    Remark.NO_ANSWER: r"no answer|not answer|switched off|(?:not |un)reachable|no response",
}


def name_of_remark(text: str | None) -> Remark | None:
    found = (name for name, words in _WORDS.items() if re.search(words, (text or "").casefold()))
    return next(found, None)


_PARTS = {
    Remark.WRONG_PINCODE: AddressPart.PINCODE,
    Remark.INCOMPLETE_ADDRESS: AddressPart.HOUSE,
    Remark.PLACE_NOT_FOUND: AddressPart.LANDMARK,
}


def wrong_part(reason: Reason, remark: str | None) -> AddressPart | None:
    """The part to ask for. Only if the reason is the address: remark and reason can disagree."""
    return _PARTS.get(Remark(remark)) if remark and reason is Reason.ADDRESS else None
