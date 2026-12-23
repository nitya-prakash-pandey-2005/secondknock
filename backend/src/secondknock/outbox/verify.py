"""Did the courier really do it? Pure functions, no network and no database.

A write answer is proof when it shows the requested values, because only our key can fetch it.

A later read is weaker: the shipment may have had these values before our write. So a read is
proof only if two things hold together:

    action        the shipment shows                     and its newest timeline entry of
    address       same line1, landmark and pincode       ADDRESS_UPDATED
    payment-mode  a prepaid mode                         PAYMENT_LINK_SENT
    reattempt     status, date and slot of the booking   REATTEMPT_SCHEDULED
    rto           status RTO_CONFIRMED                   RTO_CONFIRMED
    opt-out       opted_out                              CUSTOMER_OPTED_OUT
                                                         is newer than our first attempt

While our write is open, nothing else of ours goes to this shipment, so a newer entry with our
values is ours. If neither holds, the write did not happen. If only one holds, we do not know.

The entry has the courier's time and our first attempt has our database's time. If the
courier's clock is behind, we see less proof than there is, and only try again. If it is ahead,
the same change made just before ours could pass as ours. Even then the shipment has what the
customer asked for.
"""

from collections.abc import Mapping
from datetime import datetime
from enum import StrEnum
from typing import Any

from secondknock.contracts import WriteIntent, WriteOp
from secondknock.tms.models import ShipmentState

_ENTRY = {
    WriteOp.ADDRESS: "ADDRESS_UPDATED",
    WriteOp.PREPAID: "PAYMENT_LINK_SENT",
    WriteOp.REATTEMPT: "REATTEMPT_SCHEDULED",
    WriteOp.RTO: "RTO_CONFIRMED",
    WriteOp.OPT_OUT: "CUSTOMER_OPTED_OUT",
}
# The courier's words go on the receipt. A real status is far shorter than this.
_LONGEST_WORD = 40


class Proof(StrEnum):
    ANSWER = "answer"
    READ = "read"


class Verdict(StrEnum):
    DONE = "done"
    NOT_DONE = "not_done"
    UNCLEAR = "unclear"


def shows(write: WriteIntent, state: ShipmentState) -> bool:
    """True if the shipment has every value this write asked for."""
    return not _differences(write, state)


def judge_read(write: WriteIntent, state: ShipmentState, since: datetime) -> Verdict:
    """Say what a read tells about a write that was first sent at `since`."""
    entries = [entry.at for entry in state.timeline if entry.event == _ENTRY[write.op]]
    has_new_entry = bool(entries) and max(entries) > since
    has_values = shows(write, state)
    if has_values and has_new_entry:
        return Verdict.DONE
    if has_values or has_new_entry:
        return Verdict.UNCLEAR
    return Verdict.NOT_DONE


def confirmation(write: WriteIntent, state: ShipmentState, proof: Proof) -> dict[str, Any]:
    """What the receipt shows. It is kept for ever, so it never repeats an address: the
    address that was asked for is in the outbox row, and here we say that it matched."""
    return {"proof": proof.value} | _courier_state(write, state)


def disagreement(write: WriteIntent, state: ShipmentState) -> dict[str, Any]:
    """What a person needs to see when the courier shows something else."""
    return _courier_state(write, state) | {"differs": _differences(write, state)}


def _differences(write: WriteIntent, state: ShipmentState) -> list[str]:
    wanted = _wanted(write)
    shown = _shown(write.op, state)
    return [name for name, value in wanted.items() if _tidy(shown[name]) != _tidy(value)]


def _wanted(write: WriteIntent) -> Mapping[str, str | bool | None]:
    payload = write.payload
    match write.op:
        case WriteOp.ADDRESS:
            # A landmark we did not send must be gone. A city we did not send stays as it was.
            wanted = {name: payload.get(name) for name in ("line1", "landmark", "pincode")}
            return wanted | ({"city": payload["city"]} if payload.get("city") else {})
        case WriteOp.PREPAID:
            return {"prepaid": True}
        case WriteOp.REATTEMPT:
            booked = "REATTEMPT_SCHEDULED"
            return {"status": booked, "date": payload.get("date"), "slot": payload.get("slot")}
        case WriteOp.RTO:
            return {"status": "RTO_CONFIRMED"}
        case WriteOp.OPT_OUT:
            return {"opted_out": True}


def _shown(op: WriteOp, state: ShipmentState) -> Mapping[str, str | bool | None]:
    match op:
        case WriteOp.ADDRESS:
            return state.address.model_dump()
        case WriteOp.PREPAID:
            # PREPAID_PENDING until the customer has paid.
            return {"prepaid": (state.payment_mode or "").upper().startswith("PREPAID")}
        case WriteOp.REATTEMPT:
            booking = state.next_attempt
            return {
                "status": state.status,
                "date": booking.date.isoformat() if booking else None,
                "slot": booking.slot if booking else None,
            }
        case WriteOp.RTO:
            return {"status": state.status}
        case WriteOp.OPT_OUT:
            return {"opted_out": state.opted_out}


def _tidy(value: str | bool | None) -> str | bool | None:
    """The courier trims spaces, and shows an empty landmark as null."""
    return (" ".join(value.split()) or None) if isinstance(value, str) else value


def _courier_state(write: WriteIntent, state: ShipmentState) -> dict[str, Any]:
    if write.op is WriteOp.ADDRESS:
        wrong = _differences(write, state)
        return {"matched": [name for name in _wanted(write) if name not in wrong]}
    if write.op is WriteOp.PREPAID:
        return {"payment_mode": (state.payment_mode or "")[:_LONGEST_WORD]}
    return {
        name: value[:_LONGEST_WORD] if isinstance(value, str) else value
        for name, value in _shown(write.op, state).items()
    }
