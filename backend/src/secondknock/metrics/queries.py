"""The numbers of the metrics page. Definitions: section 11 of the design.

Everything is about one group: the conversations whose FIRST message from us went out in the
period. What happened to them later counts too, also after the period. So a rate is always a
part of the same group and can never pass 1.

    contacted            conversations in the group
    rescue booked        the courier confirmed a re-attempt in this conversation, and nothing has
                         replaced it since: no return and no later re-attempt in another
                         conversation. It does not mean delivered
    resolved             the courier confirmed a re-attempt, a return or an opt-out
    fixed without slot   the courier confirmed an address or online payment, but no re-attempt
                         and no return
    calls                voice calls that rang, and those that the customer answered
    first message        minutes from the failed attempt to our first message
    time to resolve      minutes from the failed attempt to the first confirmation that resolves

The two times leave out the demo's simulated customers whose failure came with the courier's
sandbox: the sandbox made its time up, so the time since then says nothing about us.

The reason is the one of the failed attempt: the customer may change the topic, the event stays.
"""

import uuid
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any

from pydantic import BaseModel
from sqlalchemy import CTE, Boolean, ColumnElement, and_, case, extract, func, select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from secondknock.clock import IST
from secondknock.contracts import Reason, WriteOp
from secondknock.db.models import (
    Author,
    Call,
    Conversation,
    LlmCall,
    Message,
    NdrEvent,
    NdrSource,
    OutboxState,
    OutboxWrite,
    Shipment,
    SpeechCall,
    Tenant,
)
from secondknock.metrics.period import Period
from secondknock.metrics.rates import HOSTING_INR_PER_DAY, MESSAGE_INR

_RESOLVING = (WriteOp.REATTEMPT, WriteOp.RTO, WriteOp.OPT_OUT)
_FIXING = (WriteOp.ADDRESS, WriteOp.PREPAID)


class CostParts(BaseModel):
    llm: float | None
    messages: float | None
    voice: float | None
    hosting: float | None


class ReasonNumbers(BaseModel):
    reason: Reason
    contacted: int
    rescue_booked: int


class Metrics(BaseModel):
    """None means that there is nothing to count. It is never shown as 0."""

    contacted: int
    resolved: int
    rescue_booked: int
    rescue_booked_rate: float | None
    fixed_without_slot: int
    calls: int
    calls_answered: int
    median_minutes_to_first_message: float | None
    median_minutes_to_resolve: float | None
    cost_per_rescue_inr: float | None
    cost_parts: CostParts
    by_reason: list[ReasonNumbers]
    includes_simulated: bool


async def read_metrics(
    sessions: async_sessionmaker[AsyncSession],
    tenant_id: uuid.UUID,
    period: Period,
    today: date,
    *,
    brand_id: uuid.UUID | None = None,
    simulated: bool | None = None,
) -> Metrics:
    group = _contacted(tenant_id, period, brand_id, simulated)
    results = _results(tenant_id)
    costs = _llm_costs(tenant_id)
    voice = _calls(tenant_id)
    with_results = group.outerjoin(results, results.c.conversation_id == group.c.conversation_id)
    booked = func.count().filter(results.c.booked)
    totals = select(
        func.count().label("contacted"),
        func.count(results.c.resolved_at).label("resolved"),
        booked.label("booked"),
        func.count()
        .filter(results.c.fixed, results.c.has_slot.is_(False), results.c.returned.is_(False))
        .label("fixed"),
        _median_minutes(group.c.attempted_at, group.c.contacted_at).label("to_first_message"),
        _median_minutes(group.c.attempted_at, results.c.resolved_at).label("to_resolve"),
        func.coalesce(func.sum(group.c.sent), 0).label("sent"),
        func.coalesce(func.sum(costs.c.cost), 0).label("llm"),
        func.count(voice.c.conversation_id).label("calls"),
        func.count(voice.c.answered_at).label("calls_answered"),
        func.coalesce(func.sum(voice.c.cost), 0).label("voice"),
        func.coalesce(func.bool_or(group.c.simulated, type_=Boolean), False).label("simulated"),
    ).select_from(
        with_results.outerjoin(costs, costs.c.conversation_id == group.c.conversation_id).outerjoin(
            voice, voice.c.conversation_id == group.c.conversation_id
        )
    )
    by_reason = (
        select(group.c.reason, func.count(), booked)
        .select_from(with_results)
        .group_by(group.c.reason)
        .order_by(func.count().desc(), group.c.reason)
    )
    async with sessions() as db:
        # All queries see the same moment, so the parts add up to the totals.
        await db.connection(execution_options={"isolation_level": "REPEATABLE READ"})
        found = (await db.execute(totals)).one()
        reasons = (await db.execute(by_reason)).all()
        share = Decimal(1)
        if brand_id or simulated is not None:
            share = await _share_of_hosting(db, tenant_id, period, found.contacted)
        opened_at = await db.scalar(select(Tenant.created_at).where(Tenant.id == tenant_id))

    parts = {
        "llm": found.llm,
        "messages": found.sent * MESSAGE_INR,
        "voice": found.voice,
        "hosting": _hosting(period, opened_at, today) * share,
    }
    contacted = found.contacted
    return Metrics(
        contacted=contacted,
        resolved=found.resolved,
        rescue_booked=found.booked,
        rescue_booked_rate=found.booked / contacted if contacted else None,
        fixed_without_slot=found.fixed,
        calls=found.calls,
        calls_answered=found.calls_answered,
        median_minutes_to_first_message=_rounded(found.to_first_message, 1),
        median_minutes_to_resolve=_rounded(found.to_resolve, 1),
        cost_per_rescue_inr=(
            _rounded(sum(parts.values()) / found.booked, 4) if found.booked else None
        ),
        cost_parts=CostParts(
            **{name: _rounded(part, 4) if contacted else None for name, part in parts.items()}
        ),
        by_reason=[
            ReasonNumbers(reason=reason, contacted=total, rescue_booked=rescued)
            for reason, total, rescued in reasons
        ],
        includes_simulated=found.simulated,
    )


def _contacted(
    tenant_id: uuid.UUID,
    period: Period,
    brand_id: uuid.UUID | None = None,
    simulated: bool | None = None,
) -> CTE:
    """One row for each conversation whose first message from us is in the period."""
    ours = (
        select(
            Message.conversation_id,
            func.min(Message.created_at).label("contacted_at"),
            # What our voice says in a call is no message on WhatsApp.
            func.count().filter(Message.call_id.is_(None)).label("sent"),
        )
        .where(Message.tenant_id == tenant_id, Message.author != Author.CUSTOMER)
        .group_by(Message.conversation_id)
        .subquery()
    )
    made_up = and_(Conversation.simulated, NdrEvent.source == NdrSource.POLL)
    query = (
        select(
            Conversation.id.label("conversation_id"),
            Conversation.simulated,
            func.coalesce(NdrEvent.reason, Conversation.reason).label("reason"),
            case((made_up, None), else_=NdrEvent.attempted_at).label("attempted_at"),
            ours.c.contacted_at,
            ours.c.sent,
        )
        .join(ours, ours.c.conversation_id == Conversation.id)
        .outerjoin(
            NdrEvent,
            and_(
                NdrEvent.tenant_id == Conversation.tenant_id,
                NdrEvent.id == Conversation.ndr_event_id,
            ),
        )
        .where(
            Conversation.tenant_id == tenant_id,
            ours.c.contacted_at >= period.start,
            ours.c.contacted_at < period.end,
        )
    )
    if brand_id:
        query = query.join(
            Shipment,
            and_(
                Shipment.tenant_id == Conversation.tenant_id,
                Shipment.id == Conversation.shipment_id,
            ),
        ).where(Shipment.brand_id == brand_id)
    if simulated is not None:
        query = query.where(Conversation.simulated.is_(simulated))
    return query.cte("contacted")


def _results(tenant_id: uuid.UUID) -> CTE:
    """What the courier confirmed in each conversation. Any other state proves nothing."""
    op = OutboxWrite.op
    confirmed = (OutboxWrite.tenant_id == tenant_id, OutboxWrite.state == OutboxState.SETTLED)
    # Only a return cancels a booking: the courier keeps it after a new address, online payment or
    # an opt-out. The writes of a shipment go one at a time in this order. It can be in two
    # conversations, and then only the later one counts.
    last = (
        select(OutboxWrite.seq)
        .where(*confirmed, op.in_((WriteOp.REATTEMPT, WriteOp.RTO)))
        .ext(distinct_on(OutboxWrite.shipment_id))
        .order_by(OutboxWrite.shipment_id, OutboxWrite.seq.desc())
        .subquery()
    )
    is_last = last.c.seq.is_not(None)
    return (
        select(
            OutboxWrite.conversation_id,
            func.min(OutboxWrite.finished_at).filter(op.in_(_RESOLVING)).label("resolved_at"),
            func.bool_or(and_(is_last, op == WriteOp.REATTEMPT), type_=Boolean).label("booked"),
            func.bool_or(op == WriteOp.REATTEMPT, type_=Boolean).label("has_slot"),
            func.bool_or(op == WriteOp.RTO, type_=Boolean).label("returned"),
            func.bool_or(op.in_(_FIXING), type_=Boolean).label("fixed"),
        )
        .outerjoin(last, last.c.seq == OutboxWrite.seq)
        .where(*confirmed)
        .group_by(OutboxWrite.conversation_id)
        .cte("results")
    )


def _llm_costs(tenant_id: uuid.UUID) -> CTE:
    return (
        select(LlmCall.conversation_id, func.sum(LlmCall.cost_inr).label("cost"))
        .where(LlmCall.tenant_id == tenant_id, LlmCall.conversation_id.is_not(None))
        .group_by(LlmCall.conversation_id)
        .cte("llm_costs")
    )


def _calls(tenant_id: uuid.UUID) -> CTE:
    """The one call of a conversation, and what it cost to recognise the speech in it."""
    spent = (
        select(SpeechCall.call_id, func.sum(SpeechCall.cost_inr).label("cost"))
        .where(SpeechCall.tenant_id == tenant_id)
        .group_by(SpeechCall.call_id)
        .subquery()
    )
    return (
        select(Call.conversation_id, Call.answered_at, spent.c.cost)
        .outerjoin(spent, spent.c.call_id == Call.id)
        .where(Call.tenant_id == tenant_id)
        .cte("voice_calls")
    )


def _median_minutes(start: ColumnElement[Any], end: ColumnElement[Any]) -> ColumnElement[Any]:
    """Without a start or an end the row gives null, which a median leaves out. The courier's
    clock can be a little ahead of ours, and that must not give a negative time."""
    minutes = func.greatest(extract("epoch", end - start), 0) / 60
    known = and_(start.is_not(None), end.is_not(None))
    return func.percentile_cont(0.5).within_group(case((known, minutes)))


async def _share_of_hosting(
    db: AsyncSession, tenant_id: uuid.UUID, period: Period, contacted: int
) -> Decimal:
    """A brand, or the simulated part, carries its share of the conversations."""
    everyone = select(func.count()).select_from(_contacted(tenant_id, period))
    total = await db.scalar(everyone) or 0
    return Decimal(contacted) / total if total else Decimal(0)


def _hosting(period: Period, opened_at: datetime | None, today: date) -> Decimal:
    """For the days that the server has really run: not before the start, not in the future."""
    first = max(period.first, opened_at.astimezone(IST).date()) if opened_at else period.first
    days = (min(period.last, today) - first + timedelta(days=1)).days
    return HOSTING_INR_PER_DAY * max(days, 0)


def _rounded(value: Decimal | float | None, digits: int) -> float | None:
    return None if value is None else round(float(value), digits)
