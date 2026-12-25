"""Work out which courier actions a message asks for, and which detail is still missing.

Nothing is decided here. `decide.py` chooses what to do with the plan.
"""

from dataclasses import dataclass, replace
from datetime import date, datetime

from secondknock.clock import IST
from secondknock.contracts import (
    AddressDraft,
    AddressPart,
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
    as_pending,
    complete_with,
    in_order,
    is_booked,
    is_complete,
    is_long_enough,
    is_only_a_house,
    is_pincode,
    known_time,
    merge_address,
    typed_address,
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

    state, address, question = _plan_address(state, u, ctx)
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
    state: ConversationState, u: Understanding, ctx: DecisionContext
) -> tuple[ConversationState, WriteIntent | None, TemplateRef | None]:
    state = _with_what_they_said(state, u, ctx)
    courier, confirmed = _known_to_the_courier(state, ctx), state.facts.address
    corrects_again = is_complete(confirmed) and confirmed == courier
    address, question = typed_address(state), None
    if corrects_again and WriteOp.ADDRESS not in wanted_writes(state):
        # The courier has what they gave us before, so only what is new counts from here on.
        address = AddressDraft()
    wrong = u.wrong_part if corrects_again else _wrong_part(state, ctx)
    if u.address is not None and has_address(u):
        address = merge_address(address, u.address)
        if u.address.pincode:
            question = _pincode_problem(u.address.pincode, ctx.pincode)
        if question:
            # A refused pincode is forgotten, so it can never be written later.
            address = replace(address, pincode=None)
            state = replace(state, pincode_failures=state.pincode_failures + 1)
    elif Intent.ADDRESS in u.intents:
        # "The address is wrong", without the right one. Only the landmark is kept,
        # because a write without it would erase the one the courier has.
        address = AddressDraft(landmark=address.landmark)
        state = replace(state, reason=Reason.ADDRESS)
        question = _missing(address, wrong, courier)

    # "Flat 302, 400069" has no street, and nobody can deliver to that: the street stays.
    only_the_house = (
        is_complete(courier)
        and is_only_a_house(address.line1)
        and (wrong is AddressPart.HOUSE or address.pincode is not None)
    )
    if is_complete(address) and not only_the_house:
        # Sending the courier the address it already has would be a needless write.
        same = address == state.facts.address
        write = None if same else WriteIntent(WriteOp.ADDRESS, address_payload(address))
        return state, write, None
    keeps_the_rest = (
        corrects_again
        or only_the_house
        or (state.facts.rest_is_right and not state.facts.another_place)
        or _is_what_we_asked(address, wrong)
    )
    if address != AddressDraft() and question is None and is_complete(courier) and keeps_the_rest:
        whole = complete_with(courier, address, adds_to_the_street=not corrects_again)
        if whole == courier:
            # They repeat what the courier has, so there is nothing to correct: we need a day.
            return replace(state, reason=Reason.OTHER), None, None
        said = address_payload(address)
        return state, WriteIntent(WriteOp.ADDRESS, address_payload(whole), said), None
    if corrects_again:
        return state, None, question
    state = replace(state, facts=replace(state.facts, address=address))
    if question is None and address != AddressDraft():
        question = _missing(address, wrong, courier)
    return state, None, question


def _with_what_they_said(
    state: ConversationState, u: Understanding, ctx: DecisionContext
) -> ConversationState:
    if u.another_place:
        # What they gave us for the old place goes with it.
        rest = {op: write for op, write in wanted_writes(state).items() if op != WriteOp.ADDRESS}
        facts = replace(state.facts, address=AddressDraft(), another_place=True)
        state = replace(state, facts=facts, pending=as_pending(in_order(rest)))
    part = u.wrong_part
    if u.has_no_landmark and _wrong_part(state, ctx) is AddressPart.LANDMARK:
        # The house number is the next best help to find them.
        part = AddressPart.HOUSE
    said = replace(
        state.facts,
        wrong_part=part or state.facts.wrong_part,
        rest_is_right=u.rest_is_right or state.facts.rest_is_right,
    )
    return replace(state, facts=said)


def _known_to_the_courier(state: ConversationState, ctx: DecisionContext) -> AddressDraft:
    return AddressDraft() if state.facts.another_place else ctx.courier_address


def _wrong_part(state: ConversationState, ctx: DecisionContext) -> AddressPart | None:
    if state.facts.another_place:
        return None
    return state.facts.wrong_part or ctx.wrong_part


def _is_what_we_asked(address: AddressDraft, wrong: AddressPart | None) -> bool:
    """The courier said which part is wrong, and here it is."""
    if wrong is AddressPart.HOUSE:
        return address.line1 is not None
    # Another street may be a whole new address, so then we ask for all of it.
    same_street = address.line1 is None or is_only_a_house(address.line1)
    return same_street and bool(
        (wrong is AddressPart.LANDMARK and address.landmark)
        or (wrong is AddressPart.PINCODE and address.pincode)
    )


def ask_for_address(state: ConversationState, ctx: DecisionContext) -> TemplateRef:
    courier = _known_to_the_courier(state, ctx)
    return _missing(state.facts.address, _wrong_part(state, ctx), courier)


def _missing(
    address: AddressDraft, wrong: AddressPart | None, courier: AddressDraft
) -> TemplateRef:
    """Ask only for the wrong part, unless they are sending a new address."""
    if wrong and address.line1 is None and is_complete(courier):
        return TemplateRef(f"ask_only_{wrong}")
    if not address.line1:
        return TemplateRef("ask_house" if address.pincode else "ask_address")
    if not is_long_enough(address.line1):
        return TemplateRef("ask_street")
    return TemplateRef("ask_pincode")


def _pincode_problem(pincode: str, check: PincodeStatus) -> TemplateRef | None:
    if check is PincodeStatus.BAD_FORMAT or not is_pincode(pincode):
        return TemplateRef("pincode_bad_format", {"pincode": pincode})
    if check is PincodeStatus.NOT_SERVED:
        return TemplateRef("pincode_not_served", {"pincode": pincode})
    # UNCHECKED: the check was unavailable. The courier checks again when we write.
    return None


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
