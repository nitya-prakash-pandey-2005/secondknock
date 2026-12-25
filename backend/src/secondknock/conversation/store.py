"""What the engine reads and saves. Every function runs inside a transaction of the caller.

Whoever changes a conversation locks its row first, and only then touches anything else. So two
messages, a timer and the worker line up there.
"""

import uuid
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date, datetime
from typing import Any

from sqlalchemy import Text, any_, exists, func, or_, select
from sqlalchemy.dialects.postgresql import ARRAY, insert
from sqlalchemy.ext.asyncio import AsyncSession

from secondknock.contracts import (
    AddressDraft,
    AddressPart,
    BrandPolicy,
    ConversationState,
    DecisionContext,
    Facts,
    Language,
    Lifecycle,
    Pending,
    PincodeStatus,
    Reason,
    Slot,
    TemplateRef,
    Tone,
    Understanding,
    WriteIntent,
    WriteOp,
)
from secondknock.db.models import (
    Actor,
    Author,
    Brand,
    Call,
    CallState,
    Channel,
    ConfirmedDecision,
    Conversation,
    Holder,
    Message,
    NdrEvent,
    OptOut,
    OptOutScope,
    OutboxState,
    OutboxWrite,
    Shipment,
    Tenant,
    TimelineEvent,
)
from secondknock.decisions.state import IN_FLIGHT
from secondknock.outbox.store import UNFINISHED, Trouble
from secondknock.replies.render import render_message
from secondknock.tms.remarks import wrong_part

type Refs = Sequence[TemplateRef]

# The one message after STOP. Nothing else may follow it.
CLOSING = "opted_out"
# The timeline is kept for ever, so only these values of a reply go into it.
_PUBLIC_PARAMS = frozenset({"date", "slot"})


class UnknownConversation(Exception):
    """There is no such conversation on this channel."""


@dataclass(frozen=True, slots=True)
class Arrival:
    """A stored message of the customer."""

    message_id: uuid.UUID
    tenant_id: uuid.UUID
    conversation_id: str
    seq: int


@dataclass(frozen=True, slots=True)
class Said:
    """One message of ours, with the approved replies that it is made of. A value that is
    personal is only in the text: in `refs` it is hidden."""

    text: str
    refs: tuple[TemplateRef, ...]


# --- the conversation row ----------------------------------------------------------------


async def lock(
    session: AsyncSession, conversation_id: str, channel: Channel | None = None
) -> Conversation:
    query = (
        select(Conversation)
        .where(Conversation.id == conversation_id)
        # "NO KEY": the outbox adds timeline events meanwhile, and those point to this row.
        .with_for_update(key_share=True)
        .execution_options(populate_existing=True)
    )
    if channel:
        query = query.where(Conversation.channel == channel)
    row = await session.scalar(query)
    if row is None:
        raise UnknownConversation
    return row


async def read_state(session: AsyncSession, row: Conversation) -> ConversationState:
    facts, pending = row.facts, row.pending
    on_date, slot = facts.get("on_date"), facts.get("slot")
    state = ConversationState(
        lifecycle=Lifecycle(row.lifecycle),
        reason=Reason(row.reason),
        language=Language(row.language),
        facts=Facts(
            on_date=date.fromisoformat(on_date) if on_date else None,
            slot=Slot(slot) if slot else None,
            address=AddressDraft(facts.get("line1"), facts.get("landmark"), facts.get("pincode")),
            wrong_part=AddressPart(part) if (part := facts.get("wrong_part")) else None,
            rest_is_right=facts.get("rest_is_right", False),
            another_place=facts.get("another_place", False),
            prepaid=facts.get("prepaid", False),
            cancel=facts.get("cancel", False),
            attempt_disputed=facts.get("attempt_disputed", False),
        ),
        pending=_read_pending(pending) if pending else None,
        pincode_failures=row.pincode_failures,
        reschedules=row.reschedules,
        needs_slot=row.needs_slot,
        not_understood=row.not_understood,
    )
    # They may have said STOP in another conversation.
    if state.lifecycle is not Lifecycle.OPTED_OUT and await is_blocked(session, row):
        in_flight = state.pending if state.lifecycle in IN_FLIGHT else None
        state = replace(state, lifecycle=Lifecycle.OPTED_OUT, pending=in_flight)
    return state


def _read_pending(pending: Mapping[str, Any]) -> Pending:
    return Pending(
        tuple(
            WriteIntent(WriteOp(write["op"]), write["payload"], write.get("said"))
            for write in pending["writes"]
        )
    )


def pending_decision(row: Conversation) -> uuid.UUID | None:
    """The decision that `pending` belongs to, or None while it is only a proposal."""
    decision_id = (row.pending or {}).get("decision_id")
    return uuid.UUID(decision_id) if decision_id else None


def write_state(
    row: Conversation,
    state: ConversationState,
    writes: Sequence[WriteIntent] = (),
    decision_id: uuid.UUID | None = None,
) -> None:
    pending: dict[str, Any] | None = None
    if state.pending:
        owner = pending_decision(row) if state.lifecycle in IN_FLIGHT else None
        if writes and state.pending.writes == tuple(writes):
            owner = decision_id
        pending = {
            "decision_id": str(owner) if owner else None,
            "writes": [
                {"op": write.op.value, "payload": dict(write.payload)}
                | ({"said": dict(write.said)} if write.said is not None else {})
                for write in state.pending.writes
            ],
        }
    facts = state.facts
    row.pending = pending
    row.facts = {
        "on_date": facts.on_date.isoformat() if facts.on_date else None,
        "slot": facts.slot.value if facts.slot else None,
        "line1": facts.address.line1,
        "landmark": facts.address.landmark,
        "pincode": facts.address.pincode,
        "wrong_part": facts.wrong_part.value if facts.wrong_part else None,
        "rest_is_right": facts.rest_is_right,
        "another_place": facts.another_place,
        "prepaid": facts.prepaid,
        "cancel": facts.cancel,
        "attempt_disputed": facts.attempt_disputed,
    }
    row.lifecycle = state.lifecycle.value
    row.reason = state.reason.value
    row.language = state.language.value
    row.pincode_failures = state.pincode_failures
    row.reschedules = state.reschedules
    row.needs_slot = state.needs_slot
    row.not_understood = state.not_understood
    row.version = (row.version or 0) + 1


async def policy_of(session: AsyncSession, brand_id: uuid.UUID | None) -> BrandPolicy:
    brand = await session.get(Brand, brand_id) if brand_id else None
    if brand is None:
        return BrandPolicy()
    return BrandPolicy(
        allowed_ops=frozenset(map(WriteOp, brand.allowed_ops)),
        languages=frozenset(map(Language, brand.languages)),
        tone="warm" if brand.tone == "warm" else "neutral",
        max_reschedules=brand.max_reschedules,
        max_pincode_failures=brand.max_pincode_failures,
    )


async def context_of(
    session: AsyncSession, row: Conversation, now: datetime, pincode: PincodeStatus
) -> DecisionContext:
    shipment = await session.get_one(Shipment, row.shipment_id)
    policy = await policy_of(session, shipment.brand_id)
    event = await session.get(NdrEvent, row.ndr_event_id) if row.ndr_event_id else None
    return DecisionContext(
        now=now,
        city=shipment.city or "",
        policy=policy,
        pincode=pincode,
        courier_address=AddressDraft(shipment.line1, shipment.landmark, shipment.pincode),
        wrong_part=wrong_part(Reason(event.reason), event.remark) if event else None,
        cod_amount=shipment.cod_amount,
        payment_mode=shipment.payment_mode,
        brand=shipment.brand_name,
    )


# --- what the customer wrote -------------------------------------------------------------


async def find_repeat(
    session: AsyncSession, row: Conversation, text: str, client_message_id: str | None
) -> Arrival | None:
    """The stored message that this one repeats.

    With an ID from the sender that is certain. Without one, the same words count as a repeat
    only while the first is still being worked on: that is a sender who gave up waiting.
    """
    query = select(Message).where(
        Message.conversation_id == row.id, Message.author == Author.CUSTOMER
    )
    if client_message_id is not None:
        found = await session.scalar(query.where(Message.client_message_id == client_message_id))
        return _arrival(found) if found else None
    latest = await session.scalar(query.order_by(Message.seq.desc()).limit(1))
    if latest is None or latest.text != text:
        return None
    unread = await session.scalar(select(_not_read(latest.id)))
    return _arrival(latest) if unread or await _being_written(session, latest) else None


async def _being_written(session: AsyncSession, message: Message) -> bool:
    taken_back_by = ConfirmedDecision.replies["withdrawn"]["by"].astext
    open_decision = exists().where(
        or_(ConfirmedDecision.message_id == message.id, taken_back_by == str(message.id)),
        ConfirmedDecision.waiting_told_at.is_(None),
        OutboxWrite.decision_id == ConfirmedDecision.id,
        OutboxWrite.reported_at.is_(None),
    )
    return bool(await session.scalar(select(open_decision)))


async def add_customer_message(
    session: AsyncSession,
    row: Conversation,
    text: str,
    client_message_id: str | None,
    call_id: uuid.UUID | None = None,
) -> Arrival:
    """With `call_id`, if they said it in that call."""
    message = await _add_message(
        session,
        row,
        Author.CUSTOMER,
        text,
        client_message_id=client_message_id,
        call_id=call_id,
    )
    note(session, row, Actor.CUSTOMER, "message_received", message_id=message.id)
    return _arrival(message)


def _arrival(message: Message) -> Arrival:
    return Arrival(message.id, message.tenant_id, message.conversation_id, message.seq)


def _not_read(message_id: Any) -> Any:
    read = exists().where(
        TimelineEvent.message_id == message_id, TimelineEvent.kind == "message_read"
    )
    return ~read


def mark_read(
    session: AsyncSession, row: Conversation, message_id: uuid.UUID, u: Understanding | None = None
) -> None:
    """The message has been acted on. Until this is saved, whoever comes next acts on it."""
    data: dict[str, Any] = {}
    if u:
        data = {"understood_by": u.source, "intents": sorted(u.intents)}
    actor = Actor.BOT if u else Actor.SYSTEM
    note(session, row, actor, "message_read", data, message_id=message_id)


async def next_unread(
    session: AsyncSession, conversation_id: str, up_to: int | None = None
) -> Message | None:
    query = (
        select(Message)
        .where(
            Message.conversation_id == conversation_id,
            Message.author == Author.CUSTOMER,
            _not_read(Message.id),
        )
        .order_by(Message.seq)
        .limit(1)
    )
    if up_to is not None:
        query = query.where(Message.seq <= up_to)
    return await session.scalar(query)


async def last_message(session: AsyncSession, conversation_id: str) -> Message | None:
    query = (
        select(Message)
        .where(Message.conversation_id == conversation_id)
        .order_by(Message.seq.desc())
        .limit(1)
    )
    return await session.scalar(query)


async def unanswered(session: AsyncSession, row: Conversation) -> Sequence[Message]:
    """What the customer has written since the last word of the bot or of a person."""
    answered = (
        select(func.coalesce(func.max(Message.seq), 0))
        .where(Message.conversation_id == row.id, Message.author != Author.CUSTOMER)
        .scalar_subquery()
    )
    query = (
        select(Message)
        .where(Message.conversation_id == row.id, Message.seq > answered)
        .order_by(Message.seq)
    )
    return (await session.scalars(query)).all()


async def is_unread(session: AsyncSession, message_id: uuid.UUID) -> bool:
    return bool(await session.scalar(select(_not_read(message_id))))


async def has_proposed_since(session: AsyncSession, message: Message) -> bool:
    """True if we asked for a yes to something new after this message came in.

    Late news about an older yes is not a question. Nor is a reminder, but none is sent while a
    message is unread.
    """
    ours = exists().where(
        Message.conversation_id == message.conversation_id,
        Message.author == Author.BOT,
        Message.seq > message.seq,
        _template_keys().contains(["confirm"]),
    )
    return bool(await session.scalar(select(ours)))


async def earlier_texts(session: AsyncSession, message: Message, count: int) -> tuple[str, ...]:
    query = (
        select(Message.text)
        .where(
            Message.conversation_id == message.conversation_id,
            Message.author == Author.CUSTOMER,
            Message.seq < message.seq,
        )
        .order_by(Message.seq.desc())
        .limit(count)
    )
    return tuple(reversed((await session.scalars(query)).all()))


# --- what we say -------------------------------------------------------------------------


async def say(
    session: AsyncSession,
    row: Conversation,
    refs: Refs,
    *,
    reply_to: uuid.UUID | None,
    late: bool = False,
    while_held: bool = False,
) -> bool:
    """Save one message to the customer. The only way for the bot to say anything.

    `late` marks news about a yes for which we had to say "not confirmed yet". `while_held` is
    for news about what the person has done who holds the conversation. Else we stay silent then.
    """
    if not refs:
        return False
    is_closing = any(ref.key == CLOSING for ref in refs)
    if await is_blocked(session, row) and (
        not is_closing or await _has_said(session, row, CLOSING)
    ):
        return False
    if row.holder == Holder.HUMAN and not is_closing and not while_held:
        return False
    call_id = await _active_call(session, row)
    # What the voice says is recorded, in one wording only.
    tone: Tone = "neutral" if call_id else await _tone_of(session, row)
    message = await _add_message(
        session,
        row,
        Author.BOT,
        render_message(refs, Language(row.language), tone),
        template_key="+".join(ref.key for ref in refs),
        call_id=call_id,
    )
    data = {
        "reply_to": str(reply_to) if reply_to else None,
        "late": late,
        "replies": [{"key": ref.key, "params": _public(ref.params)} for ref in refs],
    }
    note(session, row, Actor.BOT, "message_sent", data, message_id=message.id)
    return True


async def _tone_of(session: AsyncSession, row: Conversation) -> Tone:
    shipment = await session.get_one(Shipment, row.shipment_id)
    return (await policy_of(session, shipment.brand_id)).tone


async def _active_call(session: AsyncSession, row: Conversation) -> uuid.UUID | None:
    """While a call is going on, the voice says everything that the bot has to say."""
    query = select(Call.id).where(Call.conversation_id == row.id, Call.state == CallState.ACTIVE)
    return await session.scalar(query)


def _public(params: Mapping[str, str]) -> dict[str, str]:
    return {k: v if k in _PUBLIC_PARAMS else "[HIDDEN]" for k, v in params.items()}


def _template_keys() -> Any:
    return func.string_to_array(Message.template_key, "+", type_=ARRAY(Text))


async def _has_said(session: AsyncSession, row: Conversation, key: str) -> bool:
    said = exists().where(
        Message.conversation_id == row.id,
        Message.author == Author.BOT,
        any_(_template_keys()) == key,
    )
    return bool(await session.scalar(select(said)))


async def has_reminded(session: AsyncSession, row: Conversation) -> bool:
    return await _has_said(session, row, "reminder") or await _has_said(
        session, row, "reminder_slot"
    )


async def has_promised_person(session: AsyncSession, row: Conversation) -> bool:
    """True if they have written since the last handover, and we told them that a person will
    answer. Once is enough."""
    query = (
        select(TimelineEvent.kind)
        .where(
            TimelineEvent.conversation_id == row.id,
            TimelineEvent.kind.in_(("handed_over", "person_promised")),
        )
        .order_by(TimelineEvent.seq.desc())
        .limit(1)
    )
    return await session.scalar(query) == "person_promised"


async def last_question(session: AsyncSession, conversation_id: str) -> tuple[TemplateRef, ...]:
    """Our latest message as references, without anything personal in it."""
    query = (
        select(TimelineEvent.data)
        .where(
            TimelineEvent.conversation_id == conversation_id,
            TimelineEvent.kind == "message_sent",
            TimelineEvent.actor == Actor.BOT,
        )
        .order_by(TimelineEvent.seq.desc())
        .limit(1)
    )
    return _refs_in(await session.scalar(query))


def _refs_in(data: Mapping[str, Any] | None) -> tuple[TemplateRef, ...]:
    return tuple(TemplateRef(ref["key"], ref["params"]) for ref in (data or {}).get("replies", ()))


async def last_said(session: AsyncSession, conversation_id: str) -> tuple[Said, ...]:
    """Our latest message, or nothing if there is none."""
    query = (
        select(Message.text, TimelineEvent.data)
        .join(TimelineEvent, TimelineEvent.message_id == Message.id)
        .where(
            Message.conversation_id == conversation_id,
            Message.author == Author.BOT,
            TimelineEvent.kind == "message_sent",
        )
        .order_by(Message.seq.desc())
        .limit(1)
    )
    return tuple(Said(text, _refs_in(data)) for text, data in await session.execute(query))


async def answers_to(session: AsyncSession, arrival: Arrival) -> tuple[Said, ...]:
    """What the customer has to read now: our answers to this message, and late news about an
    earlier one that they have not seen, because nobody asked us since."""
    previous = (
        select(func.coalesce(func.max(Message.seq), 0))
        .where(
            Message.conversation_id == arrival.conversation_id,
            Message.author == Author.CUSTOMER,
            Message.seq < arrival.seq,
        )
        .scalar_subquery()
    )
    sent = TimelineEvent.data
    query = (
        select(Message.text, sent)
        .join(TimelineEvent, TimelineEvent.message_id == Message.id)
        .where(
            Message.conversation_id == arrival.conversation_id,
            TimelineEvent.kind == "message_sent",
            or_(
                sent["reply_to"].astext == str(arrival.message_id),
                sent["late"].as_boolean() & (Message.seq > previous),
            ),
        )
        .order_by(Message.seq)
    )
    return tuple(Said(text, _refs_in(data)) for text, data in await session.execute(query))


async def heard_before(
    session: AsyncSession, conversation_id: str, client_message_id: str
) -> Message | None:
    """What was understood of the same words before, if the answer got lost on its way."""
    query = select(Message).where(
        Message.conversation_id == conversation_id,
        Message.author == Author.CUSTOMER,
        Message.client_message_id == client_message_id,
    )
    return await session.scalar(query)


async def bot_texts(session: AsyncSession, conversation_id: str) -> tuple[str, ...]:
    query = (
        select(Message.text)
        .where(Message.conversation_id == conversation_id, Message.author == Author.BOT)
        .order_by(Message.seq)
    )
    return tuple(await session.scalars(query))


async def has_customer_spoken(session: AsyncSession, row: Conversation) -> bool:
    spoken = exists().where(Message.conversation_id == row.id, Message.author == Author.CUSTOMER)
    return bool(await session.scalar(select(spoken)))


async def has_client_message(
    session: AsyncSession, row: Conversation, client_message_id: str
) -> bool:
    known = exists().where(
        Message.conversation_id == row.id, Message.client_message_id == client_message_id
    )
    return bool(await session.scalar(select(known)))


async def _add_message(
    session: AsyncSession, row: Conversation, author: Author, text: str, **values: Any
) -> Message:
    message = Message(
        id=uuid.uuid4(),
        tenant_id=row.tenant_id,
        conversation_id=row.id,
        author=author.value,
        text=text,
        **values,
    )
    session.add(message)
    await session.flush()
    return message


async def add_human_message(
    session: AsyncSession, row: Conversation, user_id: uuid.UUID, text: str, client_message_id: str
) -> None:
    message = await _add_message(
        session, row, Author.HUMAN, text, user_id=user_id, client_message_id=client_message_id
    )
    note(session, row, Actor.HUMAN, "message_sent", message_id=message.id, user_id=user_id)


# --- STOP --------------------------------------------------------------------------------


async def is_blocked(session: AsyncSession, row: Conversation) -> bool:
    """True if this person, or this shipment, must not be messaged."""
    return await blocked_since(session, row) is not None


async def blocked_since(session: AsyncSession, row: Conversation) -> datetime | None:
    """When they said STOP. Read every time: it may have come in another conversation."""
    shipment = await session.get_one(Shipment, row.shipment_id)
    targets = [OptOut.shipment_id == shipment.id]
    if shipment.phone_hash:
        targets.append(OptOut.phone_hash == shipment.phone_hash)
    query = select(func.min(OptOut.created_at))
    return await session.scalar(query.where(OptOut.tenant_id == row.tenant_id, or_(*targets)))


async def block(
    session: AsyncSession, row: Conversation, *, by_person: uuid.UUID | None = None
) -> None:
    """`by_person`: the user to whom the customer said it, and who wrote it down here."""
    tenant = await session.get_one(Tenant, row.tenant_id)
    shipment = await session.get_one(Shipment, row.shipment_id)
    # Without a phone number we cannot recognise the person, so block what we can.
    person = tenant.opt_out_scope == OptOutScope.PERSON and shipment.phone_hash is not None
    await session.execute(
        insert(OptOut)
        .values(
            id=uuid.uuid4(),
            tenant_id=row.tenant_id,
            scope=(OptOutScope.PERSON if person else OptOutScope.SHIPMENT).value,
            phone_hash=shipment.phone_hash if person else None,
            shipment_id=None if person else shipment.id,
            conversation_id=row.id,
        )
        .on_conflict_do_nothing()
    )
    actor = Actor.HUMAN if by_person else Actor.CUSTOMER
    note(session, row, actor, "opted_out", user_id=by_person)


# --- decisions ---------------------------------------------------------------------------


def refs_to_json(refs: Iterable[TemplateRef]) -> list[dict[str, Any]]:
    return [{"key": ref.key, "params": dict(ref.params)} for ref in refs]


def saved_refs(saved: ConfirmedDecision, name: str) -> tuple[TemplateRef, ...]:
    return tuple(TemplateRef(ref["key"], ref["params"]) for ref in saved.replies[name])


async def untold_decisions(session: AsyncSession, row: Conversation) -> list[ConfirmedDecision]:
    """Decisions without a result, whose customer has not heard anything yet."""
    query = (
        select(ConfirmedDecision)
        .where(
            ConfirmedDecision.conversation_id == row.id,
            ConfirmedDecision.waiting_told_at.is_(None),
            _unreported(ConfirmedDecision.id),
        )
        .order_by(ConfirmedDecision.created_at)
    )
    return list(await session.scalars(query))


def _unreported(decision_id: Any) -> Any:
    return exists().where(OutboxWrite.decision_id == decision_id, OutboxWrite.reported_at.is_(None))


async def has_open_decision(session: AsyncSession, conversation_id: str) -> bool:
    """True if a yes is still being written, or if its result has not been applied yet."""
    found = exists().where(
        OutboxWrite.conversation_id == conversation_id, OutboxWrite.reported_at.is_(None)
    )
    return bool(await session.scalar(select(found)))


async def open_ops(session: AsyncSession, conversation_id: str) -> frozenset[WriteOp]:
    """What is still being written, and what was taken back without a result so far."""
    query = select(OutboxWrite.op).where(
        OutboxWrite.conversation_id == conversation_id,
        OutboxWrite.reported_at.is_(None),
        or_(OutboxWrite.state.in_(UNFINISHED), OutboxWrite.error_code == Trouble.WITHDRAWN),
    )
    return frozenset(map(WriteOp, await session.scalars(query)))


async def unreported_ops(session: AsyncSession, conversation_id: str) -> frozenset[WriteOp]:
    """What the customer has agreed to, and has not heard the result of."""
    query = select(OutboxWrite.op).where(
        OutboxWrite.conversation_id == conversation_id, OutboxWrite.reported_at.is_(None)
    )
    return frozenset(map(WriteOp, await session.scalars(query)))


async def note_withdrawal(
    session: AsyncSession,
    decision_ids: Collection[uuid.UUID],
    message_id: uuid.UUID,
    now: datetime,
    *,
    for_good: bool,
    is_answer: bool,
) -> None:
    """Remember which message took these decisions back. The latest message counts.

    With `is_answer`, their result is the answer to that message. Without it, the customer hears
    something else first, and does not wait for the result.
    """
    query = select(ConfirmedDecision).where(ConfirmedDecision.id.in_(decision_ids))
    for saved in await session.scalars(query):
        withdrawn = {"by": str(message_id), "for_good": for_good}
        saved.replies = {**saved.replies, "withdrawn": withdrawn}
        saved.waiting_told_at = None if is_answer else (saved.waiting_told_at or now)


def answered_message(saved: ConfirmedDecision) -> uuid.UUID | None:
    """The message to which the result of this decision is the answer. None if a person has
    decided it, and the customer has not taken it back."""
    withdrawn = saved.replies.get("withdrawn")
    return uuid.UUID(withdrawn["by"]) if withdrawn else saved.message_id


def is_withdrawn_for_good(saved: ConfirmedDecision) -> bool:
    return bool(saved.replies.get("withdrawn", {}).get("for_good"))


async def confirmed_booking(session: AsyncSession, row: Conversation) -> tuple[date, Slot] | None:
    """The booking that the courier confirmed last, from our copy of the shipment."""
    shipment = await session.get_one(Shipment, row.shipment_id)
    day, slot = shipment.next_attempt_date, shipment.next_attempt_slot
    if shipment.status != "REATTEMPT_SCHEDULED" or day is None or slot not in list(Slot):
        return None
    return day, Slot(slot)


async def writes_of(session: AsyncSession, decision_id: uuid.UUID) -> Sequence[OutboxWrite]:
    query = (
        select(OutboxWrite)
        .where(OutboxWrite.decision_id == decision_id)
        .order_by(OutboxWrite.position)
    )
    return (await session.scalars(query)).all()


async def note_confirmed(
    session: AsyncSession, row: Conversation, writes: Iterable[OutboxWrite]
) -> None:
    """Keep our copy of the shipment in step with what the courier confirmed."""
    shipment = await session.get_one(Shipment, row.shipment_id)
    for write in writes:
        if write.state != OutboxState.SETTLED:
            continue
        payload = write.payload
        match WriteOp(write.op):
            case WriteOp.ADDRESS:
                shipment.line1 = payload["line1"]
                shipment.landmark = payload.get("landmark")
                shipment.pincode = payload["pincode"]
            case WriteOp.PREPAID:
                shipment.payment_mode = (write.confirmation or {}).get("payment_mode")
            case WriteOp.REATTEMPT:
                shipment.status = "REATTEMPT_SCHEDULED"
                shipment.next_attempt_date = date.fromisoformat(payload["date"])
                shipment.next_attempt_slot = payload["slot"]
            case WriteOp.RTO:
                shipment.status = "RTO_CONFIRMED"
            case WriteOp.OPT_OUT:
                shipment.opted_out = True


# --- the timeline ------------------------------------------------------------------------


def note(
    session: AsyncSession,
    row: Conversation,
    actor: Actor,
    kind: str,
    data: dict[str, Any] | None = None,
    **links: uuid.UUID | None,
) -> None:
    """Add an event. It can never be changed or deleted, so it gets no personal text.

    Every message has one too, so here the desk learns that something is new. Not `now()`: that is
    when the transaction began, and one that waited for the lock would turn the time back.
    """
    row.updated_at = func.clock_timestamp()
    session.add(
        TimelineEvent(
            tenant_id=row.tenant_id,
            shipment_id=row.shipment_id,
            conversation_id=row.id,
            actor=actor.value,
            kind=kind,
            data=data or {},
            **links,
        )
    )
