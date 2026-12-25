"""The story of a parcel: every failed attempt, and every other conversation about it.

The conversation itself has only its own events. Who opens it wants to know what happened before:
what the driver met at the door, what was agreed then, and which of us did what.
"""

import uuid
from collections import defaultdict
from datetime import datetime

from fastapi import APIRouter, Request
from pydantic import BaseModel
from sqlalchemy import and_, select

from secondknock.api import desk_store as store
from secondknock.api.console import Viewer, _not_found, _sessions, _timeline_item
from secondknock.api.desk_models import TimelineItem
from secondknock.contracts import Lifecycle, Reason
from secondknock.db.models import Conversation, NdrEvent, TimelineEvent, User
from secondknock.desk_privacy import View
from secondknock.tms.remarks import Remark

# A parcel gets a few attempts. An evaluator may play the same one many times.
MOST_CONVERSATIONS = 10
MOST_EVENTS = 1_000

router = APIRouter(prefix="/api/console")


class FailedAttempt(BaseModel):
    # Null: the courier has not said when, or which attempt it was.
    at: datetime | None
    number: int | None
    reason: Reason
    # What the driver noted, as one of our names. Null: nothing, or nothing that we know.
    remark: Remark | None
    noticed_at: datetime


class OtherConversation(BaseModel):
    ref: uuid.UUID
    started_at: datetime
    ended_at: datetime | None
    lifecycle: Lifecycle
    timeline: list[TimelineItem]


class PersonOfEvent(BaseModel):
    """Who of our team did what the event with this number says."""

    seq: int
    login: str


class Story(BaseModel):
    """All lists begin with the oldest. The events of the conversation itself are in `Detail`."""

    attempts: list[FailedAttempt]
    others: list[OtherConversation]
    people: list[PersonOfEvent]


@router.get("/conversations/{ref}/story")
async def story(ref: uuid.UUID, request: Request, who: Viewer) -> Story:
    async with _sessions(request)() as db:
        case = await store.find_case(db, who.tenant_id, ref)
        if case is None:
            raise _not_found()
        tenant_id, shipment_id = who.tenant_id, case.shipment.id
        attempts = await db.scalars(
            select(NdrEvent)
            .where(NdrEvent.tenant_id == tenant_id, NdrEvent.shipment_id == shipment_id)
            .order_by(NdrEvent.attempted_at.asc().nulls_last(), NdrEvent.created_at)
        )
        newest_first = await db.scalars(
            select(Conversation)
            .where(
                Conversation.tenant_id == tenant_id,
                Conversation.shipment_id == shipment_id,
                Conversation.id != case.row.id,
            )
            .order_by(Conversation.created_at.desc())
            .limit(MOST_CONVERSATIONS)
        )
        others = newest_first.all()[::-1]
        ids = [case.row.id, *(row.id for row in others)]
        found = await db.execute(
            select(TimelineEvent, User.login)
            .outerjoin(
                User,
                and_(User.tenant_id == TimelineEvent.tenant_id, User.id == TimelineEvent.user_id),
            )
            .where(TimelineEvent.tenant_id == tenant_id, TimelineEvent.conversation_id.in_(ids))
            .order_by(TimelineEvent.seq.desc())
            .limit(MOST_EVENTS)
        )
        events = found.all()[::-1]
    view = View(who.role)
    by_conversation: dict[str | None, list[TimelineItem]] = defaultdict(list)
    for event, _ in events:
        by_conversation[event.conversation_id].append(_timeline_item(event))
    return Story(
        attempts=[
            FailedAttempt(
                at=attempt.attempted_at,
                number=attempt.attempt_no,
                reason=Reason(attempt.reason),
                remark=Remark(attempt.remark) if attempt.remark else None,
                noticed_at=attempt.created_at,
            )
            for attempt in attempts
        ],
        others=[
            OtherConversation(
                ref=row.ref,
                started_at=row.created_at,
                ended_at=row.closed_at,
                lifecycle=Lifecycle(row.lifecycle),
                timeline=by_conversation[row.id],
            )
            for row in others
        ],
        people=[
            PersonOfEvent(seq=event.seq, login=view.name(login) or "")
            for event, login in events
            if login
        ],
    )
