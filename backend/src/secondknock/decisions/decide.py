"""Decide what to ask, what to write to the courier and which approved reply to send.

Pure functions: the same input always gives the same answer, with no database, network or
clock. `decide` reads from top to bottom, and the first rule that fits wins.

The engine sends the replies of one decision as one message (`render_message`). When there
are writes it sends nothing until the courier answers, and then:
- all confirmed: follow `on_settled`;
- still unknown: keep the state and send `on_unresolved`;
- unknown for good: follow `on_unclear`;
- refused: drop the later writes of the same decision and follow `on_rejected`.
"""

from dataclasses import replace
from datetime import date
from decimal import Decimal

from secondknock.clock import IST
from secondknock.contracts import (
    AddressDraft,
    AddressPart,
    Aside,
    BrandPolicy,
    ConversationState,
    Decision,
    DecisionContext,
    Intent,
    Language,
    Lifecycle,
    Pending,
    Question,
    Reason,
    Slot,
    TemplateRef,
    Told,
    Understanding,
    WriteIntent,
    WriteOp,
)
from secondknock.decisions.plan import (
    Plan,
    ask_for_address,
    booking_write,
    has_address,
    has_time,
    make_plan,
    nearest_day,
    other_day,
)
from secondknock.decisions.state import (
    IN_FLIGHT,
    HandoverReason,
    as_pending,
    expects_address,
    is_booked,
    is_complete,
    pending_ops,
    record,
    settled,
    wanted_writes,
)

type Replies = tuple[TemplateRef, ...]

_OPENINGS = {
    Reason.NOT_REACHABLE: "open_not_reachable",
    Reason.ADDRESS: "open_address",
    Reason.FUTURE: "open_future",
    Reason.COD: "open_cod",
    Reason.REFUSED: "open_refused",
    Reason.OTHER: "open_other",
}
# Replies that end a conversation, so they also fit after it has ended.
_LAST_WORDS = ((TemplateRef("handover"),), (TemplateRef("opted_out"),))
# What each question offers. A question is not asked if the brand forbids part of it.
_OFFERS = {
    "open_not_reachable": {WriteOp.REATTEMPT},
    "open_future": {WriteOp.REATTEMPT},
    "open_other": {WriteOp.REATTEMPT},
    "open_address": {WriteOp.ADDRESS},
    **{f"open_address_{part}": {WriteOp.ADDRESS} for part in AddressPart},
    "open_cod": {WriteOp.PREPAID, WriteOp.REATTEMPT},
    "open_refused": {WriteOp.REATTEMPT, WriteOp.RTO},
    "ask_day_slot": {WriteOp.REATTEMPT},
    "ask_payment_or_day": {WriteOp.PREPAID, WriteOp.REATTEMPT},
    "ask_deliver_or_return": {WriteOp.REATTEMPT, WriteOp.RTO},
}
# The reason is stored in the courier's timeline, so it is never the customer's own words.
_RETURN = WriteIntent(WriteOp.RTO, {"reason": "Customer does not want the parcel"})
_STOP = WriteIntent(WriteOp.OPT_OUT)
_TOLD: dict[Told | None, HandoverReason] = {
    Told.HAS_IT: HandoverReason.SAYS_THEY_HAVE_IT,
    Told.HAS_PAID: HandoverReason.SAYS_THEY_PAID,
    Told.WRONG_NUMBER: HandoverReason.WRONG_NUMBER,
    Told.NEEDS_HELP: HandoverReason.NEEDS_HELP,
}
_MOST_NOT_UNDERSTOOD = 3
_DATE_CODES = frozenset({"SUNDAY", "BAD_DATE", "BAD_SLOT"})
_PINCODE_CODES = {"BAD_PINCODE": "pincode_bad_format", "NOT_SERVICEABLE": "pincode_not_served"}


# --- the entry points ------------------------------------------------------------


def open_conversation(
    reason: Reason,
    language: Language,
    policy: BrandPolicy,
    wrong_part: AddressPart | None = None,
    *,
    not_ordered: bool = False,
) -> Decision:
    """`wrong_part`: the courier has said which part of the address it needs.
    `not_ordered`: they told the courier that they had not ordered the parcel."""
    state = ConversationState(Lifecycle.AWAITING_CUSTOMER, reason, _supported(language, policy))
    if reason is Reason.REFUSED and not_ordered:
        # Often it is true, and sometimes a brother ordered it. So no word about refusing it.
        question = _offer("ask_deliver_or_return", policy)
        return Decision(state, replies=(TemplateRef("open_not_ordered"), question))
    opening = _OPENINGS[reason]
    if reason is Reason.ADDRESS and wrong_part:
        opening = f"{opening}_{wrong_part}"
    return Decision(state, replies=(_offer(opening, policy),))


def decide(state: ConversationState, u: Understanding, ctx: DecisionContext) -> Decision:
    decision = _decide(state, u, ctx)
    failed = TemplateRef("not_understood") in decision.replies
    count = state.not_understood + 1 if failed else 0
    if count >= _MOST_NOT_UNDERSTOOD:
        return _hand_over(decision.state, HandoverReason.NOT_UNDERSTOOD)
    return replace(decision, state=replace(decision.state, not_understood=count))


def _decide(state: ConversationState, u: Understanding, ctx: DecisionContext) -> Decision:
    # 1. Rules that come before any request.
    if state.lifecycle is Lifecycle.OPTED_OUT:
        return Decision(state)
    state = _note_talk(state, u, ctx.policy)
    if Intent.OPT_OUT in u.intents:
        return _opt_out(state, u, ctx)
    if state.lifecycle is Lifecycle.HANDED_OVER:
        return Decision(state)
    if Intent.HUMAN in u.intents:
        why = _TOLD.get(u.told, HandoverReason.ASKED_FOR_HUMAN)
        return _hand_over(state, why)
    asked = _asked_actions(u)
    if state.lifecycle is Lifecycle.WRITING:
        if not asked and Intent.DENY not in u.intents:
            return Decision(state, replies=(TemplateRef("received"),))
        # The outbox keeps trying the old writes, so a new wish builds on top of them.
        in_flight = state.pending.writes if state.pending else ()
        state = replace(record(state, in_flight), pending=None)
    lead: Replies = ()
    if WriteOp.PREPAID in asked and state.facts.prepaid:
        # "Where is the link?" A second switch would change nothing at the courier.
        u, asked = _without_prepaid(u), asked - {WriteOp.PREPAID}
        lead = (TemplateRef("done_prepaid"),)
    if u.question is Question.THANKS and not asked and state.lifecycle in _ENDED:
        return Decision(state, replies=(TemplateRef("answer_thanks"),))
    if state.facts.cancel:
        return _after_return(state, u, asked, ctx)
    if asked - {WriteOp.PREPAID} - ctx.policy.allowed_ops:
        return _hand_over(state, HandoverReason.ACTION_NOT_ALLOWED)

    if _pays_cash_after_all(state, u):
        # They have refused to pay online, so no later yes may switch it.
        kept = tuple(w for w in wanted_writes(state).values() if w.op is not WriteOp.PREPAID)
        state = replace(state, pending=as_pending(kept))
        if kept and not asked:
            # "Cash is fine" says nothing against the day that we showed.
            return _continue(make_plan(state, u, ctx), u, ctx, _lead(u, ctx.policy))

    # 2. The one yes that starts a write.
    plan = make_plan(state, u, ctx)
    if state.pending and _is_yes(state, u, plan, ctx.policy):
        return _with_the_hour(_write(plan.state, state.pending.writes, ctx), u)

    # 3. Cancelling.
    lead = (*lead, *_answer(state, u, ctx), *_lead(u, ctx.policy))
    if WriteOp.RTO in asked:
        if u.needs_clarification or len(asked) > 1:
            # What was proposed before no longer counts, so a "yes" to this is no yes to that.
            state = replace(state, pending=None)
            return _ask(state, (*lead, _offer("ask_deliver_or_return", ctx.policy)))
        return _propose(state, (_RETURN,), lead)

    # 4. Limits after which a person takes over.
    if _too_many_pincodes(state, plan, ctx.policy):
        return _hand_over(plan.state, HandoverReason.PINCODE_FAILURES)
    if _too_many_changes(state, u, plan, ctx.policy):
        return _hand_over(plan.state, HandoverReason.TOO_MANY_CHANGES)

    # 5. A request, even inside an angry message.
    if _was_refused(state) and _names_nothing_new(u, asked, plan):
        return _ask(state, (*lead, _offer("ask_day_slot", ctx.policy)))
    if asked:
        return _continue(plan, u, ctx, lead)

    # 6. Messages without a request.
    if u.aside is Aside.NOT_NOW and _may_wait(state):
        return _wait(state, lead)
    if u.aside is Aside.CASH and state.lifecycle is Lifecycle.AWAITING_CUSTOMER:
        # They pay at the door, so only the day is missing.
        return _ask_next(state, ctx, lead, wants_parcel=True)
    if u.aside is Aside.NO_CASH and _pays_at_the_door(state, ctx) and _may_wait(state):
        return _ask(state, (*lead, _offer("ask_payment_or_day", ctx.policy)))
    if u.aside is Aside.ORDERED and pending_ops(state) == {WriteOp.RTO} and _may_wait(state):
        # "Oh, my brother ordered it." We were about to send it back, so we ask once more.
        return _ask(
            replace(state, pending=None), (*lead, _offer("ask_deliver_or_return", ctx.policy))
        )
    if u.aside is Aside.AWAY and pending_ops(state) <= {WriteOp.REATTEMPT}:
        # Like "tomorrow is not possible": it speaks against the day, not against the parcel.
        return _after_no(plan, replace(u, declines_a_time=True), ctx, lead)
    if Intent.DENY in u.intents and Intent.CONFIRM not in u.intents:
        return _after_no(plan, u, ctx, lead)
    if Intent.DISCOUNT_DEMAND in u.intents:
        if not (state.pending or is_booked(state) or state.needs_slot or plan.question):
            return _ask(plan.state, (*lead, _offer("ask_deliver_or_return", ctx.policy)))
    elif u.intents <= _ONLY_ABUSE and Intent.ABUSE in u.intents:
        return _close(state)
    elif Intent.OFF_TOPIC in u.intents:
        lead = (*lead, TemplateRef("off_topic"))
    elif u.question is None and _was_unclear(u):
        lead = (*lead, TemplateRef("not_understood"))
    if WriteOp.RTO in pending_ops(state):
        return _propose(state, (_RETURN,), lead)
    return _continue(plan, u, ctx, lead)


def on_silence(state: ConversationState, reminded: bool) -> Decision:
    """One reminder, then a person. The handover sends the customer nothing."""
    if state.lifecycle not in (Lifecycle.AWAITING_CUSTOMER, Lifecycle.AWAITING_CONFIRMATION):
        return Decision(state)
    if reminded:
        no_slot = HandoverReason.FIX_SAVED_NO_SLOT
        reason = no_slot if state.needs_slot else HandoverReason.NO_REPLY
        return replace(_hand_over(state, reason), replies=())
    if state.lifecycle is Lifecycle.AWAITING_CONFIRMATION and state.pending:
        proposal = _proposal(state, state.pending.writes)
        return Decision(state, replies=(TemplateRef("reminder"), *proposal))
    key = "reminder_slot" if state.needs_slot else "reminder"
    return Decision(state, replies=(TemplateRef(key),))


def on_settled(
    state: ConversationState, replies: Replies, *, newer_in_flight: bool = False
) -> Decision:
    """The courier confirmed every write. `replies` are the `on_settled` of that decision.

    With `newer_in_flight`, `pending` belongs to a later yes that is still being written.
    """
    # The next question fits only if nothing else has happened since the yes.
    moved_on = newer_in_flight or state.lifecycle is not Lifecycle.WRITING
    if moved_on and replies[-1:] not in _LAST_WORDS:
        replies = tuple(ref for ref in replies if ref.key.startswith("done_"))
    return Decision(state if newer_in_flight else settled(state), replies=replies)


def on_unclear(state: ConversationState, waiting: Replies) -> Decision:
    """Nobody could find out whether the courier did it. `waiting` is the `on_unresolved` of
    that decision, for a customer who said STOP and has not heard from us yet."""
    if state.lifecycle is Lifecycle.OPTED_OUT:
        silent = replace(state, pending=None)
        return Decision(silent, replies=waiting, handover_reason=HandoverReason.COURIER_UNCLEAR)
    return Decision(
        replace(state, lifecycle=Lifecycle.HANDED_OVER, pending=None),
        replies=(TemplateRef("courier_unclear"),),
        handover_reason=HandoverReason.COURIER_UNCLEAR,
    )


def on_rejected(state: ConversationState, op: WriteOp, code: str, ctx: DecisionContext) -> Decision:
    """The courier refused a confirmed write (422 or 409)."""
    writes = state.pending.writes if state.pending else ()
    if state.lifecycle is Lifecycle.OPTED_OUT:
        return _refused_after_stop(state, op, writes)
    if code == "OPTED_OUT":
        # They said STOP somewhere else. Staying silent is the only right answer.
        silent = replace(state, lifecycle=Lifecycle.OPTED_OUT, pending=None)
        return Decision(silent, handover_reason=HandoverReason.COURIER_SAYS_OPTED_OUT)
    if state.lifecycle is Lifecycle.HANDED_OVER:
        return Decision(
            replace(state, pending=None), handover_reason=HandoverReason.COURIER_REFUSED
        )

    position = next((n for n, write in enumerate(writes) if write.op is op), None)
    if state.lifecycle is not Lifecycle.WRITING or position is None:
        # The conversation has moved on, so we cannot tell what this refusal means for it.
        return _hand_over(state, HandoverReason.COURIER_REFUSED)
    earlier, refused, later = writes[:position], writes[position], writes[position + 1 :]
    state = replace(record(state, earlier), pending=as_pending(later))
    lead = tuple(map(_done, earlier))

    if op is WriteOp.ADDRESS and code in _PINCODE_CODES:
        return _pincode_refused(state, refused, _PINCODE_CODES[code], ctx, lead)
    if op is WriteOp.ADDRESS and code == "BAD_ADDRESS":
        draft = replace(_typed(refused), line1=None)
        state = replace(state, facts=replace(state.facts, address=draft))
        return _ask(state, (*lead, TemplateRef("ask_street")))
    if op is WriteOp.REATTEMPT and code in _DATE_CODES:
        return _day_refused(state, refused, code, ctx, lead)
    return _hand_over(replace(state, pending=None), HandoverReason.COURIER_REFUSED, lead)


# --- reading the message --------------------------------------------------------------

# Something else beside the abuse, such as a request or a yes, is worth an answer.
_ONLY_ABUSE = frozenset({Intent.ABUSE, Intent.OFF_TOPIC, Intent.UNKNOWN})
_NOT_A_YES = frozenset({Intent.DENY, Intent.DISCOUNT_DEMAND, Intent.HUMAN, Intent.UNKNOWN})


def _may_wait(state: ConversationState) -> bool:
    """ "No delivery day is booked yet" is true, and the day is what we were asking for."""
    is_open = state.lifecycle in (Lifecycle.AWAITING_CUSTOMER, Lifecycle.AWAITING_CONFIRMATION)
    return is_open and not is_booked(state) and not expects_address(state)


def _wait(state: ConversationState, lead: Replies) -> Decision:
    """They ask at home first. A yes some minutes later still finds what it agrees to."""
    if WriteOp.REATTEMPT in pending_ops(state) or not state.pending:
        lead = (*lead, TemplateRef("slot_later"))
    if state.lifecycle is Lifecycle.AWAITING_CONFIRMATION and state.pending:
        return _propose(state, state.pending.writes, lead)
    return _ask(state, lead)


def _pays_cash_after_all(state: ConversationState, u: Understanding) -> bool:
    """ "No, come on Friday", when we asked only about the online payment.

    If we showed a day too, a no may mean the day, so there they have to name the cash.
    """
    ops = pending_ops(state)
    if WriteOp.PREPAID not in ops or u.intents & {Intent.PREPAID, Intent.CONFIRM}:
        return False
    asked_only_that = ops == {WriteOp.PREPAID} and Intent.DENY in u.intents
    return u.aside is Aside.CASH or asked_only_that


def _without_prepaid(u: Understanding) -> Understanding:
    rest = u.intents - {Intent.PREPAID}
    if rest:
        return replace(u, intents=rest)
    return replace(u, intents=frozenset({Intent.UNKNOWN}), aside=Aside.HEARD)


def _pays_at_the_door(state: ConversationState, ctx: DecisionContext) -> bool:
    return ctx.cod_amount is not None or state.reason is Reason.COD


def _was_unclear(u: Understanding) -> bool:
    says_something = u.rest_is_right or u.has_no_landmark or u.aside or u.wrong_part is not None
    if _only_hours(u) or u.intents == {Intent.ATTEMPT_DISPUTED}:
        # "Why didn't you come?" is noted, and the reply says so.
        return False
    unclear = u.needs_clarification or bool(u.intents & {Intent.UNKNOWN, Intent.DENY})
    return unclear and not says_something


_NEEDS_AN_ANSWER = frozenset({Intent.UNKNOWN, Intent.ABUSE, Intent.OFF_TOPIC, Intent.DENY})


def _was_refused(state: ConversationState) -> bool:
    """They said no to the day that we showed. "OK" to "Which day?" does not bring it back."""
    return state.lifecycle is Lifecycle.AWAITING_CUSTOMER and pending_ops(state) == {
        WriteOp.REATTEMPT
    }


def _names_nothing_new(u: Understanding, asked: frozenset[WriteOp], plan: Plan) -> bool:
    if has_time(u) or plan.question or not asked <= {WriteOp.REATTEMPT}:
        return False
    return not (u.needs_clarification or u.intents & _NEEDS_AN_ANSWER)


def _asked_actions(u: Understanding) -> frozenset[WriteOp]:
    asks = {
        WriteOp.ADDRESS: has_address(u) or Intent.ADDRESS in u.intents,
        WriteOp.PREPAID: Intent.PREPAID in u.intents,
        WriteOp.REATTEMPT: has_time(u) or Intent.RESCHEDULE in u.intents,
        WriteOp.RTO: Intent.CANCEL in u.intents,
    }
    return frozenset(op for op, asked in asks.items() if asked)


def _is_yes(state: ConversationState, u: Understanding, plan: Plan, policy: BrandPolicy) -> bool:
    """True only for a clear yes to exactly what we asked, with nothing changed."""
    if state.lifecycle is not Lifecycle.AWAITING_CONFIRMATION or state.pending is None:
        return False
    if Intent.CONFIRM not in u.intents or u.needs_clarification or u.intents & _NOT_A_YES:
        return False
    ops = pending_ops(state)
    if not ops <= policy.allowed_ops:
        return False
    if WriteOp.RTO in ops:
        return _asked_actions(u) <= {WriteOp.RTO}
    if Intent.CANCEL in u.intents or plan.question or plan.notes:
        return False
    return plan.writes == state.pending.writes


def _too_many_pincodes(state: ConversationState, plan: Plan, policy: BrandPolicy) -> bool:
    failures = plan.state.pincode_failures
    return failures > state.pincode_failures and failures >= policy.max_pincode_failures


def _too_many_changes(
    state: ConversationState, u: Understanding, plan: Plan, policy: BrandPolicy
) -> bool:
    new_time = has_time(u) and any(write.op is WriteOp.REATTEMPT for write in plan.writes)
    return new_time and is_booked(state) and state.reschedules >= policy.max_reschedules


def _note_talk(
    state: ConversationState, u: Understanding, policy: BrandPolicy
) -> ConversationState:
    """Follow the customer's language, and keep their word that nobody came."""
    if Intent.ATTEMPT_DISPUTED in u.intents:
        state = replace(state, facts=replace(state.facts, attempt_disputed=True))
    return replace(state, language=_supported(u.language or state.language, policy))


def _supported(language: Language, policy: BrandPolicy) -> Language:
    return language if language in policy.languages else Language.EN


def _only_hours(u: Understanding) -> bool:
    """ "3 to 5" touches two parts of the day, so the part has to be asked."""
    return u.names_an_hour and not has_time(u) and u.intents == {Intent.UNKNOWN}


def _lead(u: Understanding, policy: BrandPolicy) -> Replies:
    """Lines that come before the question, whatever the question is."""
    lines = []
    if Intent.ATTEMPT_DISPUTED in u.intents:
        lines.append(TemplateRef("noted_dispute"))
    if Intent.DISCOUNT_DEMAND in u.intents:
        lines.append(TemplateRef("decline_discount"))
    if Intent.PREPAID in u.intents and WriteOp.PREPAID not in policy.allowed_ops:
        lines.append(TemplateRef("prepaid_not_available"))
    if u.names_an_hour and u.question is None and (has_time(u) or _only_hours(u)):
        lines.append(TemplateRef("no_exact_hour"))
    return tuple(lines)


# --- answers to ordinary questions ----------------------------------------------------

_ENDED = (Lifecycle.DONE, Lifecycle.CLOSED)
_FIXED_ANSWERS = {
    Question.WHO: "answer_who",
    Question.CONTENTS: "answer_contents",
    Question.EXACT_TIME: "answer_exact_time",
    Question.CALL: "answer_call",
    Question.THANKS: "answer_thanks",
}


def _answer(state: ConversationState, u: Understanding, ctx: DecisionContext) -> Replies:
    """A short, true answer. The open question follows it."""
    if u.question is None:
        return ()
    if u.question is Question.STATUS:
        return _status(state, ctx)
    if u.question is Question.AMOUNT:
        return (_amount(state, ctx),)
    return (_fixed_answer(u.question, ctx),)


def _fixed_answer(question: Question, ctx: DecisionContext) -> TemplateRef:
    if question is Question.WHO and ctx.brand:
        return TemplateRef("answer_who_brand", {"brand": ctx.brand})
    return TemplateRef(_FIXED_ANSWERS[question])


def _status(state: ConversationState, ctx: DecisionContext) -> Replies:
    if state.lifecycle is Lifecycle.AWAITING_CONFIRMATION and state.pending:
        return (TemplateRef("answer_needs_yes"),)
    day = state.facts.on_date
    if is_booked(state) and day and day >= ctx.now.astimezone(IST).date():
        # The reply after this one says for when it is booked.
        return ()
    return (TemplateRef("answer_not_booked"),)


def rupees(amount: Decimal) -> str:
    return f"{amount:.2f}".removesuffix(".00")


def _amount(state: ConversationState, ctx: DecisionContext) -> TemplateRef:
    if state.facts.prepaid or (ctx.payment_mode or "").upper().startswith("PREPAID"):
        return TemplateRef("answer_amount_online")
    if ctx.cod_amount:
        return TemplateRef("answer_amount", {"amount": rupees(ctx.cod_amount)})
    return TemplateRef("answer_amount_unknown")


# --- what to do next ------------------------------------------------------------------


def _continue(plan: Plan, u: Understanding, ctx: DecisionContext, lead: Replies) -> Decision:
    """Ask for a missing detail, or for the one confirmation, or for the next wish."""
    lead = (*lead, *plan.notes)
    state = replace(plan.state, pending=as_pending(plan.writes))
    if plan.question:
        return _ask(state, (*lead, plan.question))
    if plan.writes:
        return _propose(state, plan.writes, lead)
    yes_to_the_parcel = state.reason is Reason.REFUSED and Intent.CONFIRM in u.intents
    wants_parcel = Intent.RESCHEDULE in u.intents or yes_to_the_parcel
    return _ask_next(state, ctx, lead, wants_parcel)


def _ask(state: ConversationState, replies: Replies) -> Decision:
    return Decision(replace(state, lifecycle=Lifecycle.AWAITING_CUSTOMER), replies=replies)


def _propose(state: ConversationState, writes: tuple[WriteIntent, ...], lead: Replies) -> Decision:
    """Ask for the one confirmation. A new proposal replaces the old one."""
    state = replace(state, lifecycle=Lifecycle.AWAITING_CONFIRMATION, pending=Pending(writes))
    return Decision(state, replies=(*lead, *_proposal(state, writes)))


def _ask_next(
    state: ConversationState, ctx: DecisionContext, lead: Replies, wants_parcel: bool
) -> Decision:
    """Nothing is waiting for a yes, so say where we are or ask what we still need."""
    if state.lifecycle is Lifecycle.WRITING:
        return Decision(state, replies=(*lead, TemplateRef("received")))
    today = ctx.now.astimezone(IST).date()
    day, slot = state.facts.on_date, state.facts.slot
    if day and slot and day >= today:
        status = TemplateRef("already_booked", {"date": day.isoformat(), "slot": slot.value})
        return Decision(replace(state, lifecycle=Lifecycle.DONE), replies=(*lead, status))
    return _ask(state, (*lead, _next_question(state, ctx, today, wants_parcel)))


def _next_question(
    state: ConversationState, ctx: DecisionContext, today: date, wants_parcel: bool
) -> TemplateRef:
    facts, policy = state.facts, ctx.policy
    can_fix_address = WriteOp.ADDRESS in policy.allowed_ops
    if state.reason is Reason.ADDRESS and can_fix_address and not is_complete(facts.address):
        return ask_for_address(state, ctx)
    if facts.on_date and not facts.slot and facts.on_date >= today:
        return TemplateRef("ask_slot", {"date": facts.on_date.isoformat()})
    if facts.slot and not facts.on_date:
        return TemplateRef("ask_day", {"slot": facts.slot.value})
    if not (wants_parcel or state.needs_slot):
        if state.reason is Reason.COD:
            return _offer("ask_payment_or_day", policy)
        if state.reason is Reason.REFUSED:
            return _offer("ask_deliver_or_return", policy)
    return _offer("ask_day_slot", policy)


def _offer(key: str, policy: BrandPolicy) -> TemplateRef:
    """Never offer an action that the brand does not allow."""
    opening = key.startswith("open_")
    if _OFFERS[key] <= policy.allowed_ops:
        return TemplateRef(key)
    if WriteOp.REATTEMPT in policy.allowed_ops:
        return TemplateRef("open_other" if opening else "ask_day_slot")
    return TemplateRef("open_general" if opening else "ask_problem")


def _after_no(plan: Plan, u: Understanding, ctx: DecisionContext, lead: Replies) -> Decision:
    state = plan.state
    if state.lifecycle is Lifecycle.AWAITING_CONFIRMATION:
        ops = pending_ops(state)
        if ops <= {WriteOp.RTO, WriteOp.PREPAID}:
            # No return, or no online payment: they want it delivered.
            return _ask_next(replace(state, pending=None), ctx, lead, wants_parcel=True)
        # The refused proposal is kept, but only a new proposal and a new yes can write it.
        # So "no", then "in the evening" still knows the day and the address.
        if ops == {WriteOp.ADDRESS}:
            return _ask(state, (*lead, TemplateRef("ask_address")))
        if ops == {WriteOp.REATTEMPT}:
            return _ask(state, (*lead, _offer("ask_day_slot", ctx.policy)))
        return _ask(state, (*lead, TemplateRef("ask_what_to_change")))
    if state.pending or state.lifecycle in (Lifecycle.DONE, Lifecycle.WRITING):
        return _ask(state, (*lead, TemplateRef("ask_what_to_change")))
    if state.needs_slot:
        return _ask(state, (*lead, TemplateRef("slot_later")))
    if u.declines_a_time:
        return _ask(state, (*lead, _offer("ask_day_slot", ctx.policy)))
    if state.reason is Reason.REFUSED and WriteOp.RTO in ctx.policy.allowed_ops:
        # "Would you still like to receive it?" "No."
        return _propose(state, (_RETURN,), lead)
    return _ask(state, (*lead, _offer("ask_deliver_or_return", ctx.policy)))


def _after_return(
    state: ConversationState, u: Understanding, asked: frozenset[WriteOp], ctx: DecisionContext
) -> Decision:
    """The courier would still accept other writes after a return, so they are blocked here."""
    if asked - {WriteOp.RTO} or (Intent.DENY in u.intents and not asked):
        return _hand_over(state, HandoverReason.CHANGED_MIND_AFTER_RETURN)
    if state.lifecycle is Lifecycle.WRITING:
        return Decision(state, replies=(TemplateRef("received"),))
    if Intent.ABUSE in u.intents:
        return _close(state)
    state = replace(state, lifecycle=Lifecycle.DONE)
    # An hour, a call or an amount no longer matters after a return.
    fits = u.question in (Question.WHO, Question.CONTENTS)
    answer = (_fixed_answer(u.question, ctx),) if u.question and fits else ()
    return Decision(state, replies=(*answer, TemplateRef("return_already_sent")))


def _close(state: ConversationState) -> Decision:
    """End politely, once. A later request opens the conversation again."""
    if state.lifecycle is Lifecycle.CLOSED:
        return Decision(state)
    closed = replace(state, lifecycle=Lifecycle.CLOSED)
    return Decision(closed, replies=(TemplateRef("abuse_close"),))


def _hand_over(state: ConversationState, reason: HandoverReason, lead: Replies = ()) -> Decision:
    # Writes that are already with the courier finish. An unconfirmed wish is dropped.
    pending = state.pending if state.lifecycle is Lifecycle.WRITING else None
    state = replace(state, lifecycle=Lifecycle.HANDED_OVER, pending=pending)
    return Decision(state, replies=(*lead, TemplateRef("handover")), handover_reason=reason)


# --- writing --------------------------------------------------------------------------


def _with_the_hour(done: Decision, u: Understanding) -> Decision:
    """ "Yes, 6 pm" books the evening that we showed, and hears that no hour is promised."""
    if not (u.names_an_hour and any(write.op is WriteOp.REATTEMPT for write in done.writes)):
        return done
    return replace(done, on_settled=(*done.on_settled, TemplateRef("no_exact_hour")))


def _write(
    state: ConversationState, writes: tuple[WriteIntent, ...], ctx: DecisionContext
) -> Decision:
    """The customer said yes. Say what was done only after the courier confirms it."""
    writing = replace(state, lifecycle=Lifecycle.WRITING, pending=Pending(writes))
    after = settled(writing)
    writing = replace(writing, needs_slot=after.needs_slot)
    done = tuple(map(_done, writes))
    received = (TemplateRef("received"),)
    if not after.needs_slot:
        return Decision(writing, writes, on_settled=done, on_unresolved=received)
    if WriteOp.REATTEMPT in ctx.policy.allowed_ops:
        # An address or payment change does not book a delivery, so offer one.
        question = _ask_next(after, ctx, lead=(), wants_parcel=True).replies
        return Decision(writing, writes, on_settled=(*done, *question), on_unresolved=received)
    return Decision(
        replace(writing, lifecycle=Lifecycle.HANDED_OVER),
        writes,
        on_settled=(*done, TemplateRef("handover")),
        on_unresolved=received,
        handover_reason=HandoverReason.FIX_SAVED_NO_SLOT,
    )


def _opt_out(state: ConversationState, u: Understanding, ctx: DecisionContext) -> Decision:
    """Stop at once. A booking confirmed in the same message still goes first."""
    goodbye = TemplateRef("opted_out")
    if state.pending and _is_yes(state, u, make_plan(state, u, ctx), ctx.policy):
        confirmed = state.pending.writes
        pending: Pending | None = Pending((*confirmed, _STOP))
        unresolved: Replies = (TemplateRef("received_before_stop"), goodbye)
    else:
        confirmed = ()
        pending = state.pending if state.lifecycle in IN_FLIGHT else None
        # Our own block works at once, so the goodbye is true even if the courier is down.
        unresolved = (goodbye,)
    return Decision(
        replace(state, lifecycle=Lifecycle.OPTED_OUT, pending=pending, needs_slot=False),
        writes=(*confirmed, _STOP),
        on_settled=(*map(_done, confirmed), goodbye),
        on_unresolved=unresolved,
    )


# --- when the courier refuses ---------------------------------------------------------


def _refused_after_stop(
    state: ConversationState, op: WriteOp, writes: tuple[WriteIntent, ...]
) -> Decision:
    """Our own block holds either way. An opt-out waiting behind a refused write still goes."""
    state = replace(state, pending=None)
    goodbye = (TemplateRef("opted_out"),)
    if op is WriteOp.OPT_OUT:
        done = tuple(_done(write) for write in writes if write != _STOP)
        return Decision(
            state, replies=(*done, *goodbye), handover_reason=HandoverReason.COURIER_REFUSED
        )
    if _STOP not in writes:
        return Decision(state, handover_reason=HandoverReason.COURIER_REFUSED)
    return Decision(
        state,
        writes=(_STOP,),
        on_settled=goodbye,
        on_unresolved=goodbye,
        handover_reason=HandoverReason.COURIER_REFUSED,
    )


def _pincode_refused(
    state: ConversationState, refused: WriteIntent, key: str, ctx: DecisionContext, lead: Replies
) -> Decision:
    draft = replace(_typed(refused), pincode=None)
    failures = state.pincode_failures + 1
    state = replace(state, facts=replace(state.facts, address=draft), pincode_failures=failures)
    if failures >= ctx.policy.max_pincode_failures:
        return _hand_over(replace(state, pending=None), HandoverReason.PINCODE_FAILURES, lead)
    if refused.said is not None and "pincode" not in refused.said:
        # It is the one from the courier's own record, which we never show.
        return _ask(state, (*lead, TemplateRef("ask_pincode")))
    return _ask(state, (*lead, TemplateRef(key, {"pincode": refused.payload["pincode"]})))


def _typed(write: WriteIntent) -> AddressDraft:
    return AddressDraft(**(write.payload if write.said is None else write.said))


def _day_refused(
    state: ConversationState, refused: WriteIntent, code: str, ctx: DecisionContext, lead: Replies
) -> Decision:
    """Midnight can pass between the offer and the yes, so offer the nearest day again."""
    day, slot = date.fromisoformat(refused.payload["date"]), Slot(refused.payload["slot"])
    offer = nearest_day(day, slot, ctx.now)
    note = f"day_{offer.changed_because}"
    if offer.changed_because is None:
        # Our calendar allows this day and the courier does not. Do not offer it again.
        offer = other_day(day, slot, ctx.now)
        note = "day_sunday" if code == "SUNDAY" else "day_refused"
    booked = (state.facts.on_date, state.facts.slot)
    if offer.slot is None or (offer.date, offer.slot) == booked:
        return _hand_over(replace(state, pending=None), HandoverReason.COURIER_REFUSED, lead)
    return _propose(state, (booking_write(offer.date, offer.slot),), (*lead, TemplateRef(note)))


# --- wording --------------------------------------------------------------------------

_NAMES = {
    WriteOp.ADDRESS: "address",
    WriteOp.PREPAID: "prepaid",
    WriteOp.REATTEMPT: "reattempt",
    WriteOp.RTO: "return",
}


def _proposal(state: ConversationState, writes: tuple[WriteIntent, ...]) -> Replies:
    """One line for each action, then one question for all of them."""
    lines = [TemplateRef(f"detail_{_name(write)}", _shown(write)) for write in writes]
    ops = {write.op for write in writes}
    no_new_address = WriteOp.ADDRESS not in ops and not is_complete(state.facts.address)
    if state.reason is Reason.ADDRESS and WriteOp.REATTEMPT in ops and no_new_address:
        lines.append(TemplateRef("address_unchanged"))
    return (*lines, TemplateRef("confirm"))


def _done(write: WriteIntent) -> TemplateRef:
    return TemplateRef(f"done_{_name(write)}", _shown(write))


def _name(write: WriteIntent) -> str:
    return _NAMES[write.op] if write.said is None else f"{_NAMES[write.op]}_part"


def _shown(write: WriteIntent) -> dict[str, str]:
    """What the customer sees of a write: exactly what the courier will store. Of an address that
    we have completed, only what they gave us: the chat does not repeat the courier's record."""
    if write.op is WriteOp.ADDRESS:
        shown = write.payload if write.said is None else write.said
        parts = [shown.get(name) for name in ("line1", "landmark", "pincode")]
        return {"address": ", ".join(part for part in parts if part)}
    if write.op is WriteOp.REATTEMPT:
        return dict(write.payload)
    return {}
