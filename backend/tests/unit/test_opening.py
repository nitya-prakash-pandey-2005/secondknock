"""The first message: its language, and what it says about a shipment that is already settled."""

from datetime import date

import pytest

from secondknock.contracts import BrandPolicy, Language, Lifecycle, WriteOp
from secondknock.conversation.opening import open_for, opening_language
from secondknock.tms.models import NdrEvent, ShipmentState

TODAY = date(2026, 12, 22)


@pytest.mark.parametrize(
    ("preferred", "city", "expected"),
    [
        ("hi", "Chennai", Language.HI),
        ("ta", "Delhi", Language.TA),
        ("hinglish", None, Language.HINGLISH),
        ("EN", "Patna", Language.EN),
        (None, "Chennai", Language.TA),
        (None, "patna ", Language.HI),
        (None, "Delhi", Language.HINGLISH),
        (None, "Bengaluru", Language.EN),
        ("fr", "Coimbatore", Language.TA),
        (None, None, Language.EN),
    ],
)
def test_the_brand_decides_and_else_the_city(
    preferred: str | None, city: str | None, expected: Language
) -> None:
    assert opening_language(preferred, city) is expected


def opening(status: str, ndr: str, **shipment: object) -> tuple[Lifecycle, list[str]]:
    event = NdrEvent(ndr_id="N1", awb="A1", reason_code="ADDRESS_ISSUE", status=ndr)
    state = ShipmentState.model_validate({"awb": "A1", "status": status, **shipment})
    decision = open_for(event, state, BrandPolicy(), TODAY)
    return decision.state.lifecycle, [ref.key for ref in decision.replies]


BOOKED = {"next_attempt": {"date": "2026-12-22", "slot": "morning"}}
LONG_AGO = {"next_attempt": {"date": "2026-12-21", "slot": "morning"}}
ASKS = (Lifecycle.AWAITING_CUSTOMER, ["open_address"])


@pytest.mark.parametrize(
    ("status", "ndr", "shipment", "expected"),
    [
        ("NDR", "open", {}, ASKS),
        ("RTO_CONFIRMED", "closed", BOOKED, ["return_already_sent"]),
        ("REATTEMPT_SCHEDULED", "closed", BOOKED, ["already_booked"]),
        # That attempt has failed as well, so there is a new open failure.
        ("REATTEMPT_SCHEDULED", "open", LONG_AGO, ASKS),
        ("REATTEMPT_SCHEDULED", "closed", LONG_AGO, ["no_open_problem"]),
        ("DELIVERED", "closed", {}, ["no_open_problem"]),
        ("SOMETHING_NEW", "open", {}, ASKS),
    ],
)
def test_the_opening_is_true_for_the_shipment(
    status: str, ndr: str, shipment: dict[str, object], expected: object
) -> None:
    if isinstance(expected, list):
        expected = (Lifecycle.DONE, ["open_greeting", *expected])
    assert opening(status, ndr, **shipment) == expected


@pytest.mark.parametrize(
    ("reason", "remark", "expected"),
    [
        (
            "CUSTOMER_REFUSED",
            "Customer says not ordered",
            ["open_not_ordered", "ask_deliver_or_return"],
        ),
        ("CUSTOMER_REFUSED", "Refused at door", ["open_refused"]),
        ("CUSTOMER_REFUSED", None, ["open_refused"]),
        # Remark and reason can disagree, and then the reason counts.
        ("CUSTOMER_NOT_REACHABLE", "Customer says not ordered", ["open_not_reachable"]),
    ],
)
def test_not_ordered_is_another_story_than_refused(
    reason: str, remark: str | None, expected: list[str]
) -> None:
    event = NdrEvent(
        ndr_id="N1", awb="A1", reason_code=reason, courier_remark=remark, status="open"
    )
    decision = open_for(event, None, BrandPolicy(), TODAY)
    assert decision.state.lifecycle is Lifecycle.AWAITING_CUSTOMER
    assert [ref.key for ref in decision.replies] == expected


def test_not_ordered_offers_no_return_if_the_brand_keeps_that_for_a_person() -> None:
    event = NdrEvent(
        ndr_id="N1",
        awb="A1",
        reason_code="CUSTOMER_REFUSED",
        courier_remark="Customer says not ordered",
    )
    policy = BrandPolicy(allowed_ops=frozenset(WriteOp) - {WriteOp.RTO})
    keys = [ref.key for ref in open_for(event, None, policy, TODAY).replies]
    assert keys == ["open_not_ordered", "ask_day_slot"]
