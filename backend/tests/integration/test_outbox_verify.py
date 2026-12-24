"""What counts as proof that the courier did a write."""

from datetime import timedelta
from typing import Any

import pytest

from integration.outbox_support import ADDRESS, EVENING, MORNING, PREPAID, RTO, STOP
from integration.support import MONDAY
from secondknock.contracts import WriteIntent, WriteOp
from secondknock.outbox.verify import (
    Proof,
    Verdict,
    confirmation,
    disagreement,
    judge_read,
    shows,
)
from secondknock.tms.models import ShipmentState

SENT = MONDAY
STREET = {"line1": "Flat 5, Test Street", "landmark": None, "pincode": "400021"}
BOOKED = {
    "status": "REATTEMPT_SCHEDULED",
    "next_attempt": {"date": "2026-12-22", "slot": "morning"},
}

# For each action: a shipment that shows it, and the timeline entry that proves it.
DONE: list[tuple[WriteIntent, dict[str, Any], str]] = [
    (ADDRESS, {"address": STREET | {"city": "Mumbai"}}, "ADDRESS_UPDATED"),
    (PREPAID, {"payment_mode": "PREPAID_PENDING"}, "PAYMENT_LINK_SENT"),
    (MORNING, BOOKED, "REATTEMPT_SCHEDULED"),
    (RTO, {"status": "RTO_CONFIRMED"}, "RTO_CONFIRMED"),
    (STOP, {"opted_out": True}, "CUSTOMER_OPTED_OUT"),
]


def shipment(*entries: tuple[float, str], **values: Any) -> ShipmentState:
    """A shipment nobody has touched, plus the given values. Entry times count from SENT."""
    start = {
        "awb": "DLVTEST100001",
        "status": "NDR",
        "payment_mode": "COD",
        "address": {"line1": "Flat 1, Example Street", "pincode": "560038"},
        "timeline": [
            {"at": SENT + timedelta(seconds=seconds), "event": event} for seconds, event in entries
        ],
    }
    return ShipmentState.model_validate(start | values)


@pytest.mark.parametrize(("write", "values", "event"), DONE)
def test_a_read_needs_the_values_and_a_new_entry(
    write: WriteIntent, values: dict[str, Any], event: str
) -> None:
    new, old, other = (1, event), (-1, event), (1, "DELIVERY_FAILED")
    assert judge_read(write, shipment(new, **values), SENT) is Verdict.DONE
    assert judge_read(write, shipment(old, new, **values), SENT) is Verdict.DONE
    # The courier had these values before we sent anything.
    assert judge_read(write, shipment(old, **values), SENT) is Verdict.UNCLEAR
    assert judge_read(write, shipment((0, event), **values), SENT) is Verdict.UNCLEAR
    assert judge_read(write, shipment(other, **values), SENT) is Verdict.UNCLEAR
    assert judge_read(write, shipment(**values), SENT) is Verdict.UNCLEAR
    # Something of this kind happened after we sent, but with other values.
    assert judge_read(write, shipment(new), SENT) is Verdict.UNCLEAR
    assert judge_read(write, shipment(old, other), SENT) is Verdict.NOT_DONE
    assert judge_read(write, shipment(), SENT) is Verdict.NOT_DONE


@pytest.mark.parametrize(
    ("write", "values"),
    [
        (ADDRESS, {"address": STREET | {"line1": "Flat 6, Test Street"}}),
        (ADDRESS, {"address": STREET | {"pincode": "560038"}}),
        # We sent no landmark, so an old one must be gone.
        (ADDRESS, {"address": STREET | {"landmark": "Old Temple"}}),
        (
            WriteIntent(
                WriteOp.ADDRESS,
                {"line1": "Flat 5, Test Street", "landmark": "Blue Gate", "pincode": "400021"},
            ),
            {"address": STREET},
        ),
        (
            WriteIntent(
                WriteOp.ADDRESS,
                {"line1": "Flat 5, Test Street", "city": "Pune", "pincode": "400021"},
            ),
            {"address": STREET},
        ),
        (PREPAID, {"payment_mode": "COD"}),
        (PREPAID, {"payment_mode": None}),
        (MORNING, BOOKED | {"next_attempt": None}),
        (MORNING, BOOKED | {"next_attempt": {"date": "2026-12-23", "slot": "morning"}}),
        (MORNING, BOOKED | {"next_attempt": {"date": "2026-12-22", "slot": "evening"}}),
        # After a return the old booking is still shown, but nobody will come.
        (MORNING, BOOKED | {"status": "RTO_CONFIRMED"}),
        (RTO, BOOKED),
        (STOP, {"opted_out": False}),
    ],
)
def test_one_wrong_value_is_enough(write: WriteIntent, values: dict[str, Any]) -> None:
    assert not shows(write, shipment(**values))


def test_spaces_and_an_empty_landmark_do_not_matter() -> None:
    write = WriteIntent(
        WriteOp.ADDRESS,
        {"line1": " Flat 5,  Test Street ", "landmark": "", "pincode": "400021"},
    )
    assert shows(write, shipment(address=STREET | {"city": "Mumbai"}))


@pytest.mark.parametrize(
    ("write", "expected"),
    [
        (ADDRESS, {"matched": ["line1", "landmark", "pincode"]}),
        (PREPAID, {"payment_mode": "PREPAID_PENDING"}),
        (MORNING, {"status": "REATTEMPT_SCHEDULED", "date": "2026-12-22", "slot": "morning"}),
        (RTO, {"status": "RTO_CONFIRMED"}),
        (STOP, {"opted_out": True}),
    ],
)
def test_the_receipt_shows_the_courier_state_and_no_address(
    write: WriteIntent, expected: dict[str, Any]
) -> None:
    [values] = [values for op, values, _ in DONE if op is write]
    state = shipment(**values)
    assert confirmation(write, state, Proof.READ) == {"proof": "read"} | expected


def test_a_person_sees_what_differs() -> None:
    assert disagreement(EVENING, shipment(**BOOKED)) == {
        "status": "REATTEMPT_SCHEDULED",
        "date": "2026-12-22",
        "slot": "morning",
        "differs": ["slot"],
    }
    wrong_street = shipment(address=STREET | {"line1": "CANARY Lane"})
    assert disagreement(ADDRESS, wrong_street) == {
        "matched": ["landmark", "pincode"],
        "differs": ["line1"],
    }
    long_text = disagreement(RTO, shipment(status="x" * 1000))
    assert long_text["status"] == "x" * 40
