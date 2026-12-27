"""From one customer message to its meaning: rules first, the LLM only for what is left.

Order: STOP, then anything that may hold an address, then the rules, then one LLM call on
masked text. The LLM is a helper. If it fails, or finds nothing, the reading of the rules
stands, and that already asks the customer to be clearer.
"""

import logging
import re
from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from datetime import date, datetime, time

from secondknock.clock import IST, SystemClock
from secondknock.contracts import (
    AddressDraft,
    Aside,
    Intent,
    Language,
    Question,
    Slot,
    TemplateRef,
    Understanding,
    WriteOp,
)
from secondknock.replies.render import render_message
from secondknock.safety.guard import BlockRule, UnsafeOutbound, assert_safe
from secondknock.safety.masking import KnownValues, mask
from secondknock.understanding.address import bare_house_number, must_stay_local
from secondknock.understanding.agreement import (
    Agreement,
    agreement,
    is_our_booking_question,
    time_words,
)
from secondknock.understanding.answers import (
    Shown,
    may_mean_cash,
    says_yes,
    sends_it_either_way,
    wants_the_opposite,
    what_we_showed,
)
from secondknock.understanding.asides import insists_on_cash
from secondknock.understanding.dates import DateOffer, resolve
from secondknock.understanding.language import detect_language
from secondknock.understanding.latin import in_known_spelling, names_two_parts_of_the_day
from secondknock.understanding.llm import LlmEvent, LlmProvider
from secondknock.understanding.llm_answer import NOT_UNDERSTOOD, limit_powers
from secondknock.understanding.llm_ledger import LlmLedger
from secondknock.understanding.other_day import with_the_day_meant
from secondknock.understanding.rules import understand_by_rules
from secondknock.understanding.second_look import look_again
from secondknock.understanding.short_answers import in_full
from secondknock.understanding.times import MONTHS
from secondknock.understanding.words import fold, split_words
from secondknock.understanding.yes import without_a_polite_ji

log = logging.getLogger(__name__)

_MESSAGES_CHECKED_TOGETHER = 3
# The rules are strict, so what they did find stays true when something else was unclear.
_KEPT_FROM_RULES = frozenset({Intent.HUMAN, Intent.ATTEMPT_DISPUTED, Intent.DISCOUNT_DEMAND})
# The only template values that say nothing about the customer.
_PUBLIC_PARAMS = frozenset({"date", "slot"})


@dataclass(frozen=True, slots=True)
class MessageContext:
    """What the engine knows when a message arrives."""

    known: KnownValues
    # Conversation language, used to write the question in the prompt.
    language: Language
    # `expects_address(state)`: the message then stays on our server.
    expecting_address: bool
    # The customer's messages before this one, oldest first, as they typed them.
    earlier: Sequence[str] = field(default=(), repr=False)
    # Our last reply. References and not text, because the text may show a new address.
    question: Sequence[TemplateRef] = field(default=(), repr=False)
    # The date in India, to complete "23 December". None: the real date.
    today: date | None = None


async def understand(
    text: str, context: MessageContext, provider: LlmProvider, ledger: LlmLedger
) -> Understanding:
    full = _in_full(text, context.expecting_address, context.question)
    return _in_their_words(text, full, await _understand(full, context, provider, ledger))


def _in_full(text: str, expecting_address: bool, question: Sequence[TemplateRef]) -> str:
    """What they mean beside our question, in the spelling that the rules know."""
    # First the days: "two days later" counts from the day that we showed, not from today.
    text = with_the_day_meant(text, question)
    return in_full(in_known_spelling(text, question, expecting_address=expecting_address), question)


def _in_their_words(text: str, full: str, read: Understanding) -> Understanding:
    """ "2-4" that we read as "2 se 4 baje" does not make an English talk Hinglish."""
    return read if full == text else replace(read, language=detect_language(text))


async def _understand(
    text: str, context: MessageContext, provider: LlmProvider, ledger: LlmLedger
) -> Understanding:
    rules, agreed = _look_for_a_yes(
        text, context.expecting_address, context.today, context.question
    )
    if agreed is Agreement.PLAIN:
        return rules
    if Intent.OPT_OUT in rules.intents:
        return rules
    # The best that we can do without the LLM.
    ours = _second_look(text, rules, context.expecting_address, context.today, context.question)
    if must_stay_local(text, context.expecting_address):
        return ours
    if not rules.needs_clarification and agreed is Agreement.NONE:
        return ours

    try:
        answer = await _ask_llm(text, context, provider, ledger)
    except UnsafeOutbound as blocked:
        log.warning(LlmEvent.TEXT_BLOCKED, extra={"rule": blocked.rule})
        await provider.note_blocked(ledger)
        return ours
    except Exception:
        # Without the error: its text could hold the customer's words.
        log.error(LlmEvent.FAILED)
        return ours
    if agreed is Agreement.LIKELY and _confirms(answer, rules, context):
        return _as_yes(rules)
    if answer.intents == NOT_UNDERSTOOD.intents and answer.question is None:
        return ours
    if rules.day or rules.on_date:
        # The rules read the original text. The LLM saw it with clock times hidden.
        answer = replace(answer, day=rules.day, on_date=rules.on_date)
    return limit_powers(
        replace(
            answer,
            intents=answer.intents | (rules.intents & _KEPT_FROM_RULES),
            slot=rules.slot or answer.slot,
            language=rules.language,
            question=rules.question or answer.question,
        ),
        keep_date=True,
    )


def _confirms(answer: Understanding, rules: Understanding, context: MessageContext) -> bool:
    """The LLM sees a yes too, and no day or slot that is neither the customer's nor ours.

    It often repeats the day from our question, and that is no other wish.
    """
    shown_day, shown_slot = _shown_time(context.question)
    midnight = datetime.combine(context.today, time(), IST) if context.today else None
    day_fits = answer.day in (None, rules.day) or (
        answer.day is not None
        and shown_day is not None
        and midnight is not None
        and resolve(answer.day, None, midnight) == DateOffer(shown_day, None)
    )
    return (
        answer.llm_calls_it_a_yes
        and day_fits
        and answer.on_date in (None, rules.on_date, shown_day)
        and answer.slot in (None, rules.slot, shown_slot)
    )


def _shown_time(question: Sequence[TemplateRef]) -> tuple[date | None, Slot | None]:
    for ref in question:
        if ref.key == "detail_reattempt":
            return date.fromisoformat(ref.params["date"]), Slot(ref.params["slot"])
    return None, None


def read_with_rules(
    text: str, expecting_address: bool, today: date | None, question: Sequence[TemplateRef]
) -> Understanding:
    """The rules, and for the answer to "Shall I book this?" a closer look for a yes."""
    full = _in_full(text, expecting_address, question)
    rules, agreed = _look_for_a_yes(full, expecting_address, today, question)
    if agreed is not Agreement.PLAIN:
        rules = _second_look(full, rules, expecting_address, today, question)
    return _in_their_words(text, full, rules)


def _second_look(
    text: str,
    rules: Understanding,
    expecting_address: bool,
    today: date | None,
    question: Sequence[TemplateRef],
) -> Understanding:
    today = today or SystemClock().now().date()
    read = look_again(text, rules, today, question, expecting_address)
    read = _with_what_they_keep(text, read, what_we_showed(question))
    return _with_the_cash(text, read, what_we_showed(question))


_KEEPS_IT = re.compile(
    r"(?<!dont think )(?<!don t think )(?<!\S)"
    r"(?:i|we) ?(?:will|ll|would like to|want to) (?:just )?keep"
    r" (?:it|this|the (?:parcel|order|item|product))(?!\S)"
)


def _with_what_they_keep(text: str, read: Understanding, shown: Shown | None) -> Understanding:
    """ "Changed my mind, I'll keep it", after "Shall we send it back?". A return cannot be undone,
    so it needs a message that does not speak against it."""
    if shown is None or WriteOp.RTO not in shown.ops or Intent.CANCEL not in read.intents:
        return read
    if not _KEEPS_IT.search(" ".join(split_words(fold(text).replace("'", " ")))):
        return read
    keeps = read.intents - {Intent.CANCEL, Intent.CONFIRM, Intent.UNKNOWN} | {Intent.DENY}
    return replace(read, intents=keeps, needs_clarification=False)


# Beside these the rest of the message counts more than how they pay.
_MORE_THAN_CASH = frozenset({Intent.OPT_OUT, Intent.HUMAN, Intent.CANCEL})


def _with_the_cash(text: str, read: Understanding, shown: Shown | None) -> Understanding:
    """ "No no, cash is fine. Friday evening" after we offered to change it to online payment."""
    if shown is None or WriteOp.PREPAID not in shown.ops or read.intents & _MORE_THAN_CASH:
        return read
    if read.question not in (None, Question.THANKS):
        return read
    if not (insists_on_cash(text) or wants_the_opposite(text, shown)):
        return read
    no = read.intents - {Intent.CONFIRM, Intent.UNKNOWN, Intent.PREPAID} | {Intent.DENY}
    is_unsure = read.needs_clarification and Intent.RESCHEDULE in read.intents
    return replace(read, intents=no, aside=Aside.CASH, needs_clarification=is_unsure)


def _look_for_a_yes(
    text: str, expecting_address: bool, today: date | None, question: Sequence[TemplateRef]
) -> tuple[Understanding, Agreement]:
    rules = understand_by_rules(text, expecting_address, today)
    shown = what_we_showed(question)
    if rules.aside and not (shown and WriteOp.PREPAID in shown.ops):
        # "Haan, baad mein batata hoon" agrees to nothing. "Cash" refuses an online payment, so
        # there the question decides.
        return rules, Agreement.NONE
    if house := _only_a_house_number(text, rules, question):
        address = AddressDraft(line1=house)
        return replace(
            rules,
            intents=frozenset({Intent.ADDRESS}),
            source="local_address",
            address=address,
            needs_clarification=False,
        ), Agreement.NONE
    if _is_a_known_yes(text, rules, today, question):
        return _only_yes(rules), Agreement.PLAIN
    if rules.slot is None and names_two_parts_of_the_day(text):
        # "Tomorrow evening is fine and morning" leaves open which one.
        rest = rules.intents - {Intent.CONFIRM}
        unclear = rules.needs_clarification or not rest
        rules = replace(rules, intents=rest or NOT_UNDERSTOOD.intents, needs_clarification=unclear)
        return rules, Agreement.NONE
    if shown:
        rules, is_settled = _without_a_loose_yes(text, rules, shown)
        if is_settled:
            return rules, Agreement.NONE
    if Intent.CONFIRM in rules.intents or not is_our_booking_question(question):
        return rules, Agreement.NONE
    if time := time_words(text):
        # "Kal shaam final" has a day, but the rules do not trust it beside unknown words. The
        # decision must see it, to compare it with the day that we have shown.
        alone = understand_by_rules(time, False, today)
        if not (alone.day or alone.on_date or alone.slot):
            return rules, Agreement.NONE
        read = replace(rules, day=alone.day, on_date=alone.on_date, slot=alone.slot)
    else:
        read = rules
    agreed = agreement(without_a_polite_ji(text), read)
    if agreed is Agreement.PLAIN:
        read = _as_yes(read)
    return (rules if agreed is Agreement.NONE else read), agreed


_ASKS_FOR_THE_HOUSE = frozenset({"open_address_house", "ask_only_house"})


def _only_a_house_number(
    text: str, rules: Understanding, question: Sequence[TemplateRef]
) -> str | None:
    """ "302" is a house only right after we have asked for one."""
    if _ASKS_FOR_THE_HOUSE.isdisjoint(ref.key for ref in question):
        return None
    if rules.address or rules.day or rules.on_date or rules.slot or rules.question:
        return None
    return bare_house_number(text)


# These say what the customer wants, and none of it fits a yes.
_NEVER_BESIDE_A_YES = frozenset(
    {Intent.DISCOUNT_DEMAND, Intent.HUMAN, Intent.ATTEMPT_DISPUTED, Intent.ABUSE}
)


def _is_a_known_yes(
    text: str, rules: Understanding, today: date | None, question: Sequence[TemplateRef]
) -> bool:
    shown = what_we_showed(question)
    if shown is None or rules.intents & _NEVER_BESIDE_A_YES:
        return False
    if rules.question not in (None, Question.THANKS):
        return False
    return says_yes(without_a_polite_ji(text), shown, today or SystemClock().now().date())


def _without_a_loose_yes(
    text: str, read: Understanding, shown: Shown
) -> tuple[Understanding, bool]:
    """A return cannot be undone, and an online payment changes how they pay.

    So a yes to these must fit the question. The second value is True if we know enough.
    """
    if read.intents & _NEVER_BESIDE_A_YES or read.question not in (None, Question.THANKS):
        return read, False
    if WriteOp.RTO in shown.ops and sends_it_either_way(text):
        # "Yes, send it" may mean back to the seller, or to the customer. So we ask once more.
        return replace(read, intents=NOT_UNDERSTOOD.intents, needs_clarification=True), True
    if wants_the_opposite(text, shown):
        no = read.intents - {Intent.CONFIRM, Intent.UNKNOWN} | {Intent.DENY}
        return replace(read, intents=no, needs_clarification=False), True
    returns = WriteOp.RTO in shown.ops and Intent.CANCEL not in read.intents
    pays = WriteOp.PREPAID in shown.ops and Intent.PREPAID not in read.intents
    if not (returns or (pays and may_mean_cash(text))):
        return read, False
    if Intent.CONFIRM not in read.intents:
        # `agreement` may not find one either.
        return read, pays
    rest = read.intents - {Intent.CONFIRM}
    return replace(read, intents=rest or NOT_UNDERSTOOD.intents, needs_clarification=not rest), True


def _only_yes(read: Understanding) -> Understanding:
    """The message repeats what we showed, so nothing in it is a new wish."""
    return replace(
        read,
        intents=frozenset({Intent.CONFIRM}) | (read.intents & {Intent.OPT_OUT}),
        source="rule",
        day=None,
        on_date=None,
        slot=None,
        address=None,
        needs_clarification=False,
        question=None,
    )


def _as_yes(read: Understanding) -> Understanding:
    # "Koi dikkat nahi" sounds like a no, and `agreement` has checked that there is none.
    unsaid = {Intent.DENY, Intent.UNKNOWN, Intent.OFF_TOPIC}
    return replace(
        read, intents=(read.intents - unsaid) | {Intent.CONFIRM}, needs_clarification=False
    )


async def _ask_llm(
    text: str, context: MessageContext, provider: LlmProvider, ledger: LlmLedger
) -> Understanding:
    masked = _safe_to_send(text, context.earlier, context.known)
    question = _question(context.question, context.language)
    # Limited here too, so that the safety rule does not depend on how a provider is written.
    answer = await provider.extract(masked, question, context.language, ledger)
    return limit_powers(answer, keep_date=_names_month_of(answer.on_date, text))


def _names_month_of(on_date: date | None, text: str) -> bool:
    """Believe a date from the LLM only if the customer typed that month."""
    months = {MONTHS.get(word) for word in split_words(fold(text))}
    return on_date is not None and on_date.month in months


def _safe_to_send(text: str, earlier: Sequence[str], known: KnownValues) -> str:
    """Return the masked message, or raise UnsafeOutbound.

    A phone number can be split over messages. Each message is masked alone and the results
    are checked together. The raw text would be blocked after every order number or phone
    number, although masking hides those safely.
    """
    masked = mask(text, known)
    assert_safe(masked, known)

    recent = [*earlier[1 - _MESSAGES_CHECKED_TOGETHER :], text]
    alone = [mask(message, known) for message in recent]
    assert_safe("\n".join(alone), known)
    # "9000000" is hidden alone, and "012" is too short to be hidden. Only together are they
    # a phone number, so look for one that appears when the raw messages are joined.
    together = mask("\n".join(recent), known)
    if together.count("[PHONE]") > sum(message.count("[PHONE]") for message in alone):
        raise UnsafeOutbound(BlockRule.DIGITS)
    return masked


def _question(refs: Sequence[TemplateRef], language: Language) -> str:
    """Our last reply as text, without the customer's address or pincode."""
    hidden = [
        replace(
            ref,
            params={k: v if k in _PUBLIC_PARAMS else "[HIDDEN]" for k, v in ref.params.items()},
        )
        for ref in refs
    ]
    return render_message(hidden, language)
