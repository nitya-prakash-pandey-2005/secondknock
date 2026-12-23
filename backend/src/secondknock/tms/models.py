"""What the courier tells us, checked and typed.

The real API leaves out fields that have no value, and write answers have fewer fields than
reads. So only what we cannot work without is required, and unknown fields are ignored.
Personal fields are left out of repr(), so a stray debug print does not leak them.
"""

import datetime as dt
from decimal import Decimal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field


class _Wire(BaseModel):
    # Without hide_input_in_errors, a validation error would quote the address it refused.
    model_config = ConfigDict(frozen=True, extra="ignore", hide_input_in_errors=True)


class Address(_Wire):
    line1: str | None = Field(default=None, repr=False)
    landmark: str | None = Field(default=None, repr=False)
    city: str | None = Field(default=None, repr=False)
    pincode: str | None = Field(default=None, repr=False)


class NextAttempt(_Wire):
    date: dt.date
    slot: str


class TimelineEntry(_Wire):
    at: AwareDatetime
    event: str
    # Holds the address after an address update.
    detail: str | None = Field(default=None, repr=False)


class ShipmentState(_Wire):
    """The shipment as the courier has it, from a read or from the answer to a write.

    After a write, compare it with what was asked for. With `replayed`, the courier did
    nothing now and repeated its first answer to this key, which may be older than the
    shipment's current state.
    """

    awb: str
    status: str
    next_attempt: NextAttempt | None = None
    address: Address = Address()
    payment_mode: str | None = None
    payment_link: str | None = Field(default=None, repr=False)
    opted_out: bool = False
    replayed: bool = False
    # Reads only. A write answer never has these.
    brand: str | None = None
    cod_amount: Decimal | None = None
    timeline: tuple[TimelineEntry, ...] = ()


class Customer(_Wire):
    name: str | None = Field(default=None, repr=False)
    phone: str | None = Field(default=None, repr=False)
    preferred_language: str | None = None


class Item(_Wire):
    name: str | None = None
    qty: int | None = None


class NdrEvent(_Wire):
    """One failed attempt, as it was at that moment. Later writes do not change it."""

    ndr_id: str
    awb: str
    reason_code: str
    status: str | None = None
    brand: str | None = None
    # Free text from outside: never show it to a model, and trust reason_code over it.
    courier_remark: str | None = Field(default=None, repr=False)
    attempt_no: int | None = None
    attempted_at: AwareDatetime | None = None
    payment_mode: str | None = None
    cod_amount: Decimal | None = None
    customer: Customer = Customer()
    address: Address = Address()
    items: tuple[Item, ...] = ()


class NdrPage(_Wire):
    events: tuple[NdrEvent, ...]
    # Rows we could not read. One broken row must not hide the other 49.
    unreadable: int
    page: int
    total: int
    next_page: int | None = None
