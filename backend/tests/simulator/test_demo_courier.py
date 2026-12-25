"""The courier of compose.demo.yaml has what a visitor needs, and its bad habit."""

import uuid
from collections.abc import Iterator
from datetime import datetime, timedelta

import httpx
import pytest

from secondknock.admin import _DEMO_BRANDS
from secondknock.clock import IST
from secondknock.contracts import Reason
from tms_simulator.__main__ import BRANDS, MOST_NEW, NEW_EVERY, DemoCourier
from tms_simulator.app import SimulatorApp
from tms_simulator.server import serve

# As in deploy/demo.yaml.
KEY = "key-SIM0001"


class Watch:
    """A clock that moves when the test says so."""

    def __init__(self) -> None:
        self.at = datetime(2026, 12, 29, 10, 0, tzinfo=IST)

    def now(self) -> datetime:
        return self.at


@pytest.fixture
def watch() -> Watch:
    return Watch()


@pytest.fixture
def app(watch: Watch) -> SimulatorApp:
    return DemoCourier(watch)


@pytest.fixture
def courier(app: SimulatorApp) -> Iterator[httpx.Client]:
    with serve(app) as url, httpx.Client(base_url=url) as client:
        client.headers["Authorization"] = f"Bearer {KEY}"
        yield client


def failures(courier: httpx.Client) -> list[datetime]:
    first = courier.get("/v1/ndr").json()
    pages = range(2, -(-first["total"] // first["per_page"]) + 1)
    rest = [courier.get("/v1/ndr", params={"page": page}).json() for page in pages]
    events = [event for page in (first, *rest) for event in page["data"]]
    return [datetime.fromisoformat(event["attempted_at"]) for event in events]


def test_some_failures_are_older_than_the_shop(courier: httpx.Client, watch: Watch) -> None:
    ages = [watch.at - at for at in failures(courier)]
    # The simulated customers take the ones that are older than a day.
    assert sum(age > timedelta(days=1) for age in ages) >= 20
    assert min(ages) >= timedelta(hours=1)
    # The newest is at the end, as on the real sandbox.
    assert ages == sorted(ages, reverse=True)


def test_new_failures_come_while_it_runs(courier: httpx.Client, watch: Watch) -> None:
    before = failures(courier)
    watch.at += 4 * NEW_EVERY + NEW_EVERY / 2
    new = failures(courier)[len(before) :]
    assert [at - before[-1] for at in new] == [
        timedelta(hours=1) + number * NEW_EVERY for number in (1, 2, 3, 4)
    ]
    # Somebody forgets to switch it off. It does not go on for ever.
    watch.at += timedelta(days=30)
    assert len(failures(courier)) == len(before) + MOST_NEW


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
