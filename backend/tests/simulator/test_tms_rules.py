"""The courier's rules, as observed on the real sandbox on 24 December 2026.

Each test states one observed fact. If the sandbox changes, change the test first.
"""

from collections.abc import Iterator
from datetime import datetime

import httpx
import pytest

from secondknock.clock import IST
from tms_simulator.app import SimulatorApp, create_app
from tms_simulator.clock import ManualClock
from tms_simulator.faults import FaultPlan, Operation
from tms_simulator.server import serve

MONDAY = datetime(2026, 12, 21, 10, 0, tzinfo=IST)
THURSDAY = datetime(2026, 12, 24, 10, 0, tzinfo=IST)
SLOT = {"date": "2026-12-22", "slot": "morning"}
ADDRESS = {"line1": "Flat 5, Test Street", "pincode": "400021"}


@pytest.fixture
def clock() -> ManualClock:
    return ManualClock(MONDAY)


@pytest.fixture
def app(clock: ManualClock) -> SimulatorApp:
    return create_app(FaultPlan(), clock)


@pytest.fixture
def key(app: SimulatorApp) -> str:
    return app.new_key()


@pytest.fixture
def awb(app: SimulatorApp, key: str) -> str:
    return app.seed_shipment(key)


@pytest.fixture
def tms(app: SimulatorApp, key: str) -> Iterator[httpx.Client]:
    headers = {"Authorization": f"Bearer {key}"}
    with serve(app) as url, httpx.Client(base_url=url, headers=headers) as client:
        yield client


def code(response: httpx.Response) -> tuple[int, str]:
    return response.status_code, response.json()["error"]["code"]


def keyed(value: str) -> dict[str, str]:
    return {"Idempotency-Key": value}


# Keys and limits


def test_a_key_comes_from_the_sandbox_endpoint(tms: httpx.Client) -> None:
    created = tms.post("/v1/sandbox/tenants", json={"name": "test"})
    assert created.status_code == 201
    assert created.json().keys() == {"tenant_id", "api_key", "ndr_events"}
    new_key = created.json()["api_key"]
    response = tms.get("/v1/ndr", headers={"Authorization": f"Bearer {new_key}"})
    assert response.status_code == 200


@pytest.mark.parametrize("header", ["Bearer wrong", "", "Basic abc"])
def test_a_bad_key_is_401(tms: httpx.Client, awb: str, header: str) -> None:
    headers = {"Authorization": header}
    assert code(tms.get("/v1/ndr", headers=headers)) == (401, "UNAUTHORIZED")
    write = tms.post(f"/v1/shipments/{awb}/rto", headers=headers, json={})
    assert code(write) == (401, "UNAUTHORIZED")


def test_the_31st_call_in_a_minute_is_429_with_retry_after(
    app: SimulatorApp, tms: httpx.Client, awb: str, clock: ManualClock
) -> None:
    assert tms.get("/v1/ndr").status_code == 200
    clock.advance(7)
    assert [tms.get("/v1/ndr").status_code for _ in range(29)] == [200] * 29

    blocked = tms.post(f"/v1/shipments/{awb}/reattempt", json=SLOT)
    assert blocked.status_code == 429
    assert blocked.json() == {"error": {"code": "RATE_LIMITED", "message": "Too many requests"}}
    assert blocked.headers["retry-after"] == "53"
    assert app.effects(awb) == []

    clock.advance(52)
    assert tms.get("/v1/ndr").status_code == 429
    clock.advance(1)
    assert tms.get("/v1/ndr").status_code == 200


def test_the_limit_is_per_key(app: SimulatorApp, tms: httpx.Client) -> None:
    for _ in range(31):
        last = tms.get("/v1/ndr")
    assert last.status_code == 429
    other = {"Authorization": f"Bearer {app.new_key()}"}
    assert tms.get("/v1/ndr", headers=other).status_code == 200


def test_a_key_cannot_see_the_shipments_of_another_key(
    app: SimulatorApp, tms: httpx.Client
) -> None:
    foreign = app.seed_shipment(app.new_key())
    assert code(tms.get(f"/v1/shipments/{foreign}")) == (404, "NOT_FOUND")


# Idempotency


def test_a_reused_key_replays_the_first_response_and_has_no_effect(
    app: SimulatorApp, tms: httpx.Client, awb: str
) -> None:
    path = f"/v1/shipments/{awb}/reattempt"
    first = tms.post(path, json=SLOT, headers=keyed("k1"))
    again = tms.post(path, json=SLOT, headers=keyed("k1"))
    assert first.status_code == again.status_code == 200
    assert "idempotent-replay" not in first.headers
    assert again.headers["idempotent-replay"] == "true"
    assert again.json() == first.json()
    assert len(app.effects(awb)) == 1


def test_a_key_is_global_across_body_endpoint_and_shipment(
    app: SimulatorApp, key: str, tms: httpx.Client, awb: str
) -> None:
    other = app.seed_shipment(key)
    first = tms.post(f"/v1/shipments/{awb}/reattempt", json=SLOT, headers=keyed("k1"))
    others = [
        (awb, "reattempt", {"date": "2026-12-23", "slot": "evening"}),
        (awb, "rto", {"reason": "refused"}),
        (other, "reattempt", SLOT),
        ("NO-SUCH-AWB", "reattempt", SLOT),
        (other, "address", {"line1": "B-17", "pincode": "1"}),
    ]
    for shipment, action, body in others:
        reply = tms.post(f"/v1/shipments/{shipment}/{action}", json=body, headers=keyed("k1"))
        assert reply.status_code == 200
        assert reply.headers["idempotent-replay"] == "true"
        assert reply.json() == first.json()
    assert len(app.effects(awb)) == 1
    assert app.effects(other) == []


def test_two_api_keys_may_use_the_same_idempotency_key(
    app: SimulatorApp, tms: httpx.Client, awb: str
) -> None:
    other_key = app.new_key()
    other = app.seed_shipment(other_key)
    tms.post(f"/v1/shipments/{awb}/reattempt", json=SLOT, headers=keyed("k1"))
    headers = keyed("k1") | {"Authorization": f"Bearer {other_key}"}
    reply = tms.post(f"/v1/shipments/{other}/reattempt", json=SLOT, headers=headers)
    assert "idempotent-replay" not in reply.headers
    assert len(app.effects(other)) == 1


def test_a_replay_is_the_old_response_even_after_the_shipment_changed(
    tms: httpx.Client, awb: str
) -> None:
    path = f"/v1/shipments/{awb}/reattempt"
    first = tms.post(path, json=SLOT, headers=keyed("k1"))
    tms.post(path, json={"date": "2026-12-23", "slot": "evening"}, headers=keyed("k2"))
    assert tms.post(path, json=SLOT, headers=keyed("k1")).json() == first.json()


def test_a_422_is_not_stored_against_the_key(
    app: SimulatorApp, tms: httpx.Client, awb: str
) -> None:
    path = f"/v1/shipments/{awb}/reattempt"
    bad = tms.post(path, json=SLOT | {"slot": "night"}, headers=keyed("k1"))
    assert bad.status_code == 422
    good = tms.post(path, json=SLOT, headers=keyed("k1"))
    assert good.status_code == 200
    assert "idempotent-replay" not in good.headers
    assert len(app.effects(awb)) == 1


def test_without_a_key_a_repeat_has_a_second_effect(
    app: SimulatorApp, tms: httpx.Client, awb: str
) -> None:
    for _ in range(2):
        assert tms.post(f"/v1/shipments/{awb}/reattempt", json=SLOT).status_code == 200
    assert len(app.effects(awb)) == 2


# What a write changes


def test_an_effect_records_the_operation_payload_and_key(
    app: SimulatorApp, tms: httpx.Client, awb: str
) -> None:
    tms.post(f"/v1/shipments/{awb}/address", json=ADDRESS, headers=keyed("k1"))
    tms.post(f"/v1/shipments/{awb}/reattempt", json=SLOT)
    recorded = [(e.operation, dict(e.payload), e.idempotency_key) for e in app.effects(awb)]
    assert recorded == [
        (Operation.ADDRESS, ADDRESS, "k1"),
        (Operation.REATTEMPT, SLOT, None),
    ]


def test_asking_for_effects_of_an_unknown_shipment_is_an_error(app: SimulatorApp) -> None:
    # An empty list would let a test with a mistyped AWB pass.
    with pytest.raises(KeyError):
        app.effects("NO-SUCH-AWB")


def test_an_address_update_leaves_the_status_ndr(tms: httpx.Client, awb: str) -> None:
    assert tms.post(f"/v1/shipments/{awb}/address", json=ADDRESS).status_code == 200
    shipment = tms.get(f"/v1/shipments/{awb}").json()
    assert shipment["status"] == "NDR"
    assert shipment["address"]["line1"] == ADDRESS["line1"]
    assert shipment["address"]["pincode"] == ADDRESS["pincode"]
    assert shipment["next_attempt"] is None


def test_prepaid_is_pending_with_a_link_and_leaves_the_status_ndr(
    tms: httpx.Client, awb: str
) -> None:
    reply = tms.post(f"/v1/shipments/{awb}/payment-mode", json={"mode": "prepaid"})
    assert reply.status_code == 200
    shipment = tms.get(f"/v1/shipments/{awb}").json()
    assert shipment["status"] == "NDR"
    assert shipment["payment_mode"] == "PREPAID_PENDING"
    assert shipment["payment_link"] == f"https://pay.dellivery.example/{awb}"
    assert shipment["next_attempt"] is None


def test_a_reattempt_closes_the_ndr(tms: httpx.Client, awb: str) -> None:
    def listed(status: str) -> list[str]:
        response = tms.get("/v1/ndr", params={"status": status})
        return [event["awb"] for event in response.json()["data"]]

    assert (listed("open"), listed("closed")) == ([awb], [])
    tms.post(f"/v1/shipments/{awb}/reattempt", json=SLOT)
    assert (listed("open"), listed("closed")) == ([], [awb])
    assert tms.get(f"/v1/shipments/{awb}").json()["status"] == "REATTEMPT_SCHEDULED"


def test_a_second_reattempt_replaces_the_first_and_adds_to_the_timeline(
    tms: httpx.Client, awb: str
) -> None:
    path = f"/v1/shipments/{awb}"
    later = {"date": "2026-12-23", "slot": "evening"}
    tms.post(f"{path}/reattempt", json=SLOT)
    first = tms.get(path).json()
    tms.post(f"{path}/reattempt", json=later)
    second = tms.get(path).json()
    assert (first["next_attempt"], second["next_attempt"]) == (SLOT, later)
    assert len(second["timeline"]) == len(first["timeline"]) + 1


def test_after_opt_out_every_other_write_is_409_before_any_other_check(
    app: SimulatorApp, tms: httpx.Client, awb: str
) -> None:
    assert tms.post(f"/v1/shipments/{awb}/opt-out", json={}).status_code == 200
    # Empty bodies are invalid too, so this also proves the order of the checks.
    for action in ["reattempt", "address", "payment-mode", "rto"]:
        for body in [SLOT | ADDRESS | {"mode": "prepaid"}, {}]:
            refused = tms.post(f"/v1/shipments/{awb}/{action}", json=body)
            assert refused.status_code == 409
            assert refused.json() == {
                "error": {"code": "OPTED_OUT", "message": "Customer opted out of messages"}
            }
    assert [effect.operation for effect in app.effects(awb)] == [Operation.OPT_OUT]


def test_a_second_opt_out_with_a_new_key_is_a_second_effect(
    app: SimulatorApp, tms: httpx.Client, awb: str
) -> None:
    path = f"/v1/shipments/{awb}/opt-out"
    replies = [tms.post(path, json={}, headers={"Idempotency-Key": k}) for k in ("a", "b", "a")]
    assert [reply.status_code for reply in replies] == [200, 200, 200]
    assert [effect.operation for effect in app.effects(awb)] == [Operation.OPT_OUT] * 2
    timeline = tms.get(f"/v1/shipments/{awb}").json()["timeline"]
    assert [(e["event"], e["detail"]) for e in timeline[1:]] == [("CUSTOMER_OPTED_OUT", "")] * 2


def test_an_address_without_a_landmark_erases_the_old_one_but_keeps_the_city(
    tms: httpx.Client, awb: str
) -> None:
    path = f"/v1/shipments/{awb}/address"
    tms.post(path, json={**ADDRESS, "landmark": "Near park", "city": "Mumbai"})
    reply = tms.post(path, json={"line1": "15 Test Street", "pincode": "400021"})
    assert reply.json()["address"] == {
        "line1": "15 Test Street",
        "landmark": None,
        "city": "Mumbai",
        "pincode": "400021",
    }


def test_opt_out_after_a_booking_keeps_the_booking(tms: httpx.Client, awb: str) -> None:
    tms.post(f"/v1/shipments/{awb}/reattempt", json=SLOT)
    reply = tms.post(f"/v1/shipments/{awb}/opt-out", json={})
    assert reply.status_code == 200
    assert reply.json()["opted_out"] is True
    assert reply.json()["next_attempt"] == SLOT


def test_opt_out_leaves_the_ndr_open_and_rto_closes_it(
    app: SimulatorApp, key: str, tms: httpx.Client, awb: str
) -> None:
    returned = app.seed_shipment(key)
    opted_out = tms.post(f"/v1/shipments/{awb}/opt-out", json={}).json()
    rto = tms.post(f"/v1/shipments/{returned}/rto", json={"reason": "refused"}).json()
    assert (opted_out["status"], rto["status"]) == ("NDR", "RTO_CONFIRMED")
    for name, status in ((awb, "open"), (returned, "closed")):
        [event] = tms.get("/v1/ndr", params={"awb": name}).json()["data"]
        assert event["status"] == status


def test_the_list_holds_open_events_and_its_rows_do_not_say_so(
    app: SimulatorApp, key: str, tms: httpx.Client, awb: str
) -> None:
    closed = app.seed_shipment(key)
    tms.post(f"/v1/shipments/{closed}/rto", json={"reason": "refused"})

    def rows(**params: str) -> list[dict[str, object]]:
        return list(tms.get("/v1/ndr", params=params).json()["data"])

    assert [row["awb"] for row in rows()] == [row["awb"] for row in rows(status="open")] == [awb]
    assert [row["awb"] for row in rows(status="closed")] == [closed]
    assert rows(status="nonsense") == []
    assert not any("status" in row for row in rows() + rows(status="closed"))
    # The wanted status counts for nothing when we ask about one shipment.
    assert [row["status"] for row in rows(awb=closed, status="open")] == ["closed"]


def test_opt_out_is_per_shipment(app: SimulatorApp, key: str, tms: httpx.Client, awb: str) -> None:
    other = app.seed_shipment(key)
    tms.post(f"/v1/shipments/{awb}/opt-out", json={})
    assert tms.post(f"/v1/shipments/{other}/reattempt", json=SLOT).status_code == 200


def test_a_reattempt_after_rto_is_accepted(app: SimulatorApp, tms: httpx.Client, awb: str) -> None:
    assert tms.post(f"/v1/shipments/{awb}/rto", json={"reason": "refused"}).status_code == 200
    assert tms.post(f"/v1/shipments/{awb}/reattempt", json=SLOT).status_code == 200
    assert [e.operation for e in app.effects(awb)] == [Operation.RTO, Operation.REATTEMPT]


def test_rto_after_a_reattempt_leaves_the_next_attempt_filled(tms: httpx.Client, awb: str) -> None:
    tms.post(f"/v1/shipments/{awb}/reattempt", json=SLOT)
    tms.post(f"/v1/shipments/{awb}/rto", json={"reason": "refused"})
    assert tms.get(f"/v1/shipments/{awb}").json()["next_attempt"] == SLOT


# Address and pincode


@pytest.mark.parametrize(
    ("body", "expected"),
    [
        ({"line1": "B-17", "pincode": "560038"}, "BAD_ADDRESS"),
        ({"pincode": "560038"}, "BAD_ADDRESS"),
        ({"line1": "B-17A", "pincode": "56003"}, "BAD_PINCODE"),
        ({"line1": "B-17 A", "pincode": "5600381"}, "BAD_PINCODE"),
        ({"line1": "B-17 A", "pincode": "56003A"}, "BAD_PINCODE"),
        ({"line1": "B-17 A", "pincode": "५६००३८"}, "BAD_PINCODE"),
        ({"line1": "B-17 A"}, "BAD_PINCODE"),
        ({"line1": "B-17 A", "pincode": "302001"}, "NOT_SERVICEABLE"),
        ({"line1": "B-17 A", "pincode": "700001"}, "NOT_SERVICEABLE"),
        ({"line1": "B-17 A", "pincode": "999999"}, "NOT_SERVICEABLE"),
    ],
)
def test_a_bad_address_is_422_and_changes_nothing(
    app: SimulatorApp, tms: httpx.Client, awb: str, body: dict[str, str], expected: str
) -> None:
    before = tms.get(f"/v1/shipments/{awb}").json()
    assert code(tms.post(f"/v1/shipments/{awb}/address", json=body)) == (422, expected)
    assert tms.get(f"/v1/shipments/{awb}").json() == before
    assert app.effects(awb) == []


def test_a_short_line1_gets_the_misleading_message(tms: httpx.Client, awb: str) -> None:
    body = {"line1": "B-17", "pincode": "560038"}
    reply = tms.post(f"/v1/shipments/{awb}/address", json=body)
    assert "line1 is required" in reply.json()["error"]["message"]


@pytest.mark.parametrize(
    "pincode",
    ["560038", "400021", "500032", "411021", "110016", "226010", "800012", "600020", "641012"],
)
def test_served_pincodes(tms: httpx.Client, awb: str, pincode: str) -> None:
    checked = tms.get(f"/v1/pincodes/{pincode}").json()
    assert checked == {"pincode": pincode, "valid": True, "serviceable": True}
    body = {"line1": "B-17A", "pincode": pincode}
    assert tms.post(f"/v1/shipments/{awb}/address", json=body).status_code == 200


@pytest.mark.parametrize(
    ("pincode", "valid"),
    [("302001", True), ("700001", True), ("999999", True), ("5600", False), ("56003A", False)],
)
def test_the_pincode_check_answers_200_even_for_a_malformed_pincode(
    tms: httpx.Client, pincode: str, valid: bool
) -> None:
    reply = tms.get(f"/v1/pincodes/{pincode}")
    assert reply.status_code == 200
    assert reply.json() == {"pincode": pincode, "valid": valid, "serviceable": False}


# Dates


@pytest.mark.parametrize(
    ("now", "day", "expected"),
    [
        (MONDAY, "2026-12-20", "BAD_DATE"),
        (MONDAY, "2026-12-21", None),
        (MONDAY, "2026-12-24", None),
        (MONDAY, "2026-12-25", "BAD_DATE"),
        (MONDAY, "22-12-2026", "BAD_DATE"),
        (MONDAY, "20261222", "BAD_DATE"),
        (MONDAY, "2026-12-32", "BAD_DATE"),
        (MONDAY, None, "BAD_DATE"),
        (THURSDAY, "2026-12-26", None),
        (THURSDAY, "2026-12-27", "SUNDAY"),
        (THURSDAY, "2026-12-28", "BAD_DATE"),
        # 00:01 in India on the 24th is still the 23rd in UTC.
        (datetime(2026, 12, 24, 0, 1, tzinfo=IST), "2026-12-23", "BAD_DATE"),
        (datetime(2026, 12, 24, 0, 1, tzinfo=IST), "2026-12-24", None),
    ],
)
def test_the_date_window(
    app: SimulatorApp,
    tms: httpx.Client,
    awb: str,
    clock: ManualClock,
    now: datetime,
    day: str | None,
    expected: str | None,
) -> None:
    clock.at = now
    body = {"date": day, "slot": "morning"}
    reply = tms.post(f"/v1/shipments/{awb}/reattempt", json=body)
    if expected is None:
        assert reply.status_code == 200
        assert reply.json()["next_attempt"]["date"] == day
    else:
        assert code(reply) == (422, expected)
    assert len(app.effects(awb)) == (expected is None)


@pytest.mark.parametrize("slot", ["night", "Morning", "", None])
def test_a_bad_slot_is_422(tms: httpx.Client, awb: str, slot: str | None) -> None:
    reply = tms.post(f"/v1/shipments/{awb}/reattempt", json=SLOT | {"slot": slot})
    assert code(reply) == (422, "BAD_SLOT")


@pytest.mark.parametrize("slot", ["morning", "afternoon", "evening"])
def test_the_three_slots(tms: httpx.Client, awb: str, slot: str) -> None:
    reply = tms.post(f"/v1/shipments/{awb}/reattempt", json=SLOT | {"slot": slot})
    assert reply.json()["next_attempt"]["slot"] == slot


# Reading


def test_pages_are_capped_at_50_and_new_ndrs_are_not_on_the_first(
    app: SimulatorApp, key: str, tms: httpx.Client
) -> None:
    for _ in range(60):
        app.seed_shipment(key)
    created = tms.post("/v1/sandbox/ndr", json={"reason_code": "COD_NOT_READY"})
    assert created.status_code == 201
    new = created.json()["awb"]

    first = tms.get("/v1/ndr", params={"status": "open", "per_page": 200}).json()
    assert len(first["data"]) == 50
    assert (first["next_page"], first["total"]) == (2, 61)
    assert new not in [event["awb"] for event in first["data"]]

    second = tms.get("/v1/ndr", params={"status": "open", "per_page": 200, "page": 2}).json()
    assert second["next_page"] is None
    assert new in [event["awb"] for event in second["data"]]
    assert len({event["awb"] for event in first["data"] + second["data"]}) == 61


def test_the_last_page_may_be_exactly_full(app: SimulatorApp, key: str, tms: httpx.Client) -> None:
    for _ in range(4):
        app.seed_shipment(key)
    page = tms.get("/v1/ndr", params={"per_page": 2, "page": 2}).json()
    assert len(page["data"]) == 2
    assert page["next_page"] is None


def test_one_ndr_can_be_read_by_awb(app: SimulatorApp, key: str, tms: httpx.Client) -> None:
    app.seed_shipment(key)
    wanted = app.seed_shipment(key, reason_code="ADDRESS_ISSUE", language="ta")
    (event,) = tms.get("/v1/ndr", params={"awb": wanted}).json()["data"]
    assert event["awb"] == wanted
    assert event["reason_code"] == "ADDRESS_ISSUE"
    assert event["customer"]["preferred_language"] == "ta"


def test_an_unknown_awb_is_404_for_a_shipment_but_an_empty_ndr_list(tms: httpx.Client) -> None:
    assert code(tms.get("/v1/shipments/NOPE")) == (404, "NOT_FOUND")
    assert code(tms.post("/v1/shipments/NOPE/rto", json={})) == (404, "NOT_FOUND")
    listed = tms.get("/v1/ndr", params={"awb": "NOPE"})
    assert listed.status_code == 200
    assert listed.json()["data"] == []


# Sandbox events


def test_sandbox_events_share_a_phone_and_accept_any_text(tms: httpx.Client) -> None:
    bodies = [
        {"reason_code": "COD_NOT_READY", "language": "hi", "customer_name": "Test One"},
        {"reason_code": "made up reason", "language": "klingon"},
    ]
    events = []
    for body in bodies:
        awb = tms.post("/v1/sandbox/ndr", json=body).json()["awb"]
        events += tms.get("/v1/ndr", params={"awb": awb}).json()["data"]
    assert [event["customer"]["phone"] for event in events] == ["9000000001"] * 2
    assert [event["reason_code"] for event in events] == ["COD_NOT_READY", "made up reason"]
    assert [event["customer"]["preferred_language"] for event in events] == ["hi", "klingon"]
    assert events[0]["customer"]["name"] == "Test One"


def test_a_sandbox_remark_can_contradict_the_reason(tms: httpx.Client) -> None:
    awb = tms.post("/v1/sandbox/ndr", json={"reason_code": "ADDRESS_ISSUE"}).json()["awb"]
    (event,) = tms.get("/v1/ndr", params={"awb": awb}).json()["data"]
    assert event["reason_code"] == "ADDRESS_ISSUE"
    assert event["courier_remark"] == "No answer on phone"


# Exact response shapes. Captured on the real sandbox; the values here are our own.

EVENT_KEYS = {
    "ndr_id",
    "awb",
    "brand",
    "reason_code",
    "courier_remark",
    "attempt_no",
    "attempted_at",
    "payment_mode",
    "cod_amount",
    "customer",
    "address",
    "items",
}
FIRST_ADDRESS = {"line1": "Flat 1, Example Street", "city": "Bengaluru", "pincode": "560038"}


def test_a_write_answers_without_brand_amount_or_timeline(tms: httpx.Client, awb: str) -> None:
    reply = tms.post(f"/v1/shipments/{awb}/rto", json={"reason": "refused"})
    assert reply.json() == {
        "awb": awb,
        "status": "RTO_CONFIRMED",
        "next_attempt": None,
        "address": FIRST_ADDRESS,
        "payment_mode": "COD",
        "payment_link": None,
        "opted_out": False,
    }


def test_reading_a_shipment_omits_the_payment_link_until_it_exists(
    tms: httpx.Client, awb: str
) -> None:
    before = tms.get(f"/v1/shipments/{awb}").json()
    assert before == {
        "awb": awb,
        "brand": "Test Brand",
        "status": "NDR",
        "payment_mode": "COD",
        "cod_amount": 499,
        "address": FIRST_ADDRESS,
        "next_attempt": None,
        "opted_out": False,
        "timeline": [
            {
                "at": "2026-12-21T04:30:00.000Z",
                "event": "DELIVERY_FAILED",
                "detail": "CUSTOMER_NOT_REACHABLE",
            }
        ],
    }
    tms.post(f"/v1/shipments/{awb}/payment-mode", json={"mode": "prepaid"})
    after = tms.get(f"/v1/shipments/{awb}").json()
    assert after.keys() == before.keys() | {"payment_link"}


def test_the_timeline_names_each_event_and_describes_it_in_text(
    tms: httpx.Client, awb: str
) -> None:
    tms.post(f"/v1/shipments/{awb}/address", json=ADDRESS | {"landmark": "Near park"})
    tms.post(f"/v1/shipments/{awb}/payment-mode", json={"mode": "prepaid"})
    tms.post(f"/v1/shipments/{awb}/reattempt", json=SLOT | {"note": "call first"})
    shipment = tms.get(f"/v1/shipments/{awb}").json()
    assert shipment["address"]["landmark"] == "Near park"
    assert [(entry["event"], entry["detail"]) for entry in shipment["timeline"]] == [
        ("DELIVERY_FAILED", "CUSTOMER_NOT_REACHABLE"),
        ("ADDRESS_UPDATED", "Flat 5, Test Street, 400021"),
        ("PAYMENT_LINK_SENT", f"https://pay.dellivery.example/{awb}"),
        ("REATTEMPT_SCHEDULED", "2026-12-22 morning: call first"),
    ]


def test_an_ndr_event_keeps_the_details_of_the_failed_attempt(tms: httpx.Client, awb: str) -> None:
    tms.post(f"/v1/shipments/{awb}/address", json=ADDRESS)
    tms.post(f"/v1/shipments/{awb}/payment-mode", json={"mode": "prepaid"})
    page = tms.get("/v1/ndr", params={"awb": awb}).json()
    (event,) = page.pop("data")
    assert page == {"page": 1, "per_page": 1, "total": 1, "next_page": None}
    assert event.keys() == EVENT_KEYS | {"status"}
    assert event["address"] == FIRST_ADDRESS
    assert event["payment_mode"] == "COD"


def test_a_created_ndr_is_returned_without_a_status(tms: httpx.Client) -> None:
    created = tms.post("/v1/sandbox/ndr", json={"reason_code": "COD_NOT_READY"})
    assert created.json().keys() == EVENT_KEYS


def test_error_messages(tms: httpx.Client, awb: str) -> None:
    def error(response: httpx.Response) -> dict[str, str]:
        found: dict[str, str] = response.json()["error"]
        return found

    path = f"/v1/shipments/{awb}"
    assert error(tms.post(f"{path}/payment-mode", json={"mode": "cod"})) == {
        "code": "BAD_MODE",
        "message": "Only prepaid is supported",
    }
    # 3 January is a Sunday, but the range is checked first.
    body = {"date": "2027-01-03", "slot": "morning"}
    assert error(tms.post(f"{path}/reattempt", json=body)) == {
        "code": "BAD_DATE",
        "message": "date must be between 2026-12-21 and 2026-12-24",
    }
    assert error(tms.get("/v1/ndr", headers={"Authorization": "Bearer wrong"})) == {
        "code": "UNAUTHORIZED",
        "message": "Missing or invalid API key",
    }
