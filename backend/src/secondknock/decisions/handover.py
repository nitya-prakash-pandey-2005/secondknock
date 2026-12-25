"""When the bot may talk again although it has promised that a person will reply.

The conversation waits for a person, and nobody has taken it yet. A clear new request is then
better answered now than tomorrow. The desk still sees that a person is needed, because the reason
stays until the case is resolved.

    not_understood, no_reply,        any clear request
    fix_saved_no_slot,
    asked_for_human,
    withdrawn_too_late,
    says_they_have_it,
    says_they_paid, needs_help
    action_not_allowed               any request that the brand allows
    pincode_failures                 any. A good address solves it. A bad one ends here again
    too_many_changes                 all but another change of the day, which is what is limited
    changed_mind_after_return        none. The courier would book a parcel that is on its way back
    courier_refused, courier_unclear none. We do not know how things stand at the courier, so any
                                     answer about the delivery could be wrong
    courier_says_opted_out           none. They want no messages
    wrong_number                     none. A stranger must not decide about somebody's parcel
"""

from dataclasses import replace

from secondknock.contracts import (
    BrandPolicy,
    ConversationState,
    Decision,
    DecisionContext,
    Intent,
    Lifecycle,
    TemplateRef,
    Understanding,
    WriteOp,
)
from secondknock.decisions.decide import _ask_next, _asked_actions
from secondknock.decisions.state import HandoverReason, is_booked

_ONLY_A_PERSON = frozenset(
    {
        HandoverReason.CHANGED_MIND_AFTER_RETURN,
        HandoverReason.COURIER_REFUSED,
        HandoverReason.COURIER_UNCLEAR,
        HandoverReason.COURIER_SAYS_OPTED_OUT,
        HandoverReason.WRONG_NUMBER,
    }
)
# A booking or a return does not end these: they need a person for something else, or the
# courier's answer still has to be looked at.
_NEEDS_A_PERSON_ANYWAY = _ONLY_A_PERSON | {
    HandoverReason.ASKED_FOR_HUMAN,
    HandoverReason.SAYS_THEY_HAVE_IT,
    HandoverReason.SAYS_THEY_PAID,
    HandoverReason.NEEDS_HELP,
}
# After a STOP nobody may write to them, but these need a look at the courier's record.
_ABOUT_THE_COURIER = _ONLY_A_PERSON | {
    HandoverReason.WITHDRAWN_TOO_LATE,
    HandoverReason.SAYS_THEY_HAVE_IT,
    HandoverReason.SAYS_THEY_PAID,
}


def needs_a_person(reason: str | None) -> bool:
    """True if no message of the customer can bring the bot back."""
    return reason in _ONLY_A_PERSON


def is_solved_by_success(reason: str | None) -> bool:
    """True if nobody has to look any more once the courier has confirmed a booking or return."""
    return reason is not None and reason not in _NEEDS_A_PERSON_ANYWAY


def stronger(old: str | None, new: HandoverReason) -> str:
    """The reason that stays on the case. A person who was asked for, or who has to check with
    the courier, is still needed when something smaller happens later."""

    def weight(reason: str | None) -> int:
        return (reason in _NEEDS_A_PERSON_ANYWAY) + (reason in _ONLY_A_PERSON)

    return old if old and weight(old) > weight(new) else new


def matters_after_stop(reason: str | None) -> bool:
    """False if the customer's STOP has settled it, because only a message could have helped."""
    return reason in _ABOUT_THE_COURIER


def reopened(
    state: ConversationState, u: Understanding, reason: str | None, policy: BrandPolicy
) -> ConversationState | None:
    """The state in which `decide` can handle this message, or None if a person must."""
    asked = _asked_actions(u)
    if needs_a_person(reason) or state.facts.cancel:
        return None
    if not asked or u.needs_clarification or Intent.HUMAN in u.intents:
        return None
    if not asked <= policy.allowed_ops:
        return None
    if reason == HandoverReason.TOO_MANY_CHANGES and WriteOp.REATTEMPT in asked:
        return None
    # Writes that were with the courier when we handed it over may still be there.
    lifecycle = Lifecycle.WRITING if state.pending else Lifecycle.AWAITING_CUSTOMER
    return replace(state, lifecycle=lifecycle, not_understood=0)


def left_for_the_bot(u: Understanding) -> Understanding | None:
    """What the bot may answer of a message that was written to a person, who has not answered it
    and has given the conversation back. None if there is nothing clear in it.

    A yes or a no may be about something that the person had asked, so neither counts. With the
    rest the bot can at most propose something, and the customer still has to say yes to that.
    """
    if u.needs_clarification or u.intents & {Intent.HUMAN, Intent.OPT_OUT}:
        return None
    if not _asked_actions(u) and u.question is None:
        return None
    return replace(u, intents=u.intents - {Intent.CONFIRM, Intent.DENY})


def ask_again(
    state: ConversationState, ctx: DecisionContext, *, owes_result: bool = False
) -> Decision:
    """A person has given the conversation back without answering the customer, and we cannot
    answer either. Say how things stand, or ask what we still need to know.

    `owes_result`: we said "we will confirm it here", and it was not done.
    """
    if state.facts.cancel:
        return Decision(
            replace(state, lifecycle=Lifecycle.DONE), replies=(TemplateRef("return_already_sent"),)
        )
    lead = (TemplateRef("answer_not_booked"),) if owes_result and not is_booked(state) else ()
    return _ask_next(state, ctx, lead, wants_parcel=False)
