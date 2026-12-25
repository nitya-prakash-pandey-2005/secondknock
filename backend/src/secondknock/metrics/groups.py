"""Which conversations belong to a period, and where each of them stands.

The metrics page, the overview of the desk and the lines of its list all count with what is
here, so one word means the same number on every screen.
"""

import uuid
from collections.abc import Sequence
from enum import StrEnum

from sqlalchemy import (
    CTE,
    Boolean,
    ColumnElement,
    SQLColumnExpression,
    and_,
    case,
    func,
    literal_column,
    not_,
    or_,
    select,
)
from sqlalchemy.dialects.postgresql import distinct_on

from secondknock.contracts import Lifecycle, WriteOp
from secondknock.db.models import (
    Author,
    ConfirmedDecision,
    Conversation,
    Message,
    NdrEvent,
    NdrSource,
    OutboxState,
    OutboxWrite,
    Shipment,
)
from secondknock.metrics.period import Period

_RESOLVING = (WriteOp.REATTEMPT, WriteOp.RTO, WriteOp.OPT_OUT)
_FIXING = (WriteOp.ADDRESS, WriteOp.PREPAID)

# The reason stays while the bot talks again, until somebody or a booking has settled the case.
# The values are part of the SQL text. Only then can Postgres see that its partial index fits.
NEEDS_PERSON = or_(
    Conversation.lifecycle == literal_column("'handed_over'"),
    Conversation.holder == literal_column("'human'"),
    Conversation.handover_reason.is_not(None),
)
# The customer says that nobody came. It is their word and no proof.
DISPUTED = func.coalesce(Conversation.facts["attempt_disputed"].as_boolean(), False)


class Outcome(StrEnum):
    """Where a conversation stands. Each one is in exactly one of these.

    What the courier has confirmed counts more than the state of the talk: a booked parcel stays
    booked while a person looks at the conversation. The desk marks such a case beside it.
    """

    BOOKED = "booked"  # the same as "rescue booked" of the metrics
    RETURNED = "returned"
    NEEDS_PERSON = "needs_person"
    ONLINE_PAYMENT = "online_payment"  # no cash any more, but no new day yet
    STOPPED = "stopped"
    CLOSED = "closed"  # it is over, and none of the above came of it
    OPEN = "open"


def contacted(
    tenant_id: uuid.UUID,
    period: Period,
    brand_id: uuid.UUID | None = None,
    simulated: bool | None = None,
) -> CTE:
    """One row for each conversation whose first message from us is in the period."""
    ours = Message.author != Author.CUSTOMER
    talk = (
        select(
            Message.conversation_id,
            func.min(Message.created_at).filter(ours).label("contacted_at"),
            # What our voice says in a call is no message on WhatsApp.
            func.count().filter(ours, Message.call_id.is_(None)).label("sent"),
            func.bool_or(Message.author == Author.CUSTOMER, type_=Boolean).label("answered"),
        )
        .where(Message.tenant_id == tenant_id)
        .group_by(Message.conversation_id)
        .subquery()
    )
    made_up = and_(Conversation.simulated, NdrEvent.source == NdrSource.POLL)
    query = (
        select(
            Conversation.id.label("conversation_id"),
            Conversation.simulated,
            Conversation.language,
            Conversation.lifecycle,
            NEEDS_PERSON.label("needs_person"),
            DISPUTED.label("disputed"),
            Shipment.cod_amount,
            func.coalesce(NdrEvent.reason, Conversation.reason).label("reason"),
            case((made_up, None), else_=NdrEvent.attempted_at).label("attempted_at"),
            talk.c.contacted_at,
            talk.c.sent,
            talk.c.answered,
        )
        .join(talk, talk.c.conversation_id == Conversation.id)
        .join(
            Shipment,
            and_(
                Shipment.tenant_id == Conversation.tenant_id,
                Shipment.id == Conversation.shipment_id,
            ),
        )
        .outerjoin(
            NdrEvent,
            and_(
                NdrEvent.tenant_id == Conversation.tenant_id,
                NdrEvent.id == Conversation.ndr_event_id,
            ),
        )
        .where(
            Conversation.tenant_id == tenant_id,
            talk.c.contacted_at >= period.start,
            talk.c.contacted_at < period.end,
        )
    )
    if brand_id:
        query = query.where(Shipment.brand_id == brand_id)
    if simulated is not None:
        query = query.where(Conversation.simulated.is_(simulated))
    return query.cte("contacted")


def results(tenant_id: uuid.UUID, shipment_ids: Sequence[uuid.UUID] | None = None) -> CTE:
    """What was agreed to and what the courier confirmed in each conversation. Only a settled
    write proves something. `shipment_ids`: look at the conversations of these alone."""
    op = OutboxWrite.op
    # Decided by a person of our team. That is no yes of the customer.
    by_team = ConfirmedDecision.user_id.is_not(None)
    wanted = [OutboxWrite.tenant_id == tenant_id]
    if shipment_ids is not None:
        wanted.append(OutboxWrite.shipment_id.in_(shipment_ids))
    confirmed = OutboxWrite.state == OutboxState.SETTLED
    # Only a return cancels a booking: the courier keeps it after a new address, online payment or
    # an opt-out. The writes of a shipment go one at a time in this order. It can be in two
    # conversations, and then only the later one counts.
    last = (
        select(OutboxWrite.seq)
        .where(*wanted, confirmed, op.in_((WriteOp.REATTEMPT, WriteOp.RTO)))
        .ext(distinct_on(OutboxWrite.shipment_id))
        .order_by(OutboxWrite.shipment_id, OutboxWrite.seq.desc())
        .subquery()
    )

    def any_of(*conditions: ColumnElement[bool]) -> ColumnElement[bool]:
        return func.bool_or(and_(*conditions), type_=Boolean)

    return (
        select(
            OutboxWrite.conversation_id,
            func.min(OutboxWrite.finished_at)
            .filter(confirmed, op.in_(_RESOLVING))
            .label("resolved_at"),
            any_of(last.c.seq.is_not(None), op == WriteOp.REATTEMPT).label("booked"),
            any_of(last.c.seq.is_not(None), op == WriteOp.REATTEMPT, by_team).label("by_team"),
            any_of(confirmed, op == WriteOp.REATTEMPT).label("has_slot"),
            any_of(confirmed, op == WriteOp.RTO).label("returned"),
            any_of(confirmed, op.in_(_FIXING)).label("fixed"),
            any_of(confirmed, op == WriteOp.PREPAID).label("online_payment"),
            # A STOP is no agreement.
            any_of(op != WriteOp.OPT_OUT, not_(by_team)).label("agreed"),
        )
        .outerjoin(last, last.c.seq == OutboxWrite.seq)
        .outerjoin(
            ConfirmedDecision,
            and_(
                ConfirmedDecision.tenant_id == OutboxWrite.tenant_id,
                ConfirmedDecision.id == OutboxWrite.decision_id,
            ),
        )
        .where(*wanted)
        .group_by(OutboxWrite.conversation_id)
        .cte("results")
    )


def outcome(
    found: CTE, needs_person: ColumnElement[bool], lifecycle: SQLColumnExpression[str]
) -> ColumnElement[str]:
    """`found` comes from `results` by an outer join: without a row, nothing is confirmed."""
    return case(
        (found.c.booked, Outcome.BOOKED),
        (found.c.returned, Outcome.RETURNED),
        (needs_person, Outcome.NEEDS_PERSON),
        (found.c.online_payment, Outcome.ONLINE_PAYMENT),
        (lifecycle == Lifecycle.OPTED_OUT, Outcome.STOPPED),
        (lifecycle.in_((Lifecycle.DONE, Lifecycle.CLOSED)), Outcome.CLOSED),
        else_=Outcome.OPEN,
    )
