"""What the desk answers. The screens read exactly these fields."""

from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from pydantic import BaseModel

from secondknock.contracts import Language, Lifecycle, Reason, StaffBasis, WriteOp
from secondknock.db.models import Actor, Author, Holder, OutboxState, Tone, Understood
from secondknock.metrics.flow import Flow
from secondknock.metrics.groups import Outcome


class HeldBy(BaseModel):
    login: str
    me: bool


class LastMessage(BaseModel):
    author: Author
    text: str
    at: datetime


class Booking(BaseModel):
    day: date
    slot: str


class Summary(BaseModel):
    ref: UUID
    awb: str
    brand: str | None
    customer_name: str | None
    city: str | None
    reason: Reason
    language: Language
    lifecycle: Lifecycle
    holder: Holder
    held_by: HeldBy | None
    handover_reason: str | None
    simulated: bool
    outcome: Outcome
    # What the courier has confirmed. Only for a booked one.
    booking: Booking | None
    # Since when a person has to look at it.
    waiting_since: datetime | None
    last_message: LastMessage | None
    last_customer_message: LastMessage | None
    started_at: datetime
    updated_at: datetime


class Counts(BaseModel):
    needs_human: int
    active: int
    done: int


class ConversationPage(BaseModel):
    items: list[Summary]
    next_cursor: str | None
    counts: Counts


class Facts(BaseModel):
    on_date: date | None
    slot: str | None
    line1: str | None
    landmark: str | None
    pincode: str | None
    prepaid: bool
    cancel: bool
    attempt_disputed: bool


class ShipmentView(BaseModel):
    status: str
    payment_mode: str | None
    cod_amount: Decimal | None
    next_attempt_date: date | None
    next_attempt_slot: str | None
    opted_out: bool


class MessageView(LastMessage):
    seq: int
    client_message_id: str | None
    # In the voice call, by the customer or by our voice.
    spoken: bool


class TimelineItem(BaseModel):
    seq: int
    actor: Actor
    kind: str
    at: datetime
    data: dict[str, Any]


class StaffDecision(BaseModel):
    """Who of our team has decided a courier action, and on what ground."""

    login: str
    basis: StaffBasis
    at: datetime


class Receipt(BaseModel):
    """Either the customer has said yes, in their own words, or `staff` has decided it. Never
    both, and the words are null then."""

    decision_id: UUID
    op: WriteOp
    wanted: dict[str, str | None]
    state: OutboxState
    attempts: int
    idempotency_key: UUID
    replayed: bool | None
    error_code: str | None
    confirmation: dict[str, Any] | None
    understood_by: Understood
    staff: StaffDecision | None
    customer_words: str | None
    # They said it in the voice call, so these are the words that the speech service heard.
    spoken: bool
    customer_confirmed_at: datetime | None
    # Null until the courier's own state has proved the write.
    courier_confirmed_at: datetime | None


class Detail(Summary):
    version: int
    facts: Facts
    shipment: ShipmentView
    messages: list[MessageView]
    # True for an extremely long conversation. Then only its newest part is here.
    has_older_messages: bool
    timeline: list[TimelineItem]
    receipts: list[Receipt]
    suggested_reply: str | None


class LatestDecision(BaseModel):
    """A decision that the courier has confirmed completely, from the wish to the proof."""

    ref: UUID
    awb: str
    customer_name: str | None
    language: Language
    simulated: bool
    # What the customer wrote before the yes. The yes itself is on the receipts.
    asked: str | None
    receipts: list[Receipt]


class Waiting(BaseModel):
    """Who needs a person now, from any time."""

    count: int
    longest_since: datetime | None


class Overview(BaseModel):
    first: date
    last: date
    today: Flow
    period: Flow
    waiting: Waiting
    decisions: list[LatestDecision]


class BrandView(BaseModel):
    id: UUID
    name: str
    tone: Tone
    allowed_ops: list[WriteOp]
    languages: list[Language]
    max_reschedules: int
    max_pincode_failures: int


class BrandList(BaseModel):
    items: list[BrandView]


class Tally(BaseModel):
    name: str
    total: int
    passed: int


class EvalResults(BaseModel):
    by_language: list[Tally] = []
    by_outcome: list[Tally] = []


class EvalRunView(BaseModel):
    set_name: str
    approach: str
    code_version: str
    total: int
    passed: int
    results: EvalResults
    finished_at: datetime | None


class Quality(BaseModel):
    items: list[EvalRunView]
