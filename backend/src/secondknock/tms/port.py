"""What SecondKnock needs from a courier. Everything else talks to this, never to HTTP.

To use another courier, write one class with these methods and give it to `Couriers` as its
`connect`. Three promises matter more than the rest:

1. `write` with a key that was used before does nothing again.
2. If a write may have happened, it raises TmsUnknownResult and never TmsUnavailable. After
   TmsUnavailable we tell the customer that nothing was booked.
3. `get_shipment` shows what is true now, so that we can find out after an unknown result.

Translate the courier's own words into ours. A receipt needs these:

| Action | The shipment shows | New entry in its timeline |
|---|---|---|
| address | the new address | ADDRESS_UPDATED |
| payment-mode | a payment_mode that starts with PREPAID | PAYMENT_LINK_SENT |
| reattempt | status REATTEMPT_SCHEDULED and next_attempt | REATTEMPT_SCHEDULED |
| rto | status RTO_CONFIRMED | RTO_CONFIRMED |
| opt-out | opted_out | CUSTOMER_OPTED_OUT |

`tests/integration/test_another_courier.py` has a small example that shares no code with ours.
"""

import uuid
from collections.abc import Mapping
from typing import Protocol, runtime_checkable

from secondknock.contracts import Language, PincodeStatus, Reason, WriteOp
from secondknock.tms.models import NdrEvent, NdrPage, ShipmentState

# How long one call may take with all its retries, if the caller sets no deadline: enough to
# wait out one full rate-limit minute.
DEFAULT_TOTAL_SECONDS = 70.0
# A page of failed attempts must have this many, as long as there are more.
EVENTS_PER_PAGE = 50


class Courier(Protocol):
    """The errors are in `errors.py`. A deadline is a moment on `Times.timer`."""

    async def get_ndr(self, awb: str, *, deadline: float | None = None) -> NdrEvent:
        """The latest failed attempt of a shipment."""

    async def list_ndrs(self, page: int, *, deadline: float | None = None) -> NdrPage:
        """One page of the failed attempts that are open, counted from 1. Each one must have
        the status "open", or no conversation starts."""

    async def get_shipment(self, awb: str, *, deadline: float | None = None) -> ShipmentState:
        """The shipment as it is now."""

    async def check_pincode(self, pin: str, *, deadline: float | None = None) -> PincodeStatus:
        """Whether the courier delivers there. Never UNCHECKED."""

    async def write(
        self,
        awb: str,
        op: WriteOp,
        payload: Mapping[str, str],
        idempotency_key: uuid.UUID,
        *,
        deadline: float | None = None,
    ) -> ShipmentState:
        """Do one action, and return the shipment as the courier answered."""


@runtime_checkable
class PracticeCourier(Courier, Protocol):
    """A courier with a sandbox. Only the public demo needs it."""

    async def create_ndr(
        self,
        reason: Reason,
        language: Language,
        customer_name: str,
        *,
        deadline: float | None = None,
    ) -> NdrEvent:
        """Make a new failed delivery."""
