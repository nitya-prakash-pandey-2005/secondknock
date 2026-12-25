"""Small questions about a conversation, and the changes that a courier answer makes.

Three places hold what we know, and each has one meaning:

- `pending`: complete actions the customer wants and the courier has not confirmed.
- `facts`: what the courier has confirmed, plus details that are still incomplete, such as
  a day without a slot or an address without a pincode.
- `lifecycle`: whether the customer has been asked to confirm. Only in
  AWAITING_CONFIRMATION can a "yes" start a write.
"""

import re
from collections.abc import Iterable, Mapping
from dataclasses import replace
from datetime import date
from enum import StrEnum
from itertools import pairwise

from secondknock.contracts import (
    AddressDraft,
    ConversationState,
    Facts,
    Lifecycle,
    Pending,
    Reason,
    Slot,
    WriteIntent,
    WriteOp,
)

# The order in which writes of one decision go to the courier. Opt-out is last, because
# after it the courier refuses everything else.
WRITE_ORDER = (
    WriteOp.ADDRESS,
    WriteOp.PREPAID,
    WriteOp.REATTEMPT,
    WriteOp.RTO,
    WriteOp.OPT_OUT,
)
# The courier refuses a shorter first line: "B-17" fails and "B-17A" passes.
SHORTEST_LINE1 = 5
# In these states `pending` is with the courier. In the others it is only a wish.
IN_FLIGHT = (Lifecycle.WRITING, Lifecycle.HANDED_OVER, Lifecycle.OPTED_OUT)


class HandoverReason(StrEnum):
    """Why a person has to look at the conversation. Shown in the console."""

    ASKED_FOR_HUMAN = "asked_for_human"
    # The courier has recorded a failed delivery, and the customer says otherwise.
    SAYS_THEY_HAVE_IT = "says_they_have_it"
    SAYS_THEY_PAID = "says_they_paid"
    WRONG_NUMBER = "wrong_number"
    NEEDS_HELP = "needs_help"
    NO_REPLY = "no_reply"
    FIX_SAVED_NO_SLOT = "fix_saved_no_slot"
    PINCODE_FAILURES = "pincode_failures"
    TOO_MANY_CHANGES = "too_many_changes"
    CHANGED_MIND_AFTER_RETURN = "changed_mind_after_return"
    ACTION_NOT_ALLOWED = "action_not_allowed"
    COURIER_REFUSED = "courier_refused"
    COURIER_SAYS_OPTED_OUT = "courier_says_opted_out"
    COURIER_UNCLEAR = "courier_unclear"
    NOT_UNDERSTOOD = "not_understood"
    # "Don't book it" came when the courier was already doing it.
    WITHDRAWN_TOO_LATE = "withdrawn_too_late"


# --- questions ------------------------------------------------------------------------


def is_booked(state: ConversationState) -> bool:
    """`facts` holds a day and a slot together only after the courier confirmed them."""
    return _has_time(state.facts)


def pending_ops(state: ConversationState) -> frozenset[WriteOp]:
    return frozenset(write.op for write in state.pending.writes) if state.pending else frozenset()


def wanted_writes(state: ConversationState) -> dict[WriteOp, WriteIntent]:
    """Pending actions that a new message adds to. A return is replaced, never added to."""
    writes = state.pending.writes if state.pending else ()
    return {write.op: write for write in writes if write.op is not WriteOp.RTO}


def known_address(state: ConversationState) -> AddressDraft:
    """The latest address, so that a correction can change one part of it."""
    write = wanted_writes(state).get(WriteOp.ADDRESS)
    return AddressDraft(**write.payload) if write else state.facts.address


def known_time(state: ConversationState) -> tuple[date | None, Slot | None]:
    write = wanted_writes(state).get(WriteOp.REATTEMPT)
    if write:
        return date.fromisoformat(write.payload["date"]), Slot(write.payload["slot"])
    return state.facts.on_date, state.facts.slot


def expects_address(state: ConversationState) -> bool:
    """True if the next message may be an address, which must never go to the LLM."""
    if WriteOp.ADDRESS in pending_ops(state):
        return True
    address = state.facts.address
    if address == AddressDraft():
        return state.reason is Reason.ADDRESS
    return not is_complete(address)


# --- addresses ------------------------------------------------------------------------


def is_pincode(text: str) -> bool:
    return re.fullmatch(r"[0-9]{6}", text) is not None


def is_long_enough(line1: str) -> bool:
    return len(line1) >= SHORTEST_LINE1


def is_complete(address: AddressDraft) -> bool:
    """The courier needs a street line and a pincode. A landmark is a bonus."""
    return bool(address.line1 and is_long_enough(address.line1) and address.pincode)


def typed_address(state: ConversationState) -> AddressDraft:
    """What the customer gave us of a new address, without the parts from the courier's record."""
    write = wanted_writes(state).get(WriteOp.ADDRESS)
    if write is None:
        return state.facts.address
    return AddressDraft(**(write.payload if write.said is None else write.said))


def complete_with(
    courier: AddressDraft, typed: AddressDraft, *, adds_to_the_street: bool
) -> AddressDraft:
    """The courier's address with the parts that the customer has corrected."""
    if adds_to_the_street and typed.line1 and courier.line1:
        # "Flat 302, Shanti Heights" belongs in front of the street that the courier has.
        new = typed.line1
        kept = [part.strip() for part in courier.line1.split(",") if not _replaces(new, part)]
        typed = replace(typed, line1=", ".join((new, *kept)))
        courier = replace(courier, line1=None)
    return merge_address(courier, typed)


def _replaces(new: str, old: str) -> bool:
    """ "14 MG Road" takes the place of "12 MG Road", and "Flat 302" of "Flat 12"."""
    if is_only_a_house(old):
        return _house_number(new) is not None
    words, others = _plain_words(new), _plain_words(old)
    names = {w for w in words if len(w) >= _LETTERS_OF_A_NAME and not any(map(str.isdigit, w))}
    # The "MG" of "MG Road" is too short to stand for a name alone.
    same_street = {
        pair for pair in pairwise(words) if pair[1] in _STREET_WORDS and pair[0].isalpha()
    }
    return bool(
        (names - _HOUSE_WORDS - _STREET_WORDS) & set(others) or same_street & set(pairwise(others))
    )


_LETTERS_OF_A_NAME = 4
_STREET_WORDS = frozenset(
    {"road", "street", "lane", "nagar", "colony", "gali", "marg", "cross", "main", "block"}
    | {"sector", "phase", "floor", "near", "east", "west", "north", "south"}
)


def merge_address(known: AddressDraft, new: AddressDraft) -> AddressDraft:
    """Keep what the customer did not correct.

    The landmark matters: a write without one erases the landmark the courier had.
    """
    moved = new.line1 and new.pincode and known.pincode and new.pincode != known.pincode
    if moved and not _repeats(new.line1, known.line1):
        # A different street in a different area. The old landmark would mislead the courier.
        return new
    if new.pincode and known.line1:
        known = replace(known, line1=_without_half_a_pincode(known.line1, new.pincode))
    landmark = known.landmark if _repeats(new.landmark, known.landmark) else new.landmark
    return AddressDraft(
        line1=_merge_line(known, new.line1),
        landmark=landmark or known.landmark,
        pincode=new.pincode or known.pincode,
    )


def _without_half_a_pincode(line1: str, pincode: str) -> str:
    """ "Rose Villa, Church Street, 5600" and then "560038": the 5600 was not a house."""
    street, _, last = line1.rpartition(",")
    is_half = len(last.strip()) >= _HALF_A_PINCODE and pincode.startswith(last.strip())
    return street if is_half and is_long_enough(street) else line1


_HALF_A_PINCODE = 4
_A_FLOOR = re.compile(r"(?i)\b(?:floor|manzil|maadi)\b|मंज़?िल|மாடி")
_NUMBER = re.compile(r"\d[\w/-]*|\b\w-\d[\w/-]*")
# "4th Cross" and "Gali no 3" name a street. "Flat 5" and "46-A" name a house.
_STREET_NUMBER = re.compile(
    r"(?i)\d+(?:st|nd|rd|th|वीं|வது)\b|(?:gali|street|lane|road|cross|sector|phase|block|main|ward"
    r"|गली|सेक्टर|ब्लॉक|वार्ड|தெரு|பிளாக்)\W*(?:no|number|num|नंबर|எண்)?\W*\d+"
)
_WORDS_OF_A_FLOOR = 4
_ONLY_THE_HOUSE = """flat house no number num door plot room h makan makaan ghar is it the
फ्लैट मकान घर नंबर प्लॉट வீடு வீட்டு கதவு எண் பிளாட் நம்பர்"""
_HOUSE_WORDS = frozenset(_ONLY_THE_HOUSE.split())


def _merge_line(known: AddressDraft, new: str | None) -> str | None:
    """People send an address in pieces, and correct one part of it later."""
    old = known.line1
    if not new or not old:
        return new or old
    if _repeats(new, old):
        return old
    if _repeats(old, new):
        return new
    if _A_FLOOR.search(new) and len(new.split()) < _WORDS_OF_A_FLOOR:
        return f"{old}, {new}"
    if not is_long_enough(old):
        # We asked for the street that belongs to "B-17", so keep the "B-17".
        return f"{old}, {new}"
    house, old_house = _house_number(new), _house_number(old)
    if house and old_house:
        rest = {word for word in _plain_words(new) if house.casefold() not in word}
        # "It is flat 46-A, not 44-A": the street stays.
        only_the_house = rest <= _HOUSE_WORDS | set(_plain_words(old))
        return old.replace(old_house, house, 1) if only_the_house else new
    # Without a pincode the address is still being typed, one message after the other.
    return new if known.pincode else f"{old}, {new}"


def is_only_a_house(line1: str | None) -> bool:
    """ "Flat 302" and "46-A" need a street."""
    house = _house_number(line1 or "")
    if house is None or line1 is None:
        return False
    rest = {word for word in _plain_words(line1) if house.casefold() not in word}
    return rest <= _HOUSE_WORDS


def _house_number(line: str) -> str | None:
    found = _NUMBER.search(_STREET_NUMBER.sub(lambda match: " " * len(match[0]), line))
    return found[0] if found else None


def _repeats(part: str | None, whole: str | None) -> bool:
    """True if every word of `part` is in `whole`, in the same order."""
    said, known = _plain_words(part), _plain_words(whole)
    return bool(said) and any(
        known[i : i + len(said)] == said for i in range(len(known) - len(said) + 1)
    )


def _plain_words(text: str | None) -> list[str]:
    return re.sub(r"[\s,.]+", " ", text or "").casefold().split()


def address_payload(address: AddressDraft) -> Mapping[str, str]:
    parts = {"line1": address.line1, "landmark": address.landmark, "pincode": address.pincode}
    return {name: value for name, value in parts.items() if value}


# --- after the courier answers --------------------------------------------------------


def record(state: ConversationState, writes: Iterable[WriteIntent]) -> ConversationState:
    """Note actions that the courier has confirmed."""
    facts, reschedules, needs_slot = state.facts, state.reschedules, state.needs_slot
    for write in writes:
        match write.op:
            case WriteOp.ADDRESS:
                address = AddressDraft(**write.payload)
                facts = replace(facts, address=address, another_place=False)
                needs_slot = not _has_time(facts)
            case WriteOp.PREPAID:
                facts = replace(facts, prepaid=True)
                needs_slot = not _has_time(facts)
            case WriteOp.REATTEMPT:
                day, slot = date.fromisoformat(write.payload["date"]), Slot(write.payload["slot"])
                # The first booking is not a change, and neither is the same one again.
                reschedules += _has_time(facts) and (facts.on_date, facts.slot) != (day, slot)
                facts = replace(facts, on_date=day, slot=slot)
                needs_slot = False
            case WriteOp.RTO:
                facts = replace(facts, cancel=True)
                needs_slot = False
            case WriteOp.OPT_OUT:
                needs_slot = False
    return replace(state, facts=facts, reschedules=reschedules, needs_slot=needs_slot)


def _has_time(facts: Facts) -> bool:
    return facts.on_date is not None and facts.slot is not None


def forget(state: ConversationState, ops: Iterable[WriteOp]) -> ConversationState:
    """Take back what `record` noted too early.

    While we write, a new wish builds on the old one as if it were done. If the courier then
    does not do it, we no longer know, and must not tell the customer that we do.
    """
    facts = state.facts
    for op in ops:
        match op:
            case WriteOp.ADDRESS:
                facts = replace(facts, address=AddressDraft())
            case WriteOp.PREPAID:
                facts = replace(facts, prepaid=False)
            case WriteOp.REATTEMPT:
                facts = replace(facts, on_date=None, slot=None)
            case WriteOp.RTO:
                facts = replace(facts, cancel=False)
            case WriteOp.OPT_OUT:
                pass  # our own block holds without the courier
    return replace(state, facts=facts)


def settled(state: ConversationState) -> ConversationState:
    """Call this once the courier has confirmed every write of a decision."""
    if state.lifecycle not in IN_FLIGHT:
        # The customer has already moved on, so `pending` is a newer wish.
        return state
    if state.pending:
        state = replace(record(state, state.pending.writes), pending=None)
    if state.lifecycle is Lifecycle.WRITING:
        after = Lifecycle.AWAITING_CUSTOMER if state.needs_slot else Lifecycle.DONE
        state = replace(state, lifecycle=after)
    return state


def returned_to_bot(state: ConversationState, *, with_courier: bool) -> ConversationState:
    """A person gives the conversation back. Proposals from before are void, because the
    customer and the person may have agreed on something else."""
    state = replace(state, not_understood=0, pincode_failures=0)
    if state.lifecycle in (Lifecycle.DONE, Lifecycle.CLOSED, Lifecycle.OPTED_OUT):
        return state
    if with_courier:
        return replace(state, lifecycle=Lifecycle.WRITING)
    return replace(state, lifecycle=Lifecycle.AWAITING_CUSTOMER, pending=None)


def in_order(writes: Mapping[WriteOp, WriteIntent]) -> tuple[WriteIntent, ...]:
    return tuple(writes[op] for op in WRITE_ORDER if op in writes)


def as_pending(writes: tuple[WriteIntent, ...]) -> Pending | None:
    return Pending(writes) if writes else None
