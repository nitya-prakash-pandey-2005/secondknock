"""Work out which courier actions a message asks for, and which detail is still missing.

Nothing is decided here. `decide.py` chooses what to do with the plan.
"""

from dataclasses import dataclass, replace
from datetime import date, datetime

from secondknock.clock import IST
from secondknock.contracts import (
    AddressDraft,
    ConversationState,
    DayWord,
    DecisionContext,
    Intent,
    PincodeStatus,
    Reason,
    Slot,
    TemplateRef,
    Understanding,
    WriteIntent,
    WriteOp,
)
from secondknock.decisions.state import (
    address_payload,
    in_order,
    is_booked,
    is_complete,
    is_long_enough,
    is_pincode,
    known_address,
    known_time,
    merge_address,
    wanted_writes,
)
from secondknock.understanding.dates import DateOffer, resolve

_DAYS = (DayWord.TODAY, DayWord.TOMORROW, DayWord.DAY_AFTER, DayWord.THREE_DAYS)


@dataclass(frozen=True, slots=True)
class Plan:
    """What would be written if we take the customer at their word."""

    # The conversation with incomplete details and pincode failures noted.
    state: ConversationState
    # Complete actions, in the order the courier needs.
    writes: tuple[WriteIntent, ...]
    # Why the offered day is not the one that was asked for.
    notes: tuple[TemplateRef, ...]
    # The address detail we need before anything can be confirmed.
    question: TemplateRef | None


def make_plan(state: ConversationState, u: Understanding, ctx: DecisionContext) -> Plan:
    writes = wanted_writes(state)
    if u.address == AddressDraft() and state.reason is Reason.ADDRESS:
        # They say our address is right, so there is nothing to correct: we need a day.
        state = replace(state, reason=Reason.OTHER)

    state, address, question = _plan_address(state, u, ctx.pincode)
    writes.pop(WriteOp.ADDRESS, None)
    if address:
        writes[WriteOp.ADDRESS] = address

    if Intent.PREPAID in u.intents:
        writes[WriteOp.PREPAID] = WriteIntent(WriteOp.PREPAID, {"mode": "prepaid"})

    state, booking, notes = _plan_time(state, u, ctx.now)
    writes.pop(WriteOp.REATTEMPT, None)
    if booking:
        writes[WriteOp.REATTEMPT] = booking

    allowed = {op: write for op, write in writes.items() if op in ctx.policy.allowed_ops}
    return Plan(state, in_order(allowed), notes, question)


# --- address --------------------------------------------------------------------------


def has_address(u: Understanding) -> bool:
    return u.address is not None and u.address != AddressDraft()


def _plan_address(
    state: ConversationState, u: Understanding, check: PincodeStatus
) -> tuple[ConversationState, WriteIntent | None, TemplateRef | None]:
    address, question = known_address(state), None
    if u.address is not None and has_address(u):
        address = merge_address(address, u.address)
        if u.address.pincode:
            question = _pincode_problem(u.address.pincode, check)
        if question:
            # A refused pincode is forgotten, so it can never be written later.
            address = replace(address, pincode=None)
            state = replace(state, pincode_failures=state.pincode_failures + 1)
    elif Intent.ADDRESS in u.intents:
        # "The address is wrong", without the right one. Only the landmark is kept,
        # because a write without it would erase the one the courier has.
        address = AddressDraft(landmark=address.landmark)
        state = replace(state, reason=Reason.ADDRESS)
        question = TemplateRef("ask_address")

    if is_complete(address):
        # Sending the courier the address it already has would be a needless write.
        same = address == state.facts.address
        write = None if same else WriteIntent(WriteOp.ADDRESS, address_payload(address))
        return state, write, None
    state = replace(state, facts=replace(state.facts, address=address))
    return state, None, question or _missing_part(address)


def _pincode_problem(pincode: str, check: PincodeStatus) -> TemplateRef | None:
    if check is PincodeStatus.BAD_FORMAT or not is_pincode(pincode):
        return TemplateRef("pincode_bad_format", {"pincode": pincode})
    if check is PincodeStatus.NOT_SERVED:
        return TemplateRef("pincode_not_served", {"pincode": pincode})
    # UNCHECKED: the check was unavailable. The courier checks again when we write.
    return None


def _missing_part(address: AddressDraft) -> TemplateRef | None:
    if address == AddressDraft():
        return None
    if not address.line1:
        return TemplateRef("ask_house" if address.pincode else "ask_address")
    if not is_long_enough(address.line1):
        return TemplateRef("ask_street")
    return TemplateRef("ask_pincode")


# --- day and slot ---------------------------------------------------------------------


def has_time(u: Understanding) -> bool:
    return bool(u.day or u.on_date or u.slot)


def _plan_time(
    state: ConversationState, u: Understanding, now: datetime
) -> tuple[ConversationState, WriteIntent | None, tuple[TemplateRef, ...]]:
    if not has_time(u) and WriteOp.REATTEMPT not in wanted_writes(state):
        return state, None, ()

    known_day, known_slot = known_time(state)
    if u.needs_clarification and (u.day or u.on_date) and not is_booked(state):
        # "Tomorrow between 2 and 6" names two slots. The slot from before is not the answer.
        known_slot = None
    slot = u.slot or known_slot
    if u.day and not u.on_date:
        offer = resolve(u.day, slot, now)
    elif day := u.on_date or known_day:
        # A day from an earlier message is checked again: midnight may have passed.
        offer = nearest_day(day, slot, now)
    else:
        return replace(state, facts=replace(state.facts, slot=slot)), None, ()

    notes = (TemplateRef(f"day_{offer.changed_because}"),) if offer.changed_because else ()
    if offer.slot is None:
        facts = replace(state.facts, on_date=offer.date, slot=None)
        return replace(state, facts=facts), None, notes
    if (offer.date, offer.slot) == (state.facts.on_date, state.facts.slot):
        # Already booked for exactly this time. A second write would book it twice.
        return state, None, notes
    return state, booking_write(offer.date, offer.slot), notes


def booking_write(day: date, slot: Slot) -> WriteIntent:
    return WriteIntent(WriteOp.REATTEMPT, {"date": day.isoformat(), "slot": slot.value})


def nearest_day(wanted: date, slot: Slot | None, now: datetime) -> DateOffer:
    """The same rules as `resolve`, for a calendar date instead of a day word."""
    ahead = (wanted - now.astimezone(IST).date()).days
    if ahead < 0:
        return replace(resolve(DayWord.TODAY, slot, now), changed_because="past")
    if ahead >= len(_DAYS):
        return replace(resolve(DayWord.THREE_DAYS, slot, now), changed_because="too_far")
    return resolve(_DAYS[ahead], slot, now)


def other_day(refused: date, slot: Slot, now: datetime) -> DateOffer:
    """The allowed day closest to one the courier refused, and later rather than earlier."""
    offers = [resolve(day, slot, now) for day in _DAYS]
    others = [offer for offer in offers if offer.date != refused]
    return min(others, key=lambda o: (abs(o.date - refused), o.date < refused))
