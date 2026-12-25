"""The courier of compose.demo.yaml has what a visitor needs, and its bad habit."""

import uuid
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

import httpx
import pytest

from secondknock.admin import _DEMO_BRANDS
from secondknock.config import Settings
from secondknock.contracts import Reason
from tms_simulator.__main__ import BRANDS, create_demo
from tms_simulator.app import SimulatorApp
from tms_simulator.server import serve

# As in deploy/demo.yaml.
KEY = "key-SIM0001"
TODAY = timedelta(hours=Settings.model_fields["new_failure_hours"].default)


@pytest.fixture
def app() -> SimulatorApp:
    return create_demo()


@pytest.fixture
def courier(app: SimulatorApp) -> Iterator[httpx.Client]:
    with serve(app) as url, httpx.Client(base_url=url) as client:
        client.headers["Authorization"] = f"Bearer {KEY}"
        yield client


def test_there_is_work_for_polling_and_for_simulated_customers(courier: httpx.Client) -> None:
    events = courier.get("/v1/ndr").json()["data"]
    now = datetime.now(UTC)
    ages = [now - datetime.fromisoformat(event["attempted_at"]) for event in events]
    assert sum(age < TODAY for age in ages) >= 10
    assert sum(age > timedelta(days=1) for age in ages) >= 20
    # The newest is at the end, as on the real sandbox.
    assert ages == sorted(ages, reverse=True)


def test_reasons_and_brands_are_the_ones_we_know(courier: httpx.Client) -> None:
    events = courier.get("/v1/ndr").json()["data"]
    assert {event["reason_code"] for event in events} == set(Reason) - {Reason.OTHER}
    assert {event["brand"] for event in events} == set(BRANDS) == set(_DEMO_BRANDS)


def test_a_visitor_gets_a_parcel_and_may_type_their_own_pincode(courier: httpx.Client) -> None:
    parcel = courier.post("/v1/sandbox/ndr", json={"reason_code": Reason.ADDRESS}).json()
    assert parcel["brand"] == BRANDS[0]
    served = {
        pincode: courier.get(f"/v1/pincodes/{pincode}").json()["serviceable"]
        for pincode in ("400069", "110092", "400001", "4000", "४०००६९")
    }
    assert served == {
        "400069": True,
        "110092": True,
        "400001": False,
        "4000": False,
        "४०००६९": False,
    }
    path = f"/v1/shipments/{parcel['awb']}/address"
    refused = courier.post(path, json={"line1": "Flat 302, Example Heights", "pincode": "400001"})
    assert refused.status_code == 422


def test_it_loses_answers_but_not_the_work(app: SimulatorApp, courier: httpx.Client) -> None:
    lost = 0
    for _ in range(12):
        awb = courier.post("/v1/sandbox/ndr", json={}).json()["awb"]
        try:
            courier.post(
                f"/v1/shipments/{awb}/opt-out", headers={"Idempotency-Key": str(uuid.uuid4())}
            )
        except httpx.RemoteProtocolError:
            lost += 1
        assert len(app.effects(awb)) == 1
    assert lost >= 1
