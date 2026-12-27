"""The numbers of the metrics page. Definitions: section 11 of the design.

Everything is about one group: the conversations whose FIRST message from us went out in the
period. What happened to them later counts too, also after the period. So a rate is always a
part of the same group and can never pass 1.

    contacted            conversations in the group
    answered             the customer wrote something, or spoke in the call
    agreed               they said yes to at least one courier action. A STOP is no yes, and what a
                         person of our team decided is none either
    rescue booked        the courier confirmed a re-attempt in this conversation, and nothing has
                         replaced it since: no return and no later re-attempt in another
                         conversation. It does not mean delivered
    by our team          the part of these bookings that a person of our team made, for example
                         after a phone call. The others had a yes of the customer
    resolved             the courier confirmed a re-attempt, a return or an opt-out
    fixed without slot   the courier confirmed an address or online payment, but no re-attempt
                         and no return
    calls                voice calls that rang, and those that the customer answered
    disputed             the customer says that nobody came. It is their word and no proof
    first message        minutes from the failed attempt to our first message
    within 30 minutes    the share of these times that kept what the client asked for
    time to resolve      minutes from the failed attempt to the first confirmation that resolves

The two times and the share leave out the demo's simulated customers whose failure came with the
courier's sandbox: the sandbox made its time up, so the time since then says nothing about us.

The reason is the one of the failed attempt: the customer may change the topic, the event stays.
"""

import uuid
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any

from pydantic import BaseModel
from sqlalchemy import CTE, Boolean, ColumnElement, and_, case, extract, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from secondknock.clock import IST
from secondknock.contracts import Language, Reason
from secondknock.db.models import Call, LlmCall, SpeechCall, Tenant
from secondknock.metrics.groups import contacted, results
from secondknock.metrics.period import Period
from secondknock.metrics.rates import HOSTING_INR_PER_DAY, MESSAGE_INR

# "Within 30 minutes of the failed attempt, the customer gets a WhatsApp", says the client.
IN_TIME_MINUTES = 30


class CostParts(BaseModel):
    llm: float | None
    messages: float | None
    voice: float | None
    hosting: float | None


class ReasonNumbers(BaseModel):
    reason: Reason
    contacted: int
    rescue_booked: int
    disputed: int


class LanguageNumbers(BaseModel):
    """The language that the customer writes in now."""

    language: Language
    contacted: int
    rescue_booked: int


class DayNumbers(BaseModel):
    """The customers whose first message went out on this Indian day, whenever they booked."""

    day: date
    contacted: int
    rescue_booked: int


class Metrics(BaseModel):
    """None means that there is nothing to count. It is never shown as 0."""

    contacted: int
    answered: int
    agreed: int
    resolved: int
    rescue_booked: int
    rescue_by_team: int
    rescue_booked_rate: float | None
    fixed_without_slot: int
    calls: int
    calls_answered: int
    disputed: int
    median_minutes_to_first_message: float | None
    within_30_minutes_rate: float | None
    median_minutes_to_resolve: float | None
    cost_per_rescue_inr: float | None
    cost_parts: CostParts
    by_reason: list[ReasonNumbers]
    by_language: list[LanguageNumbers]
    # Without the days on which nobody was contacted.
    by_day: list[DayNumbers]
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
    group = contacted(tenant_id, period, brand_id, simulated)
    found = results(tenant_id)
    costs = _llm_costs(tenant_id)
    voice = _calls(tenant_id)
    with_results = group.outerjoin(found, found.c.conversation_id == group.c.conversation_id)
    everyone = func.count()
    booked = func.count().filter(found.c.booked)
    disputed = func.count().filter(group.c.disputed)
    day = func.date(func.timezone(IST.key, group.c.contacted_at))
    first_message = _minutes(group.c.attempted_at, group.c.contacted_at)
    totals = select(
        everyone.label("contacted"),
        # Whoever agreed has answered, also if we lost the message.
        func.count().filter(or_(group.c.answered, found.c.agreed)).label("answered"),
        func.count().filter(found.c.agreed).label("agreed"),
        func.count(found.c.resolved_at).label("resolved"),
        booked.label("booked"),
        func.count().filter(found.c.by_team).label("by_team"),
        func.count()
        .filter(found.c.fixed, found.c.has_slot.is_(False), found.c.returned.is_(False))
        .label("fixed"),
        _median(first_message).label("to_first_message"),
        func.avg(
            case((first_message <= IN_TIME_MINUTES, 1), (first_message > IN_TIME_MINUTES, 0))
        ).label("in_time"),
        _median(_minutes(group.c.attempted_at, found.c.resolved_at)).label("to_resolve"),
        func.coalesce(func.sum(group.c.sent), 0).label("sent"),
        func.coalesce(func.sum(costs.c.cost), 0).label("llm"),
        func.count(voice.c.conversation_id).label("calls"),
        func.count(voice.c.answered_at).label("calls_answered"),
        disputed.label("disputed"),
        func.coalesce(func.sum(voice.c.cost), 0).label("voice"),
        func.coalesce(func.bool_or(group.c.simulated, type_=Boolean), False).label("simulated"),
    ).select_from(
        with_results.outerjoin(costs, costs.c.conversation_id == group.c.conversation_id).outerjoin(
            voice, voice.c.conversation_id == group.c.conversation_id
        )
    )
    by_reason = (
        select(group.c.reason, everyone, booked, disputed)
        .select_from(with_results)
        .group_by(group.c.reason)
        .order_by(everyone.desc(), group.c.reason)
    )
    by_language = (
        select(group.c.language, everyone, booked)
        .select_from(with_results)
        .group_by(group.c.language)
        .order_by(everyone.desc(), group.c.language)
    )
    by_day = select(day, everyone, booked).select_from(with_results).group_by(day).order_by(day)
    async with sessions() as db:
        # All queries see the same moment, so the parts add up to the totals.
        await db.connection(execution_options={"isolation_level": "REPEATABLE READ"})
        total = (await db.execute(totals)).one()
        reasons = (await db.execute(by_reason)).all()
        languages = (await db.execute(by_language)).all()
        days = (await db.execute(by_day)).all()
        share = Decimal(1)
        if brand_id or simulated is not None:
            share = await _share_of_hosting(db, tenant_id, period, total.contacted)
        opened_at = await db.scalar(select(Tenant.created_at).where(Tenant.id == tenant_id))

    parts = {
        "llm": total.llm,
        "messages": total.sent * MESSAGE_INR,
        "voice": total.voice,
        "hosting": _hosting(period, opened_at, today) * share,
    }
    people = total.contacted
    return Metrics(
        contacted=people,
        answered=total.answered,
        agreed=total.agreed,
        resolved=total.resolved,
        rescue_booked=total.booked,
        rescue_by_team=total.by_team,
        rescue_booked_rate=total.booked / people if people else None,
        fixed_without_slot=total.fixed,
        calls=total.calls,
        calls_answered=total.calls_answered,
        disputed=total.disputed,
        median_minutes_to_first_message=_rounded(total.to_first_message, 1),
        within_30_minutes_rate=_rounded(total.in_time, 4),
        median_minutes_to_resolve=_rounded(total.to_resolve, 1),
        cost_per_rescue_inr=(
            _rounded(sum(parts.values()) / total.booked, 4) if total.booked else None
        ),
        cost_parts=CostParts(
            **{name: _rounded(part, 4) if people else None for name, part in parts.items()}
        ),
        by_reason=[
            ReasonNumbers(reason=reason, contacted=count, rescue_booked=rescued, disputed=doubted)
            for reason, count, rescued, doubted in reasons
        ],
        by_language=[
            LanguageNumbers(language=language, contacted=count, rescue_booked=rescued)
            for language, count, rescued in languages
        ],
        by_day=[
            DayNumbers(day=day, contacted=count, rescue_booked=rescued)
            for day, count, rescued in days
        ],
        includes_simulated=total.simulated,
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


def _minutes(start: ColumnElement[Any], end: ColumnElement[Any]) -> ColumnElement[Any]:
    """Without a start or an end the row gives null, which a median and a share leave out. The
    courier's clock can be a little ahead of ours, and that must not give a negative time."""
    minutes = func.greatest(extract("epoch", end - start), 0) / 60
    known = and_(start.is_not(None), end.is_not(None))
    return case((known, minutes))


def _median(minutes: ColumnElement[Any]) -> ColumnElement[Any]:
    return func.percentile_cont(0.5).within_group(minutes)


async def _share_of_hosting(
    db: AsyncSession, tenant_id: uuid.UUID, period: Period, people: int
) -> Decimal:
    """A brand, or the simulated part, carries its share of the conversations."""
    everyone = select(func.count()).select_from(contacted(tenant_id, period))
    total = await db.scalar(everyone) or 0
    return Decimal(people) / total if total else Decimal(0)


def _hosting(period: Period, opened_at: datetime | None, today: date) -> Decimal:
    """For the days that the server has really run: not before the start, not in the future."""
    first = max(period.first, opened_at.astimezone(IST).date()) if opened_at else period.first
    days = (min(period.last, today) - first + timedelta(days=1)).days
    return HOSTING_INR_PER_DAY * max(days, 0)


def _rounded(value: Decimal | float | None, digits: int) -> float | None:
    return None if value is None else round(float(value), digits)
