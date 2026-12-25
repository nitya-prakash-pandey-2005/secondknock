"""A person of our team acts for the customer: what is allowed, and what follows from it.

They have talked to the customer, or they correct a mistake, so nobody is asked for a yes in the
chat. All the rest is as strict as for the bot: the same writes, the same calendar, the same
states, and nothing is called done before the courier has confirmed it.

What a brand allows is not checked. That limits the bot, and what the bot may not do comes to a
person exactly for this.
"""

from dataclasses import replace
from datetime import date, datetime, timedelta
from enum import StrEnum

from secondknock.clock import IST
from secondknock.contracts import (
    AddressDraft,
    ConversationState,
    Decision,
    DecisionContext,
    Lifecycle,
    Pending,
    PincodeStatus,
    Slot,
    StaffBasis,
    TemplateRef,
    WriteIntent,
    WriteOp,
)
from secondknock.decisions.decide import _STOP, _done
from secondknock.decisions.plan import nearest_day
from secondknock.decisions.state import (
    IN_FLIGHT,
    HandoverReason,
    address_payload,
    is_long_enough,
    is_pincode,
    record,
    settled,
)
from secondknock.understanding.dates import LAST_DAY_AHEAD

# The courier stores this text, so it is ours and never typed. It must be true for the basis.
_ASKED_FOR_RETURN = "Customer does not want the parcel"
RETURN_REASONS = {
    StaffBasis.ASKED_BY_PHONE: _ASKED_FOR_RETURN,
    StaffBasis.ASKED_IN_CHAT: _ASKED_FOR_RETURN,
    StaffBasis.OUR_MISTAKE: "Return confirmed by the support team",
    StaffBasis.BRAND_DECIDED: "The seller asked for the parcel back",
}
_SLOTS = tuple(Slot)
_DAYS_SHOWN = range(LAST_DAY_AHEAD + 1)


class NotPossible(StrEnum):
    """Why an action is refused before the courier hears of it."""

    DAY_CLOSED = "day_closed"
    DAY_PAST = "day_past"
    DAY_TOO_FAR = "day_too_far"
    SLOT_BEGUN = "slot_begun"
    BAD_ADDRESS = "bad_address"
    BAD_PINCODE = "bad_pincode"
    PINCODE_NOT_SERVED = "pincode_not_served"
    # The courier would book a parcel that is on its way back.
    RETURNING = "returning"
    ALREADY_DONE = "already_done"
    OPTED_OUT = "opted_out"


def possible_slots(now: datetime) -> dict[date, tuple[Slot, ...]]:
    """Today and the days that the courier accepts, each with the slots that can be booked. A day
    without one is closed, or over."""
    today = now.astimezone(IST).date()
    days = [today + timedelta(days=ahead) for ahead in _DAYS_SHOWN]
    return {day: tuple(s for s in _SLOTS if _day_problem(day, s, now) is None) for day in days}


def return_write(basis: StaffBasis) -> WriteIntent:
    return WriteIntent(WriteOp.RTO, {"reason": RETURN_REASONS[basis]})


def address_write(address: AddressDraft) -> WriteIntent:
    return WriteIntent(WriteOp.ADDRESS, address_payload(address))


def act(
    state: ConversationState, write: WriteIntent, ctx: DecisionContext, courier_has: AddressDraft
) -> Decision | NotPossible:
    """What the person has decided, as the same kind of decision that a yes of the customer makes.

    `courier_has` is the address of the parcel now. `ctx.pincode` is about the new one.
    """
    if state.lifecycle is Lifecycle.OPTED_OUT:
        return NotPossible.OPTED_OUT
    if write.op is WriteOp.OPT_OUT:
        return _stop(state)
    if state.facts.cancel:
        return NotPossible.ALREADY_DONE if write.op is WriteOp.RTO else NotPossible.RETURNING
    if problem := _problem(state, write, ctx, courier_has):
        return problem
    writing = replace(
        state, lifecycle=Lifecycle.WRITING, pending=Pending((write,)), not_understood=0
    )
    # Without a question at the end: the person is still there, and asks it.
    return Decision(
        replace(writing, needs_slot=settled(writing).needs_slot),
        writes=(write,),
        on_settled=_news(write, courier_has),
    )


def _news(write: WriteIntent, courier_has: AddressDraft) -> tuple[TemplateRef, ...]:
    """What the customer reads. Of an address only the parts that are new: they never wrote the
    other ones here, and the chat does not repeat the courier's record."""
    if write.op is not WriteOp.ADDRESS:
        return (_done(write),)
    old = address_payload(courier_has)
    new = {name: part for name, part in write.payload.items() if part != old.get(name)}
    if not new:
        return ()
    return (_done(write if new == write.payload else replace(write, said=new)),)


def _stop(state: ConversationState) -> Decision:
    """The customer is told nothing, not even goodbye: they said it to a person, and want no
    more messages. Writes that are with the courier already still end."""
    pending = state.pending if state.lifecycle in IN_FLIGHT else None
    stopped = replace(state, lifecycle=Lifecycle.OPTED_OUT, pending=pending, needs_slot=False)
    return Decision(stopped, writes=(_STOP,))


def _problem(
    state: ConversationState, write: WriteIntent, ctx: DecisionContext, courier_has: AddressDraft
) -> NotPossible | None:
    match write.op:
        case WriteOp.REATTEMPT:
            day, slot = date.fromisoformat(write.payload["date"]), Slot(write.payload["slot"])
            if problem := _day_problem(day, slot, ctx.now):
                return problem
        case WriteOp.ADDRESS:
            if problem := _address_problem(write, ctx.pincode):
                return problem
            if write == address_write(courier_has):
                return NotPossible.ALREADY_DONE
        case WriteOp.PREPAID:
            if (ctx.payment_mode or "").upper().startswith("PREPAID"):
                return NotPossible.ALREADY_DONE
    # A second write of the same thing would tell the customer the same news twice.
    is_known = record(state, (write,)).facts == state.facts
    return NotPossible.ALREADY_DONE if is_known else None


def _day_problem(day: date, slot: Slot, now: datetime) -> NotPossible | None:
    """The calendar of the bot. It offers another day. A person has to choose one."""
    match nearest_day(day, slot, now).changed_because:
        case "sunday":
            return NotPossible.DAY_CLOSED
        case "too_far":
            return NotPossible.DAY_TOO_FAR
        case "past":
            is_today = day == now.astimezone(IST).date()
            return NotPossible.SLOT_BEGUN if is_today else NotPossible.DAY_PAST
    return None


def _address_problem(write: WriteIntent, check: PincodeStatus) -> NotPossible | None:
    if not is_long_enough(write.payload.get("line1", "")):
        return NotPossible.BAD_ADDRESS
    if check is PincodeStatus.BAD_FORMAT or not is_pincode(write.payload.get("pincode", "")):
        return NotPossible.BAD_PINCODE
    return NotPossible.PINCODE_NOT_SERVED if check is PincodeStatus.NOT_SERVED else None


# --- the courier has answered ---------------------------------------------------------


def before_refusal(state: ConversationState) -> ConversationState:
    """The bot must not ask the customer about something that they never said here."""
    if state.lifecycle is not Lifecycle.WRITING:
        return state
    return replace(state, lifecycle=Lifecycle.HANDED_OVER)


def after_answer(
    decision: Decision, before: ConversationState, *, is_done: bool, is_held: bool
) -> Decision:
    """`decision` is what would follow from a yes of the customer. Here the customer hears only
    what is done, and the person sees all the rest on the desk."""
    if is_done:
        # Only what customers change themselves is limited.
        same_count = replace(decision.state, reschedules=before.reschedules)
        return replace(decision, state=same_count)
    refused = decision.handover_reason == HandoverReason.COURIER_REFUSED
    if is_held and refused:
        # The person who did it is looking at the answer. Nobody else has to.
        decision = replace(decision, handover_reason=None)
    return replace(decision, replies=())
