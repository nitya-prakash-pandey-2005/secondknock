"""The courier's shipments and the rules for changing them. No HTTP here.

A refused write raises before anything changes, so a shipment is never half updated.
Points marked "guess" are neither documented nor observed. Each takes the stricter
option, or the simpler one where neither is stricter.
"""

import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from tms_simulator.faults import Operation

SERVED_PINCODES = frozenset(
    ["560038", "400021", "500032", "411021", "110016", "226010", "800012", "600020", "641012"]
)
SLOTS = ("morning", "afternoon", "evening")
DAYS_AHEAD = 3
SUNDAY = 6
# "B-17" (4) fails and "B-17 A" (6) passes. Refusing 5 as well is a guess.
SHORTEST_LINE1 = 6

type Body = Mapping[str, object]


class Refused(Exception):
    def __init__(self, status: int, code: str, message: str) -> None:
        super().__init__(code)
        self.status = status
        self.code = code
        self.message = message


@dataclass(frozen=True, slots=True)
class Effect:
    """One change that really happened, whatever the client was told."""

    awb: str
    operation: Operation
    payload: Body
    idempotency_key: str | None
    at: datetime


@dataclass(frozen=True, slots=True)
class TimelineEntry:
    at: datetime
    event: str
    detail: Body


@dataclass(slots=True)
class Shipment:
    awb: str
    ndr_id: str
    brand: str
    reason_code: str
    courier_remark: str
    attempted_at: datetime
    customer_name: str
    phone: str
    preferred_language: str | None
    line1: str
    city: str
    pincode: str
    landmark: str | None = None
    cod_amount: int = 499
    status: str = "NDR"
    payment_mode: str = "COD"
    payment_link: str | None = None
    next_attempt: dict[str, str] | None = None
    ndr_open: bool = True
    opted_out: bool = False
    timeline: list[TimelineEntry] = field(default_factory=list)
    effects: list[Effect] = field(default_factory=list)


def is_pincode(text: str) -> bool:
    # Not str.isdigit(): that also accepts Hindi and Tamil digits.
    return re.fullmatch(r"[0-9]{6}", text) is not None


def write(
    shipment: Shipment, operation: Operation, body: Body, key: str | None, now: datetime
) -> None:
    """Apply one write, or raise Refused and change nothing."""
    WRITES[operation](shipment, body, now.date())
    shipment.timeline.append(TimelineEntry(now, operation.value, dict(body)))
    shipment.effects.append(Effect(shipment.awb, operation, dict(body), key, now))


def _text(body: Body, name: str) -> str:
    value = body.get(name)
    return value.strip() if isinstance(value, str) else ""


def _update_address(shipment: Shipment, body: Body, today: date) -> None:
    line1, pincode = _text(body, "line1"), _text(body, "pincode")
    if len(line1) < SHORTEST_LINE1:
        raise Refused(422, "BAD_ADDRESS", "line1 is required")
    if not is_pincode(pincode):
        raise Refused(422, "BAD_PINCODE", "pincode must be 6 digits")
    if pincode not in SERVED_PINCODES:
        raise Refused(422, "NOT_SERVICEABLE", "pincode is not served")
    shipment.line1, shipment.pincode = line1, pincode
    # Guess: a field that is left out keeps its old value.
    shipment.landmark = _text(body, "landmark") or shipment.landmark
    shipment.city = _text(body, "city") or shipment.city


def _switch_to_prepaid(shipment: Shipment, body: Body, today: date) -> None:
    if _text(body, "mode") != "prepaid":
        raise Refused(422, "BAD_MODE", "mode must be prepaid")  # guess: the code
    shipment.payment_mode = "PREPAID_PENDING"
    shipment.payment_link = f"https://pay.dellivery.example/{shipment.awb}"


def _book_reattempt(shipment: Shipment, body: Body, today: date) -> None:
    # Guess: opt-out is checked before the date, and the range before Sunday.
    if shipment.opted_out:
        raise Refused(409, "OPTED_OUT", "customer has opted out")
    day = _parse_day(_text(body, "date"))
    if day is None or not today <= day <= today + timedelta(days=DAYS_AHEAD):
        raise Refused(422, "BAD_DATE", "date must be today to 3 days ahead, YYYY-MM-DD")
    if day.weekday() == SUNDAY:
        raise Refused(422, "SUNDAY", "no deliveries on Sunday")
    slot = _text(body, "slot")
    if slot not in SLOTS:
        raise Refused(422, "BAD_SLOT", "slot must be morning, afternoon or evening")
    shipment.next_attempt = {"date": day.isoformat(), "slot": slot}
    shipment.status = "REATTEMPT_SCHEDULED"  # guess: the name
    shipment.ndr_open = False


def _parse_day(text: str) -> date | None:
    # fromisoformat alone also accepts 20261222 and week dates.
    if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", text) is None:
        return None
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def _return_to_origin(shipment: Shipment, body: Body, today: date) -> None:
    # next_attempt stays filled, as on the real sandbox.
    shipment.status = "RTO"  # guess: the name
    shipment.ndr_open = False  # guess


def _opt_out(shipment: Shipment, body: Body, today: date) -> None:
    shipment.opted_out = True


WRITES: Mapping[Operation, Callable[[Shipment, Body, date], None]] = {
    Operation.ADDRESS: _update_address,
    Operation.PREPAID: _switch_to_prepaid,
    Operation.REATTEMPT: _book_reattempt,
    Operation.RTO: _return_to_origin,
    Operation.OPT_OUT: _opt_out,
}
