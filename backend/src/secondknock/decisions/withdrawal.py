"""The customer takes a yes back, or replaces it, while we are still writing it.

A yes is only a yes until the customer says something else. If the write has not left us, it is
dropped. If it may be with the courier, the outbox finds out what happened, and this module says
what that means. Pure functions, like `decide`.

    for good   "don't book it"         tell them how it ended, whichever way that is
    replaced   "make it the morning"   the new question is the answer. Speak about the old wish
                                       only if the courier did it after all
"""

import re
from collections.abc import Collection, Sequence
from dataclasses import dataclass, replace
from datetime import date
from enum import StrEnum
from itertools import pairwise

from secondknock.clock import IST
from secondknock.contracts import (
    AddressDraft,
    BrandPolicy,
    ConversationState,
    Decision,
    DecisionContext,
    Facts,
    Intent,
    Lifecycle,
    Slot,
    TemplateRef,
    Understanding,
    WriteIntent,
    WriteOp,
)
from secondknock.decisions.decide import (
    _ask,
    _ask_next,
    _asked_actions,
    _done,
    _hand_over,
    _note_talk,
    _offer,
    decide,
)
from secondknock.decisions.plan import booking_write, has_time, make_plan
from secondknock.decisions.state import (
    IN_FLIGHT,
    HandoverReason,
    as_pending,
    is_booked,
    is_complete,
    pending_ops,
    record,
)
from secondknock.understanding.words import (
    Sentence,
    fold,
    meanings,
    sentences,
    split_words,
    word_set,
)

type Booking = tuple[date, Slot]

_STOPPED = TemplateRef("request_stopped")
_NOTHING: frozenset[WriteOp] = frozenset()


@dataclass(frozen=True, slots=True)
class Withdrawal:
    """What a message takes back. `ops` can be empty: "I will pay online" replaces no booking."""

    ops: frozenset[WriteOp]
    for_good: bool


# --- reading the message --------------------------------------------------------------

_NOT_BEFORE = word_set("dont mat nahi na")
_NOT_AFTER = word_set("mat nahi na venam")
_VISIT = word_set("bring send come aana dena")
_REFUSAL_IN_ONE_WORD = word_set("nosend nocomeplease notdo")
# "Mat karo" is "don't do it" only if nothing else is named that they could mean.
_NOTHING_ELSE = word_set("dont mat nahi na venam karo bring send order parcel no yes sorry want")
# "Don't send the link", "don't come before 5", "why don't you come".
_ABOUT_SOMETHING_ELSE = word_set(
    "why who kyu kab what if before after until pehle baad link upi cash message call discount"
    " address"
)
_RETURN = word_set("cancel sendback return")
_TIME_LIMIT = word_set("before after until pehle baad")
_SENTENCE = re.compile(r"[^.!?;,\n]+[.!?;,\n]*")


# "Wapas mat bhejo" and "thiruppi anuppadhinga": do not send it back to the shop.
_NOT_BACK = re.compile(
    r"(?<!\S)(?:(?:wapas|vapas|vaapas|waapas|wapis|vapis|वापस|वापिस) (?:mat|na|nahi|मत|न|नहीं)"
    r" (?:bhej|kar|le ja|भेज|कर|ले जा)|(?:thiruppi|thirupi|திருப்பி) (?:anup|அனுப்))"
)


class Refusal(StrEnum):
    VISIT = "visit"  # "don't book it", "mat bhejo"
    RETURN = "return"  # "don't cancel it"
    BOOKING = "booking"  # "cancel the booking". Without a booking it may mean the parcel.


def what_is_refused(text: str) -> Refusal | None:
    """The rules call "don't book it" unknown, because as an answer to a question it is not
    clear enough. But while a booking is being written it can only be meant in one way, and to
    miss it means to send a van to someone who said no. Being too careful costs the customer one
    more message.
    """
    text = _BOOKING.sub("booking", _BOOK.sub("book", text))
    refused = [part for part in _SENTENCE.findall(text) if _refuses_visit(part)]
    if any(not _NOT_BACK.search(fold(part)) for part in refused):
        return Refusal.VISIT
    if refused:
        return Refusal.RETURN
    if any(map(_refuses_return, sentences(text))):
        return Refusal.RETURN
    return Refusal.BOOKING if _cancels_the_booking(text) else None


# The word lists know only the English letters of "book".
_BOOK = re.compile(
    r"(?<![\u0900-\u097f])बुक(?![\u0900-\u097f])"
    r"|(?<![\u0b80-\u0bff])புக்(?![\u0b80-\u0bff])"
)
_BOOKING = re.compile("बुकिंग|புக்கிங்")
_A_BOOKING = r"(?:book|booking|bookin|buking|bukking)"
_TO_CANCEL = r"(?:cancel|cancell|cancle|cancal|cansel|कैंसिल|कैंसल|कैन्सल|रद्द|கேன்சல்|கான்சல்|ரத்து)"
_NOT_WANTED = (
    r"(?:venam|venaam|venda|vendam|vendaam|வேணாம்|வேண்டாம்|வேணா|(?:nahi|nahin|nai|नहीं|नही)"
    r" (?:chahiye|chaiye|chahie|चाहिए|चाहिये))"
)
_CANCELS_BOOKING = re.compile(
    rf"(?<!\S)(?:{_A_BOOKING} (?:\S+ ){{0,2}}(?:{_TO_CANCEL}|{_NOT_WANTED})"
    rf"|{_TO_CANCEL} (?:\S+ ){{0,2}}{_A_BOOKING})(?!\S)"
)
_ABOUT_THE_PARCEL = re.compile(
    r"order|parcel|return|refund|wapas|vapas|thiruppi|thirupi|ऑर्डर|आर्डर|पार्सल|वापस|वापिस|रिटर्न"
    r"|ஆர்டர்|பார்சல்|ரிட்டர்ன்|திருப்பி"
)


def _cancels_the_booking(text: str) -> bool:
    folded = fold(text)
    if "?" in folded or _ABOUT_THE_PARCEL.search(folded):
        return False
    return bool(_CANCELS_BOOKING.search(" ".join(split_words(folded))))


def _refuses_return(sentence: Sentence) -> bool:
    words = sentence.words
    return not (_RETURN.isdisjoint(words) or (_NOT_BEFORE | _NOT_AFTER).isdisjoint(words))


def _refuses_visit(text: str) -> bool:
    # "Don't come before 5 pm" asks for a time. `sentences` turns that into a part of the day,
    # and the "before" is lost.
    if not _TIME_LIMIT.isdisjoint(meanings(split_words(fold(text)))):
        return False
    return any(map(_is_against_visit, sentences(text)))


def _is_against_visit(sentence: Sentence) -> bool:
    words = sentence.words
    if sentence.question or not (_ABOUT_SOMETHING_ELSE | _RETURN).isdisjoint(words):
        return False
    if words == ("dont",) or not _REFUSAL_IN_ONE_WORD.isdisjoint(words):
        return True
    visit = _VISIT | {"karo"} if _NOTHING_ELSE.issuperset(words) else _VISIT
    return any(
        (one in _NOT_BEFORE and other in visit) or (one in visit and other in _NOT_AFTER)
        for one, other in pairwise(words)
    )


def withdrawal(
    state: ConversationState,
    u: Understanding,
    ctx: DecisionContext,
    sending: frozenset[WriteOp],
    *,
    refused: Refusal | None,
) -> Withdrawal | None:
    """What this message takes back of the writes in `sending`. None if it is about none.

    `refused` is the answer of `what_is_refused` for the same message.
    """
    # "Don't come" does not take back a return. It fits well with one.
    visits = sending - {WriteOp.RTO}
    if state.lifecycle in (Lifecycle.HANDED_OVER, Lifecycle.OPTED_OUT):
        # We no longer answer here, so a bare "no" may be about anything.
        return Withdrawal(visits, for_good=True) if refused is Refusal.VISIT else None

    asked = _asked_actions(u)
    if WriteOp.RTO in asked and not u.needs_clarification:
        return Withdrawal(visits, for_good=False)
    replaced = _replaced(state, u, ctx, asked) & sending
    if WriteOp.ADDRESS in replaced:
        # The booking was meant for the address that is wrong now.
        replaced |= sending & {WriteOp.REATTEMPT}
    if replaced:
        return Withdrawal(replaced, for_good=False)
    if refused is Refusal.VISIT:
        # "Don't bring it then, maybe another day": the rest of the message still needs an answer.
        return Withdrawal(visits, for_good=not (asked and u.needs_clarification))
    says_no = Intent.DENY in u.intents and Intent.CONFIRM not in u.intents
    if says_no and state.lifecycle is Lifecycle.WRITING:
        # In the other states a "no" answers the question that we have asked since.
        # "Don't cancel" is no reason to stop a booking.
        ops = sending & {WriteOp.RTO} if refused is Refusal.RETURN else sending
        return Withdrawal(ops, for_good=True)
    return Withdrawal(_NOTHING, for_good=False) if asked else None


def _replaced(
    state: ConversationState,
    u: Understanding,
    ctx: DecisionContext,
    asked: frozenset[WriteOp],
) -> frozenset[WriteOp]:
    """The actions for which the message names another value than the one being written."""
    if state.lifecycle in IN_FLIGHT and state.pending:
        state = replace(record(state, state.pending.writes), pending=None)
    plan = make_plan(state, u, ctx)
    planned = {write.op for write in plan.writes}
    replaced = set()
    if WriteOp.ADDRESS in asked and (WriteOp.ADDRESS in planned or plan.question):
        replaced.add(WriteOp.ADDRESS)
    # "Friday or Saturday" is no day yet, but it is not the old day either.
    is_unsure = Intent.RESCHEDULE in u.intents and u.needs_clarification
    if is_unsure or (has_time(u) and WriteOp.REATTEMPT in planned):
        replaced.add(WriteOp.REATTEMPT)
    if asked - {WriteOp.RTO}:
        # They want the parcel after all.
        replaced.add(WriteOp.RTO)
    return frozenset(replaced)


# --- changing the conversation at once --------------------------------------------------


def let_go(state: ConversationState, taken: Collection[WriteIntent]) -> ConversationState:
    """Open the conversation for a new wish, although a yes is still being written.

    What was taken back becomes a wish that needs a new yes, so "make it the morning" still
    knows the day. What stays is noted as done, as `decide` does. `on_rejected` corrects that.
    """
    writes = state.pending.writes if state.pending else ()
    wishes = tuple(w for w in writes if w in taken and w.op is not WriteOp.RTO)
    state = record(replace(state, pending=None), [w for w in writes if w not in taken])
    return replace(
        state,
        lifecycle=Lifecycle.AWAITING_CUSTOMER,
        pending=as_pending(wishes),
        needs_slot=_needs_slot(state),
    )


def undo(
    state: ConversationState, taken: Collection[WriteIntent], booked: Booking | None
) -> ConversationState:
    """Take back what `decide` noted early. `booked` is what the courier last confirmed."""
    facts, reschedules = state.facts, state.reschedules
    for write in taken:
        match write.op:
            case WriteOp.ADDRESS:
                if facts.address == AddressDraft(**write.payload):
                    facts = replace(facts, address=AddressDraft())
            case WriteOp.PREPAID:
                facts = replace(facts, prepaid=False)
            case WriteOp.REATTEMPT:
                if _time(facts) == dict(write.payload):
                    day, slot = booked or (None, None)
                    facts = replace(facts, on_date=day, slot=slot)
                    # `record` counted a change only if there was a booking before it.
                    reschedules -= booked is not None
            case WriteOp.RTO:
                facts = replace(facts, cancel=False)
            case WriteOp.OPT_OUT:
                pass
    state = replace(state, facts=facts, reschedules=max(reschedules, 0))
    return replace(state, needs_slot=_needs_slot(state))


def refused_for_good(
    state: ConversationState, u: Understanding, policy: BrandPolicy
) -> ConversationState:
    """They said "don't come", so our open question about a day is answered too."""
    state = _note_talk(state, u, policy)
    if state.lifecycle in IN_FLIGHT or WriteOp.REATTEMPT not in pending_ops(state):
        return state
    writes = state.pending.writes if state.pending else ()
    rest = tuple(write for write in writes if write.op is not WriteOp.REATTEMPT)
    return replace(state, lifecycle=Lifecycle.AWAITING_CUSTOMER, pending=as_pending(rest))


def _time(facts: Facts) -> dict[str, str] | None:
    if facts.on_date is None or facts.slot is None:
        return None
    return {"date": facts.on_date.isoformat(), "slot": facts.slot.value}


def refused_after_booking(
    state: ConversationState, u: Understanding, ctx: DecisionContext, refused: Refusal | None
) -> Decision | None:
    """ "Wait, don't send it", after the courier has confirmed. The same as a no that came too
    late while we were writing: we cannot undo it, so a person has to, and the customer hears
    how it stands. None if `decide` has the better answer.
    """
    day, slot = state.facts.on_date, state.facts.slot
    is_open = state.lifecycle in (Lifecycle.DONE, Lifecycle.AWAITING_CUSTOMER)
    if refused in (None, Refusal.RETURN) or not is_open or state.pending or state.facts.cancel:
        return None
    if not (day and slot) or day < ctx.now.astimezone(IST).date():
        return None
    if u.intents & {Intent.OPT_OUT, Intent.HUMAN}:
        return None
    if Intent.CANCEL in u.intents and refused is not Refusal.BOOKING:
        return None
    plan = make_plan(state, u, ctx)
    if plan.writes or plan.question:
        # "Don't come tomorrow, come on Monday."
        return None
    state = _note_talk(state, u, ctx.policy)
    lead = (_done(booking_write(day, slot)),)
    return _hand_over(state, HandoverReason.WITHDRAWN_TOO_LATE, lead)


def refused_before_booking(
    state: ConversationState, u: Understanding, ctx: DecisionContext, refused: Refusal | None
) -> Decision | None:
    """ "Wait, don't send it" to an open question, when nothing is booked and nothing is being
    written. The rules call it unknown, but here it can only be a no. None if `decide` has the
    better answer.
    """
    open_ops = pending_ops(state)
    is_open = state.lifecycle in (Lifecycle.AWAITING_CUSTOMER, Lifecycle.AWAITING_CONFIRMATION)
    if (
        refused in (None, Refusal.BOOKING)
        or not is_open
        or is_booked(state)
        or WriteOp.RTO in open_ops
    ):
        # To "Shall we send it back?" a "don't send it" may mean both.
        return None
    if not u.intents <= {Intent.UNKNOWN, Intent.DENY} or u.question or u.declines_a_time:
        return None
    if refused is Refusal.RETURN:
        # "Don't send it back": they want it, so ask for the day.
        keeps = state.lifecycle is Lifecycle.AWAITING_CUSTOMER and not open_ops
        wish = replace(u, intents=frozenset({Intent.RESCHEDULE}), needs_clarification=False)
        return decide(state, wish, ctx) if keeps else None
    if WriteOp.REATTEMPT in open_ops:
        # They may want another day, or not want it at all.
        state = replace(_note_talk(state, u, ctx.policy), not_understood=0)
        return _ask(state, (_offer("ask_deliver_or_return", ctx.policy),))
    return decide(
        state, replace(u, intents=frozenset({Intent.DENY}), needs_clarification=False), ctx
    )


def _needs_slot(state: ConversationState) -> bool:
    """True if something was fixed, and only a day is missing now."""
    fixed = state.facts.prepaid or is_complete(state.facts.address)
    return fixed and not state.facts.cancel and not is_booked(state)


# --- when we know what happened ---------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Ending:
    """How a decision ended of which the customer had taken back something."""

    writes: Sequence[WriteIntent]
    done: Collection[WriteOp]
    # Done, although it had been taken back.
    too_late: Collection[WriteOp]
    for_good: bool
    # The state is still waiting for this decision.
    is_awaited: bool
    # They want something else by now, and it is asked or being written.
    has_newer_wish: bool
    # Another decision is still open, so we do not know yet how things stand.
    others_open: bool
    # We dropped a booking ourselves, because the address or payment before it was not done.
    earlier_failed: bool = False


def on_withdrawn(state: ConversationState, ending: Ending, ctx: DecisionContext) -> Decision:
    writes = [write for write in ending.writes if write.op is not WriteOp.OPT_OUT]
    done = [write for write in writes if write.op in ending.done]
    undone = [write for write in writes if write.op not in ending.done]
    too_late = [write for write in writes if write.op in ending.too_late]
    # What they want again by now is told when that is confirmed, and not twice.
    again = state.pending.writes if state.pending and ending.has_newer_wish else ()
    is_sent_again = state.lifecycle is Lifecycle.WRITING
    lines = tuple(_done(write) for write in done if not (is_sent_again and write in again))

    if ending.is_awaited:
        state = record(replace(state, pending=None), done)
    else:
        # The rest was noted when they moved on.
        state = record(state, too_late)
        if WriteOp.RTO in {write.op for write in undone}:
            state = replace(state, facts=replace(state.facts, cancel=False))
    state = replace(state, needs_slot=_needs_slot(state))

    if state.lifecycle is Lifecycle.OPTED_OUT:
        reason = HandoverReason.WITHDRAWN_TOO_LATE if too_late else None
        said_stop_with_it = any(write.op is WriteOp.OPT_OUT for write in ending.writes)
        goodbye = (TemplateRef("opted_out"),) if said_stop_with_it else ()
        return Decision(state, replies=goodbye, handover_reason=reason)
    if state.lifecycle is Lifecycle.HANDED_OVER:
        if too_late:
            return Decision(state, replies=lines, handover_reason=HandoverReason.WITHDRAWN_TOO_LATE)
        if ending.earlier_failed and not is_booked(state):
            # They have heard that a person takes over, but not that nobody comes on that day.
            return Decision(state, replies=(*lines, TemplateRef("answer_not_booked")))
        still_true = ending.is_awaited or not is_booked(state)
        stopped = (_STOPPED,) if ending.for_good and still_true else ()
        return Decision(state, replies=lines or stopped)

    if ending.has_newer_wish:
        return Decision(state, replies=lines)
    answer_expected = ending.for_good or state.lifecycle is Lifecycle.WRITING
    if not answer_expected:
        return Decision(state, replies=lines)
    if too_late:
        # They do not want it, and we cannot undo it.
        free = replace(state, lifecycle=Lifecycle.AWAITING_CUSTOMER)
        return _hand_over(free, HandoverReason.WITHDRAWN_TOO_LATE, lines)

    if ending.is_awaited:
        # Only a new question and a new yes can write the rest. "Don't come" leaves no day.
        kept = tuple(w for w in undone if w.op in (WriteOp.ADDRESS, WriteOp.PREPAID))
        state = replace(state, pending=as_pending(kept))
    if state.lifecycle is Lifecycle.WRITING:
        state = replace(state, lifecycle=Lifecycle.AWAITING_CUSTOMER)
    if ending.others_open:
        # The last one to end tells the customer how things stand.
        return Decision(state, replies=lines)
    lead = lines or ((_STOPPED,) if ending.for_good else ())
    undone_ops = {write.op for write in undone}
    if ending.for_good and WriteOp.REATTEMPT in undone_ops and not is_booked(state):
        return _ask(state, (*lead, TemplateRef("slot_later")))
    return _ask_next(state, ctx, lead, wants_parcel=WriteOp.RTO in undone_ops)
