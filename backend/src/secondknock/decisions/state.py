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


def merge_address(known: AddressDraft, new: AddressDraft) -> AddressDraft:
    """Keep what the customer did not correct.

    The landmark matters: a write without one erases the landmark the courier had.
    """
    moved = new.line1 and new.pincode and known.pincode and new.pincode != known.pincode
    if moved and not _same_text(new.line1, known.line1):
        # A different street in a different area. The old landmark would mislead the courier.
        return new
    line1 = new.line1 or known.line1
    house = known.line1 if known.line1 and not is_long_enough(known.line1) else None
    if house and new.line1 and house.casefold() not in new.line1.casefold():
        # We asked for the street that belongs to "B-17", so keep the "B-17".
        line1 = f"{house}, {new.line1}"
    return AddressDraft(
        line1=line1,
        landmark=new.landmark or known.landmark,
        pincode=new.pincode or known.pincode,
    )


def _same_text(one: str | None, other: str | None) -> bool:
    return (one or "").casefold().split() == (other or "").casefold().split()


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
                facts = replace(facts, address=AddressDraft(**write.payload))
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
