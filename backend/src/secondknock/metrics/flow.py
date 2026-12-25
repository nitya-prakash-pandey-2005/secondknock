"""What became of the failed deliveries of a period, as numbers for one picture.

Every conversation of the group is counted once, at the outcome that it has now. The words mean
what they mean on the metrics page (queries.py), and `booked` is its `rescue_booked`.
"""

import uuid
from decimal import Decimal
from typing import NamedTuple

from pydantic import BaseModel
from sqlalchemy import Boolean, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from secondknock.metrics.groups import Outcome, contacted, outcome, results
from secondknock.metrics.period import Period


class FlowEnd(BaseModel):
    """How many are here now, and how far each of them came before that."""

    outcome: Outcome
    total: int
    # Said yes to a courier action. Not what a person of our team decided.
    agreed: int
    # Answered, but said yes to nothing.
    answered: int
    # Never answered.
    silent: int


class Flow(BaseModel):
    contacted: int
    answered: int
    agreed: int
    # Always every outcome, in the same order. Together they are `contacted`.
    ends: list[FlowEnd]
    # What the parcels with a booking are worth. Null if there is none with a known amount.
    booked_inr: Decimal | None
    includes_simulated: bool


class _Part(NamedTuple):
    outcome: str
    total: int
    agreed: int
    answered: int
    amount: Decimal | None
    simulated: bool


async def read_flow(
    db: AsyncSession, tenant_id: uuid.UUID, period: Period, today: Period
) -> tuple[Flow, Flow]:
    """The flow of the period, and the part of it that began today."""
    group, found = contacted(tenant_id, period), results(tenant_id)
    end = outcome(found, group.c.needs_person, group.c.lifecycle)
    agreed = func.coalesce(found.c.agreed, False)
    is_today = group.c.contacted_at >= today.start
    query = (
        select(
            is_today,
            end,
            func.count(),
            func.count().filter(agreed),
            func.count().filter(or_(group.c.answered, agreed)),
            func.sum(group.c.cod_amount),
            func.bool_or(group.c.simulated, type_=Boolean),
        )
        .select_from(group.outerjoin(found, found.c.conversation_id == group.c.conversation_id))
        .group_by(is_today, end)
    )
    rows = [(row[0], _Part(*row[1:])) for row in await db.execute(query)]
    return _flow([part for _, part in rows]), _flow([part for is_new, part in rows if is_new])


def _flow(parts: list[_Part]) -> Flow:
    ends = {end: FlowEnd(outcome=end, total=0, agreed=0, answered=0, silent=0) for end in Outcome}
    for part in parts:
        end = ends[Outcome(part.outcome)]
        end.total += part.total
        end.agreed += part.agreed
        end.answered += part.answered - part.agreed
        end.silent += part.total - part.answered
    booked = [part.amount for part in parts if part.outcome == Outcome.BOOKED]
    amounts = [amount for amount in booked if amount is not None]
    total = sum(end.total for end in ends.values())
    return Flow(
        contacted=total,
        answered=total - sum(end.silent for end in ends.values()),
        agreed=sum(end.agreed for end in ends.values()),
        ends=list(ends.values()),
        booked_inr=sum(amounts, Decimal(0)) if amounts else None,
        includes_simulated=any(part.simulated for part in parts),
    )
