"""The operations desk: watch conversations, take one over, see the numbers.

The browser knows a conversation only by its `ref`. The conversation ID never leaves the server,
because whoever has it can write as the customer. `desk_privacy` decides what a reader sees.

Nothing here changes a conversation. Taking over, giving back and writing go through the engine.
"""

import logging
import uuid
from collections.abc import AsyncIterator, Iterable
from datetime import date, timedelta
from enum import StrEnum
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from secondknock.api import desk_store as store
from secondknock.api.access import RouteClock, SignedIn, require
from secondknock.api.desk_models import (
    Booking,
    BrandList,
    BrandView,
    ConversationPage,
    Counts,
    Detail,
    EvalResults,
    EvalRunView,
    Facts,
    HeldBy,
    LastMessage,
    LatestDecision,
    MessageView,
    Overview,
    Quality,
    Receipt,
    ShipmentView,
    StaffDecision,
    Summary,
    TimelineItem,
    Waiting,
)
from secondknock.api.desk_store import Case, Cursor, Filters, Line
from secondknock.api.desk_suggestion import suggested_reply
from secondknock.api.errors import ApiError
from secondknock.contracts import Language, Lifecycle, Reason, WriteOp
from secondknock.conversation.engine import (
    LONGEST_STORED,
    Engine,
    NotYours,
    OptedOut,
    clean,
)
from secondknock.db.models import (
    Author,
    Brand,
    ConfirmedDecision,
    EvalRun,
    Message,
    OutboxState,
    OutboxWrite,
    Role,
    TimelineEvent,
    Tone,
)
from secondknock.desk_privacy import View, asks_for_address, masked_words, without_secrets
from secondknock.ingest.intake import shown_name
from secondknock.metrics.export import export_lines
from secondknock.metrics.flow import read_flow
from secondknock.metrics.groups import Outcome
from secondknock.metrics.period import EARLIEST, LATEST, Period
from secondknock.metrics.queries import Metrics, read_metrics
from secondknock.safety.masking import KnownValues
from secondknock.safety.promises import find_promises

PAGE_SIZE = 50
_DEFAULT_DAYS = 7
_LATEST_DECISIONS = 6
# The parts of an address wherever we keep one: facts, proposals, courier actions.
_ADDRESS_PARTS = ("line1", "landmark", "pincode")
# What an entry may show. A later module may add something private to its own entries, so a
# name that is not on this list stays out.
_EVENT_DATA = frozenset(
    {"op", "code", "reason", "attempt", "attempts", "may_have_happened", "confirmation"}
    | {"courier", "understood_by", "intents", "late"}
    | {"asked_by", "outcome", "seconds", "turns", "basis"}
)

_log = logging.getLogger(__name__)

router = APIRouter(prefix="/api/console")

type Viewer = Annotated[SignedIn, Depends(require(Role.VIEWER))]
type Agent = Annotated[SignedIn, Depends(require(Role.AGENT))]
type Admin = Annotated[SignedIn, Depends(require(Role.ADMIN))]


class ConsoleEvent(StrEnum):
    BRAND_CHANGED = "brand_changed"
    EXPORTED = "actions_exported"


# --- the list ----------------------------------------------------------------------------


@router.get("/conversations")
async def conversations(
    request: Request,
    who: Viewer,
    clock: RouteClock,
    status: Lifecycle | None = None,
    reason: Reason | None = None,
    language: Language | None = None,
    brand_id: uuid.UUID | None = None,
    needs_human: bool | None = None,
    outcome: Outcome | None = None,
    disputed: bool = False,
    first: Annotated[date | None, Query(alias="from", ge=EARLIEST, le=LATEST)] = None,
    awb: Annotated[str | None, Query(max_length=40)] = None,
    cursor: Annotated[str | None, Query(max_length=200)] = None,
) -> ConversationPage:
    """`outcome` and `from` choose like the overview: by the day of our first message."""
    try:
        after = Cursor.decode(cursor) if cursor else None
    except ValueError:
        raise ApiError(422, "bad_cursor", "Please load the list again.") from None
    filters = Filters(
        status=status,
        needs_human=needs_human,
        outcome=outcome,
        disputed=disputed,
        contacted=_until_today(first, clock.now().date()) if outcome or first else None,
        reason=reason,
        language=language,
        brand_id=brand_id,
        awb=clean(awb).strip() if awb else None,
    )
    async with _sessions(request)() as db:
        found = await store.find_page(db, who.tenant_id, filters, after, PAGE_SIZE)
        counted = await store.count(db, who.tenant_id, filters)
        cases, more = found[:PAGE_SIZE], len(found) > PAGE_SIZE
        beside = await store.lines(db, who.tenant_id, cases)
    return ConversationPage(
        items=[_summary(case, beside[case.row.id], who) for case in cases if case.row.id in beside],
        next_cursor=_place(cases[-1]).encode() if more else None,
        counts=Counts(needs_human=counted.needs_human, active=counted.active, done=counted.done),
    )


def _until_today(first: date | None, today: date) -> Period:
    return Period(min(first or EARLIEST, today), today)


def _place(case: Case) -> Cursor:
    return Cursor(case.row.updated_at, case.row.ref, store.needs_person(case.row))


def _summary(case: Case, line: Line, who: SignedIn) -> Summary:
    row, shipment = case.row, case.shipment
    view = View(who.role, _known(case))

    def shown(message: Message | None) -> LastMessage | None:
        if message is None:
            return None
        # We have not read the message before it, so an address is always possible.
        text = view.message(message.author, message.template_key, message.text, may_be_address=True)
        return LastMessage(author=Author(message.author), text=text, at=message.created_at)

    held_by = None
    if row.held_by:
        login = view.name(case.holder_login) or ""
        held_by = HeldBy(login=login, me=row.held_by == who.user_id)
    return Summary(
        ref=row.ref,
        awb=shipment.awb,
        brand=shipment.brand_name or case.brand,
        customer_name=view.name(shown_name(shipment.customer_name, shipment.awb)),
        city=without_secrets(shipment.city) if shipment.city else shipment.city,
        reason=Reason(row.reason),
        language=Language(row.language),
        lifecycle=Lifecycle(row.lifecycle),
        holder=row.holder,
        held_by=held_by,
        handover_reason=row.handover_reason,
        simulated=row.simulated,
        outcome=line.outcome,
        booking=_booking(row.facts) if line.outcome is Outcome.BOOKED else None,
        waiting_since=line.waiting_since,
        last_message=shown(line.last),
        last_customer_message=shown(line.last_by_customer),
        started_at=row.created_at,
        updated_at=row.updated_at,
    )


def _booking(facts: dict[str, Any]) -> Booking | None:
    """The facts hold a day and a slot together only after the courier confirmed them."""
    day, slot = facts.get("on_date"), facts.get("slot")
    return Booking(day=date.fromisoformat(day), slot=slot) if day and slot else None


def _known(case: Case, payloads: Iterable[dict[str, Any]] = ()) -> KnownValues:
    """Everything we know about the customer that must not show up in a text."""
    shipment, row = case.shipment, case.row
    proposed = [write["payload"] for write in (row.pending or {}).get("writes", ())]
    told = [
        source.get(part) for source in (row.facts, *proposed, *payloads) for part in _ADDRESS_PARTS
    ]
    parts = (shipment.line1, shipment.landmark, shipment.pincode, *told)
    # Each part once. The same address is often in all of these places.
    return KnownValues(
        shipment.customer_name, None, tuple(dict.fromkeys(part for part in parts if part))
    )


# --- one conversation --------------------------------------------------------------------


@router.get("/conversations/{ref}")
async def conversation(ref: uuid.UUID, request: Request, who: Viewer) -> Detail:
    return await _detail(request, who, ref)


async def _detail(request: Request, who: SignedIn, ref: uuid.UUID) -> Detail:
    async with _sessions(request)() as db:
        # The row comes first. If something happens between these reads, its version is too low
        # and never too high, so nobody can act on a state they have not seen.
        case = await store.find_case(db, who.tenant_id, ref)
        if case is None:
            raise _not_found()
        messages, has_older = await store.messages_of(db, case.row)
        events = await store.timeline_of(db, case.row)
        writes = await store.writes_of(db, case.row)
        line = (await store.lines(db, who.tenant_id, [case])).get(case.row.id)
    if line is None:
        raise _not_found()
    known = _known(case, (write.payload for write, *_ in writes))
    view = View(who.role, known)
    summary = _summary(case, line, who)
    shown = _messages(messages, view)
    # Here we know what came before them, so more of these two may be shown.
    if shown:
        summary.last_message = _short(shown[-1])
    from_customer = [message for message in shown if message.author is Author.CUSTOMER]
    if from_customer:
        summary.last_customer_message = _short(from_customer[-1])
    shipment, facts = case.shipment, case.row.facts
    return Detail(
        **dict(summary),
        version=case.row.version,
        facts=Facts(
            on_date=facts.get("on_date"),
            slot=facts.get("slot"),
            line1=view.address(facts.get("line1")),
            landmark=view.address(facts.get("landmark")),
            pincode=view.address(facts.get("pincode")),
            prepaid=facts.get("prepaid", False),
            cancel=facts.get("cancel", False),
            attempt_disputed=facts.get("attempt_disputed", False),
        ),
        shipment=ShipmentView(
            status=shipment.status,
            payment_mode=shipment.payment_mode,
            cod_amount=shipment.cod_amount,
            next_attempt_date=shipment.next_attempt_date,
            next_attempt_slot=shipment.next_attempt_slot,
            opted_out=shipment.opted_out,
        ),
        messages=shown,
        has_older_messages=has_older,
        timeline=[_timeline_item(event) for event in events],
        receipts=[_receipt(*found, view, known) for found in writes],
        suggested_reply=suggested_reply(case.row, shipment),
    )


def _short(message: MessageView) -> LastMessage:
    return LastMessage(author=message.author, text=message.text, at=message.at)


def _messages(messages: Iterable[Message], view: View) -> list[MessageView]:
    shown = []
    may_be_address = True
    for message in messages:
        if message.author != Author.CUSTOMER:
            may_be_address = asks_for_address(message.author, message.template_key)
        shown.append(
            MessageView(
                seq=message.seq,
                author=Author(message.author),
                text=view.message(
                    message.author,
                    message.template_key,
                    message.text,
                    may_be_address=may_be_address,
                ),
                at=message.created_at,
                # The customer's browser chooses its own, so that one could hold anything.
                client_message_id=(
                    message.client_message_id if message.author == Author.HUMAN else None
                ),
                spoken=message.call_id is not None,
            )
        )
    return shown


def _timeline_item(event: TimelineEvent) -> TimelineItem:
    return TimelineItem(
        seq=event.seq,
        actor=event.actor,
        kind=event.kind,
        at=event.at,
        data={name: value for name, value in event.data.items() if name in _EVENT_DATA},
    )


def _receipt(
    write: OutboxWrite,
    decision: ConfirmedDecision,
    yes: Message | None,
    login: str | None,
    view: View,
    known: KnownValues,
) -> Receipt:
    staff = None
    if decision.basis:
        by = view.name(login) or ""
        staff = StaffDecision(login=by, basis=decision.basis, at=decision.created_at)
    return Receipt(
        decision_id=write.decision_id,
        op=WriteOp(write.op),
        wanted=view.wanted(write.payload),
        state=OutboxState(write.state),
        attempts=write.attempts,
        idempotency_key=write.idempotency_key,
        replayed=write.replayed,
        error_code=write.error_code,
        confirmation=write.confirmation,
        understood_by=decision.understood_by,
        staff=staff,
        # Masked for everybody: a receipt is made to be shown to others.
        customer_words=masked_words(yes.text, known, may_be_address=True) if yes else None,
        spoken=yes is not None and yes.call_id is not None,
        customer_confirmed_at=yes.created_at if yes else None,
        courier_confirmed_at=write.finished_at if write.state == OutboxState.SETTLED else None,
    )


def _asked(before: list[Message], view: View) -> str | None:
    """The customer's last message before the yes: what they wanted, in their own words."""
    said = [m.text for m in _messages(before, view) if m.author is Author.CUSTOMER]
    return said[-1] if said else None


# --- a person takes part -----------------------------------------------------------------


class Seen(BaseModel):
    """The version that was on the screen when the button was pressed."""

    model_config = ConfigDict(extra="forbid")

    version: int


class PersonMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(max_length=LONGEST_STORED)
    client_message_id: uuid.UUID


@router.post("/conversations/{ref}/takeover")
async def take_over(ref: uuid.UUID, body: Seen, request: Request, who: Agent) -> Detail:
    conversation_id = await _find_id(request, who, ref)
    if not await _engine(request).take_over(conversation_id, who.user_id, body.version):
        raise _changed()
    return await _detail(request, who, ref)


@router.post("/conversations/{ref}/return")
async def give_back(ref: uuid.UUID, body: Seen, request: Request, who: Agent) -> Detail:
    conversation_id = await _find_id(request, who, ref)
    # Else a chat whose holder has left would never come back to the bot.
    is_admin = who.role is Role.ADMIN
    if not await _engine(request).give_back(
        conversation_id, who.user_id, body.version, as_admin=is_admin
    ):
        raise _changed()
    return await _detail(request, who, ref)


@router.post("/conversations/{ref}/messages")
async def say(ref: uuid.UUID, body: PersonMessage, request: Request, who: Agent) -> Detail:
    conversation_id = await _find_id(request, who, ref)
    text = clean(body.text).strip()
    if not text:
        raise ApiError(422, "empty_message", "Please write a message first.")
    if find_promises(text):
        raise ApiError(
            422,
            "promise",
            "This message could be read as a promise of a refund, a discount or something for"
            " free. Please say it in another way.",
        )
    try:
        await _engine(request).say_as_person(
            conversation_id, who.user_id, text, str(body.client_message_id)
        )
    except OptedOut:
        raise ApiError(409, "opted_out", "The customer said STOP. Nobody may write.") from None
    except NotYours:
        raise ApiError(409, "not_yours", "Please take over the conversation first.") from None
    return await _detail(request, who, ref)


async def _find_id(request: Request, who: SignedIn, ref: uuid.UUID) -> str:
    async with _sessions(request)() as db:
        conversation_id = await store.find_id(db, who.tenant_id, ref)
    if conversation_id is None:
        raise _not_found()
    return conversation_id


# --- the numbers -------------------------------------------------------------------------


@router.get("/overview")
async def overview(request: Request, who: Viewer, clock: RouteClock) -> Overview:
    """What the desk shows before a conversation is chosen."""
    today = clock.now().date()
    period = _period(None, None, today)
    async with _sessions(request)() as db:
        # All parts see the same moment, so they fit together.
        await db.connection(execution_options={"isolation_level": "REPEATABLE READ"})
        whole, since_midnight = await read_flow(db, who.tenant_id, period, Period(today, today))
        counted = await store.count(db, who.tenant_id, Filters())
        since = await store.waiting_since(db, who.tenant_id)
        decisions = [
            _latest(case, yes, writes, await store.messages_before(db, yes, 6), who)
            for case, yes, writes in await store.latest_decisions(
                db, who.tenant_id, _LATEST_DECISIONS
            )
        ]
    return Overview(
        first=period.first,
        last=period.last,
        today=since_midnight,
        period=whole,
        waiting=Waiting(count=counted.needs_human, longest_since=min(since.values(), default=None)),
        decisions=decisions,
    )


def _latest(
    case: Case,
    yes: Message,
    writes: list[tuple[OutboxWrite, ConfirmedDecision]],
    before: list[Message],
    who: SignedIn,
) -> LatestDecision:
    known = _known(case, (write.payload for write, _ in writes))
    view = View(who.role, known)
    is_stop = all(write.op == WriteOp.OPT_OUT for write, _ in writes)
    return LatestDecision(
        ref=case.row.ref,
        awb=case.shipment.awb,
        customer_name=view.name(shown_name(case.shipment.customer_name, case.shipment.awb)),
        language=Language(case.row.language),
        simulated=case.row.simulated,
        asked=None if is_stop else _asked(before, view),
        receipts=[_receipt(write, decision, yes, None, view, known) for write, decision in writes],
    )


@router.get("/metrics")
async def metrics(
    request: Request,
    who: Viewer,
    clock: RouteClock,
    first: Annotated[date | None, Query(alias="from", ge=EARLIEST, le=LATEST)] = None,
    last: Annotated[date | None, Query(alias="to", ge=EARLIEST, le=LATEST)] = None,
    brand_id: uuid.UUID | None = None,
    simulated: bool | None = None,
) -> Metrics:
    """`simulated` leaves out the scripted customers (false) or counts only them (true)."""
    today = clock.now().date()
    period = _period(first, last, today)
    return await read_metrics(
        _sessions(request), who.tenant_id, period, today, brand_id=brand_id, simulated=simulated
    )


@router.get("/export.csv")
async def export(
    request: Request,
    who: Agent,
    clock: RouteClock,
    first: Annotated[date | None, Query(alias="from", ge=EARLIEST, le=LATEST)] = None,
    last: Annotated[date | None, Query(alias="to", ge=EARLIEST, le=LATEST)] = None,
) -> StreamingResponse:
    period = _period(first, last, clock.now().date())
    lines = export_lines(_sessions(request), who.tenant_id, period)
    # Read the first part before answering: an error then becomes a 500 and not an empty file.
    start = await anext(lines)

    async def whole() -> AsyncIterator[str]:
        yield start
        async for part in lines:
            yield part

    _log.info(ConsoleEvent.EXPORTED, extra={"tenant_id": who.tenant_id, "user_id": who.user_id})
    name = f"secondknock-{period.first}-to-{period.last}.csv"
    return StreamingResponse(
        whole(),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{name}"',
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


def _period(first: date | None, last: date | None, today: date) -> Period:
    """Without dates: the last seven days, today included."""
    last = last or today
    first = first or max(EARLIEST, last - timedelta(days=_DEFAULT_DAYS - 1))
    if first > last:
        raise ApiError(422, "bad_period", "The start is after the end.")
    return Period(first, last)


@router.get("/quality")
async def quality(request: Request, who: Viewer) -> Quality:
    """The newest run of each approach on each set."""
    query = (
        select(EvalRun)
        .where(EvalRun.tenant_id == who.tenant_id)
        .ext(distinct_on(EvalRun.set_name, EvalRun.approach))
        .order_by(EvalRun.set_name, EvalRun.approach, EvalRun.created_at.desc())
    )
    async with _sessions(request)() as db:
        runs = list(await db.scalars(query))
    return Quality(
        items=[
            EvalRunView(
                set_name=run.set_name,
                approach=run.approach,
                code_version=run.code_version,
                total=run.total,
                passed=run.passed,
                results=EvalResults.model_validate(run.results),
                finished_at=run.finished_at,
            )
            for run in sorted(runs, key=lambda run: run.created_at, reverse=True)
        ]
    )


# --- brand settings ----------------------------------------------------------------------


class BrandSettings(BaseModel):
    """What an admin may change. `id` and `name` may be sent back, but only unchanged: new
    failed deliveries find their brand by its name."""

    model_config = ConfigDict(extra="forbid")

    id: uuid.UUID | None = None
    name: str | None = Field(default=None, max_length=200)
    tone: Tone
    allowed_ops: list[WriteOp] = Field(max_length=20)
    languages: list[Language] = Field(min_length=1, max_length=20)
    max_reschedules: int = Field(ge=0, le=5)
    max_pincode_failures: int = Field(ge=1, le=5)


@router.get("/brands")
async def brands(request: Request, who: Viewer) -> BrandList:
    query = select(Brand).where(Brand.tenant_id == who.tenant_id).order_by(Brand.name)
    async with _sessions(request)() as db:
        return BrandList(items=[_brand(brand) for brand in await db.scalars(query)])


@router.put("/brands/{brand_id}")
async def change_brand(
    brand_id: uuid.UUID, body: BrandSettings, request: Request, who: Admin
) -> BrandView:
    """The engine reads the row for every decision, so the next message follows it."""
    async with _sessions(request).begin() as db:
        brand = await db.scalar(
            select(Brand)
            .where(Brand.tenant_id == who.tenant_id, Brand.id == brand_id)
            .with_for_update()
        )
        if brand is None:
            raise _not_found()
        if body.id not in (None, brand.id) or body.name not in (None, brand.name):
            raise ApiError(422, "fixed_field", "The name of a brand cannot be changed here.")
        brand.tone = body.tone.value
        # A customer can always stop the messages. No setting may change that.
        brand.allowed_ops = sorted({*body.allowed_ops, WriteOp.OPT_OUT})
        brand.languages = sorted(set(body.languages))
        brand.max_reschedules = body.max_reschedules
        brand.max_pincode_failures = body.max_pincode_failures
    _log.info(
        ConsoleEvent.BRAND_CHANGED,
        extra={"tenant_id": who.tenant_id, "user_id": who.user_id, "brand_id": brand_id},
    )
    return _brand(brand)


def _brand(brand: Brand) -> BrandView:
    return BrandView(
        id=brand.id,
        name=brand.name,
        tone=Tone(brand.tone),
        allowed_ops=[WriteOp(op) for op in brand.allowed_ops],
        languages=[Language(language) for language in brand.languages],
        max_reschedules=brand.max_reschedules,
        max_pincode_failures=brand.max_pincode_failures,
    )


# --- small helpers -----------------------------------------------------------------------


def _sessions(request: Request) -> async_sessionmaker[AsyncSession]:
    sessions: async_sessionmaker[AsyncSession] = request.app.state.sessions
    return sessions


def _engine(request: Request) -> Engine:
    engine: Engine = request.app.state.conversations
    return engine


def _not_found() -> ApiError:
    # The same for something that does not exist and for something of another tenant.
    return ApiError(404, "not_found", "This was not found.")


def _changed() -> ApiError:
    return ApiError(409, "changed", "The conversation has changed. Please look at it again.")
