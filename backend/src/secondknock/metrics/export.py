"""Every courier action of a period as a CSV file, one row for each.

A spreadsheet runs a cell that starts like a formula, and such a formula can send the sheet to
a stranger. Customers write some of these cells, so no cell can start like one.
"""

import csv
import io
import re
import unicodedata
import uuid
from collections.abc import AsyncIterator, Iterable, Sequence
from datetime import datetime
from typing import Any

from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from secondknock.clock import IST
from secondknock.db.models import (
    Brand,
    ConfirmedDecision,
    Conversation,
    Message,
    NdrEvent,
    OutboxState,
    OutboxWrite,
    Shipment,
)
from secondknock.desk_privacy import without_secrets
from secondknock.metrics.period import Period

ROWS_AT_ONCE = 500
COLUMNS = (
    *("conversation", "awb", "brand", "reason", "language", "simulated"),
    *("action", "delivery_date", "delivery_slot", "address", "landmark", "pincode"),
    *("state", "error", "tries", "idempotency_key", "answer_replayed", "proof"),
    *("understood_by", "customer_confirmed_at", "courier_confirmed_at"),
    # Filled where a person of the team has decided it, and not the customer in the chat.
    *("staff_basis", "staff_decided_at"),
)
# Without this mark, Excel reads Hindi and Tamil letters as something else.
_BYTE_ORDER_MARK = "\ufeff"
# The wide signs are the ones of East Asian keyboards.
_FORMULA = re.compile(r"[\s'\"]*[=+\-@＝＋－＠]")


async def export_lines(
    sessions: async_sessionmaker[AsyncSession], tenant_id: uuid.UUID, period: Period
) -> AsyncIterator[str]:
    """Pieces of the file. Between two pieces no database connection is held, so a slow
    download costs us nothing."""
    text = _BYTE_ORDER_MARK + _lines([COLUMNS])
    after = 0
    while True:
        async with sessions() as db:
            rows = await _read(db, tenant_id, period, after)
        yield text + _lines(map(_cells, rows))
        if len(rows) < ROWS_AT_ONCE:
            return
        text, after = "", rows[-1].OutboxWrite.seq


async def _read(
    db: AsyncSession, tenant_id: uuid.UUID, period: Period, after: int
) -> Sequence[Any]:
    agreed_at = func.coalesce(Message.created_at, ConfirmedDecision.created_at)
    query = (
        select(
            OutboxWrite,
            Conversation.ref,
            Conversation.language,
            Conversation.simulated,
            Conversation.reason.label("now_about"),
            NdrEvent.reason,
            Shipment.awb,
            Brand.name.label("brand"),
            ConfirmedDecision.understood_by,
            ConfirmedDecision.basis,
            ConfirmedDecision.created_at.label("decided_at"),
            Message.created_at.label("agreed_at"),
        )
        .join(Conversation, _same(OutboxWrite, Conversation, OutboxWrite.conversation_id))
        .join(Shipment, _same(OutboxWrite, Shipment, OutboxWrite.shipment_id))
        .join(ConfirmedDecision, _same(OutboxWrite, ConfirmedDecision, OutboxWrite.decision_id))
        .outerjoin(Message, _same(OutboxWrite, Message, ConfirmedDecision.message_id))
        .outerjoin(NdrEvent, _same(OutboxWrite, NdrEvent, Conversation.ndr_event_id))
        .outerjoin(Brand, _same(OutboxWrite, Brand, Shipment.brand_id))
        .where(
            OutboxWrite.tenant_id == tenant_id,
            OutboxWrite.seq > after,
            agreed_at >= period.start,
            agreed_at < period.end,
        )
        .order_by(OutboxWrite.seq)
        .limit(ROWS_AT_ONCE)
    )
    return (await db.execute(query)).all()


def _same(left: Any, right: Any, key: Any) -> Any:
    return and_(right.tenant_id == left.tenant_id, right.id == key)


def _cells(row: Any) -> tuple[str | None, ...]:
    write: OutboxWrite = row.OutboxWrite
    wanted = write.payload
    settled = write.state == OutboxState.SETTLED
    return (
        *(str(row.ref), row.awb, row.brand, row.reason or row.now_about, row.language),
        *(_yes_no(row.simulated), write.op, wanted.get("date"), wanted.get("slot")),
        *(_typed(wanted.get(name)) for name in ("line1", "landmark", "pincode")),
        *(write.state, write.error_code, str(write.attempts), str(write.idempotency_key)),
        *(_yes_no(write.replayed), (write.confirmation or {}).get("proof"), row.understood_by),
        *(_time(row.agreed_at), _time(write.finished_at) if settled else None),
        *(row.basis, _time(row.decided_at) if row.basis else None),
    )


def _typed(value: str | None) -> str | None:
    """A value that the customer typed. It may hold a phone number."""
    return without_secrets(value) if value else value


def _yes_no(value: bool | None) -> str | None:
    return None if value is None else "yes" if value else "no"


def _time(at: datetime | None) -> str | None:
    return at.astimezone(IST).isoformat(timespec="seconds") if at else None


def _lines(rows: Iterable[Sequence[str | None]]) -> str:
    file = io.StringIO()
    csv.writer(file, quoting=csv.QUOTE_ALL).writerows([map(safe_cell, row) for row in rows])
    return file.getvalue()


def safe_cell(value: str | None) -> str:
    """Text that no spreadsheet runs. A leading quote mark makes a cell plain text."""
    visible = "".join(c for c in value or "" if unicodedata.category(c) != "Cf")
    # One line, and no tabs: both can start a new cell when a sheet is pasted.
    text = " ".join(visible.split())
    return f"'{text}" if _FORMULA.match(text) else text
