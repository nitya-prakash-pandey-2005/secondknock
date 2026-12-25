"""The courier's shipments and the rules for changing them. No HTTP here.

A refused write raises before anything changes, so a shipment is never half updated.
Points marked "guess" are neither documented nor observed.
"""

import re
from collections.abc import Callable, Container, Mapping
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from tms_simulator.faults import Operation

SERVED_PINCODES = frozenset(
    ["560038", "400021", "500032", "411021", "110016", "226010", "800012", "600020", "641012"]
)
SLOTS = ("morning", "afternoon", "evening")
DAYS_AHEAD = 3
SUNDAY = 6
# "B-17" is refused and "B-17A" is accepted.
SHORTEST_LINE1 = 5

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
    detail: str


@dataclass(frozen=True, slots=True)
class Address:
    line1: str
    city: str
    pincode: str
    landmark: str | None = None
    updated: bool = False  # after an update, an empty landmark is shown as null


@dataclass(frozen=True, slots=True)
class Ndr:
    """The report of one failed attempt. Later writes to the shipment do not change it."""

    ndr_id: str
    awb: str
    brand: str
    reason_code: str
    courier_remark: str
    attempted_at: datetime
    customer_name: str
    phone: str
    preferred_language: str | None
    address: Address
    cod_amount: int = 499
    payment_mode: str = "COD"


@dataclass(slots=True)
class Shipment:
    ndr: Ndr
    address: Address
    status: str = "NDR"
    payment_mode: str = "COD"
    payment_link: str | None = None
    next_attempt: dict[str, str] | None = None
    ndr_open: bool = True
    opted_out: bool = False
    served: Container[str] = SERVED_PINCODES
    timeline: list[TimelineEntry] = field(default_factory=list)
    effects: list[Effect] = field(default_factory=list)


def is_pincode(text: str) -> bool:
    # Not str.isdigit(): that also accepts Hindi and Tamil digits.
    return re.fullmatch(r"[0-9]{6}", text) is not None


def write(
    shipment: Shipment, operation: Operation, body: Body, key: str | None, now: datetime
) -> None:
    """Apply one write, or raise Refused and change nothing."""
    # A repeated opt-out with a new key is accepted and recorded again.
    if shipment.opted_out and operation is not Operation.OPT_OUT:
        raise Refused(409, "OPTED_OUT", "Customer opted out of messages")
    event, detail = WRITES[operation](shipment, body, now.date())
    shipment.timeline.append(TimelineEntry(now, event, detail))
    shipment.effects.append(Effect(shipment.ndr.awb, operation, dict(body), key, now))


def _text(body: Body, name: str) -> str:
    value = body.get(name)
    return value.strip() if isinstance(value, str) else ""


# Each rule changes the shipment and returns the event name and detail for its timeline.


def _update_address(shipment: Shipment, body: Body, today: date) -> tuple[str, str]:
    line1, pincode = _text(body, "line1"), _text(body, "pincode")
    if len(line1) < SHORTEST_LINE1:
        raise Refused(422, "BAD_ADDRESS", "line1 is required")
    if not is_pincode(pincode):
        raise Refused(422, "BAD_PINCODE", "pincode must be 6 digits")
    if pincode not in shipment.served:
        raise Refused(422, "NOT_SERVICEABLE", "We do not deliver to this pincode")
    shipment.address = Address(
        line1=line1,
        pincode=pincode,
        # A city that is left out stays. A landmark that is left out is erased.
        city=_text(body, "city") or shipment.address.city,
        landmark=_text(body, "landmark") or None,
        updated=True,
    )
    return "ADDRESS_UPDATED", f"{line1}, {pincode}"


def _switch_to_prepaid(shipment: Shipment, body: Body, today: date) -> tuple[str, str]:
    if _text(body, "mode") != "prepaid":
        raise Refused(422, "BAD_MODE", "Only prepaid is supported")
    shipment.payment_mode = "PREPAID_PENDING"
    shipment.payment_link = f"https://pay.dellivery.example/{shipment.ndr.awb}"
    return "PAYMENT_LINK_SENT", shipment.payment_link


def _book_reattempt(shipment: Shipment, body: Body, today: date) -> tuple[str, str]:
    # Guess: that the slot is checked last.
    day, last = _parse_day(_text(body, "date")), today + timedelta(days=DAYS_AHEAD)
    if day is None or not today <= day <= last:
        raise Refused(422, "BAD_DATE", f"date must be between {today} and {last}")
    if day.weekday() == SUNDAY:
        raise Refused(422, "SUNDAY", "No deliveries on Sunday")
    slot = _text(body, "slot")
    if slot not in SLOTS:
        raise Refused(422, "BAD_SLOT", "slot must be morning, afternoon or evening")
    shipment.next_attempt = {"date": day.isoformat(), "slot": slot}
    shipment.status = "REATTEMPT_SCHEDULED"
    shipment.ndr_open = False
    note = _text(body, "note")
    return "REATTEMPT_SCHEDULED", f"{day} {slot}: {note}" if note else f"{day} {slot}"


def _parse_day(text: str) -> date | None:
    # fromisoformat alone also accepts 20261222 and week dates.
    if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", text) is None:
        return None
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def _return_to_origin(shipment: Shipment, body: Body, today: date) -> tuple[str, str]:
    # next_attempt stays filled, as on the real sandbox.
    shipment.status = "RTO_CONFIRMED"
    shipment.ndr_open = False
    return "RTO_CONFIRMED", _text(body, "reason")


def _opt_out(shipment: Shipment, body: Body, today: date) -> tuple[str, str]:
    shipment.opted_out = True
    return "CUSTOMER_OPTED_OUT", ""


WRITES: Mapping[Operation, Callable[[Shipment, Body, date], tuple[str, str]]] = {
    Operation.ADDRESS: _update_address,
    Operation.PREPAID: _switch_to_prepaid,
    Operation.REATTEMPT: _book_reattempt,
    Operation.RTO: _return_to_origin,
    Operation.OPT_OUT: _opt_out,
}
