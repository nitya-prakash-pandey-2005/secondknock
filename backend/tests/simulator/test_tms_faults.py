"""What each fault does to the client, and whether the write really happened."""

import asyncio
import json
import time
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime

import httpx
import pytest

from secondknock.clock import IST
from tms_simulator.app import SimulatorApp, create_app
from tms_simulator.clock import ManualClock
from tms_simulator.faults import Fault, FaultPlan, FaultRule, Operation
from tms_simulator.server import serve

MONDAY = datetime(2026, 12, 21, 10, 0, tzinfo=IST)
SLOT = {"date": "2026-12-22", "slot": "morning"}
KEY = {"Idempotency-Key": "k1"}
WRITES = {
    Operation.ADDRESS: {"line1": "Flat 5, Test Street", "pincode": "400021"},
    Operation.PREPAID: {"mode": "prepaid"},
    Operation.REATTEMPT: SLOT,
    Operation.RTO: {"reason": "refused"},
    Operation.OPT_OUT: {},
}


@dataclass
class Run:
    app: SimulatorApp
    tms: httpx.Client
    awb: str

    def write(
        self, operation: Operation = Operation.REATTEMPT, headers: dict[str, str] | None = KEY
    ) -> httpx.Response:
        path = f"/v1/shipments/{self.awb}/{operation}"
        return self.tms.post(path, json=WRITES[operation], headers=headers)

    def count(self) -> int:
        return len(self.app.effects(self.awb))


@contextmanager
def running(plan: FaultPlan, timeout: float = 5.0) -> Iterator[Run]:
    app = create_app(plan, ManualClock(MONDAY))
    key = app.new_key()
    awb = app.seed_shipment(key)
    headers = {"Authorization": f"Bearer {key}"}
    with serve(app) as url, httpx.Client(base_url=url, headers=headers, timeout=timeout) as tms:
        yield Run(app, tms, awb)


def once(fault: Fault) -> FaultPlan:
    return FaultPlan(script=[FaultRule(fault, nth=1)], slow_seconds=0.4)


@pytest.mark.parametrize("operation", WRITES)
def test_a_lost_response_is_a_dropped_connection_after_the_write(operation: Operation) -> None:
    with running(once(Fault.LOST_RESPONSE)) as run:
        with pytest.raises(httpx.RemoteProtocolError, match="without sending a response"):
            run.write(operation)
        assert run.count() == 1

        retry = run.write(operation)
        assert retry.status_code == 200
        assert retry.headers["idempotent-replay"] == "true"
        assert run.count() == 1


def test_retrying_a_lost_response_without_a_key_books_twice() -> None:
    with running(once(Fault.LOST_RESPONSE)) as run:
        with pytest.raises(httpx.RemoteProtocolError):
            run.write(headers=None)
        assert run.write(headers=None).status_code == 200
        assert run.count() == 2


def test_only_the_second_reattempt_loses_its_response() -> None:
    rule = FaultRule(Fault.LOST_RESPONSE, operation=Operation.REATTEMPT, nth=2)
    with running(FaultPlan(script=[rule])) as run:
        assert run.write(headers=None).status_code == 200
        assert run.write(Operation.ADDRESS, headers=None).status_code == 200
        with pytest.raises(httpx.RemoteProtocolError):
            run.write(headers=None)
        assert run.count() == 3


def test_a_timeout_is_silence_after_the_write() -> None:
    with running(once(Fault.TIMEOUT), timeout=0.3) as run:
        with pytest.raises(httpx.ReadTimeout):
            run.write()
        assert run.count() == 1
        assert run.write().headers["idempotent-replay"] == "true"


def test_a_hanging_connection_is_dropped_in_the_end() -> None:
    plan = FaultPlan(script=[FaultRule(Fault.TIMEOUT)], hang_seconds=0.2)
    with running(plan) as run, pytest.raises(httpx.RemoteProtocolError):
        run.write()


def test_an_error_after_the_write_is_500_with_an_effect() -> None:
    with running(once(Fault.ERROR_AFTER)) as run:
        assert run.write().status_code == 500
        assert run.count() == 1
        assert run.write().headers["idempotent-replay"] == "true"
        assert run.count() == 1


def test_an_error_before_the_write_is_500_without_an_effect() -> None:
    with running(once(Fault.ERROR_BEFORE)) as run:
        assert run.write().status_code == 500
        assert run.count() == 0
        retry = run.write()
        assert retry.status_code == 200
        assert "idempotent-replay" not in retry.headers
        assert run.count() == 1


def test_an_injected_rate_limit_has_no_effect() -> None:
    plan = FaultPlan(script=[FaultRule(Fault.RATE_LIMIT, nth=1)], retry_after_seconds=9)
    with running(plan) as run:
        blocked = run.write()
        assert blocked.status_code == 429
        assert blocked.headers["retry-after"] == "9"
        assert run.count() == 0
        assert run.write().status_code == 200


def test_malformed_is_a_200_that_does_not_parse_after_the_write() -> None:
    with running(once(Fault.MALFORMED)) as run:
        broken = run.write()
        assert broken.status_code == 200
        with pytest.raises(json.JSONDecodeError):
            broken.json()
        assert run.count() == 1
        # The stored response is whole: only the first delivery was damaged.
        assert run.write().json()["next_attempt"] == SLOT


def test_an_error_inside_a_200_has_no_effect() -> None:
    with running(once(Fault.ERROR_IN_200)) as run:
        fake = run.write()
        assert fake.status_code == 200
        assert "error" in fake.json()
        assert run.count() == 0
        assert run.write().json()["next_attempt"] == SLOT


def test_slow_is_a_normal_answer_that_comes_late() -> None:
    with running(once(Fault.SLOW)) as run:
        started = time.monotonic()
        assert run.write().status_code == 200
        assert time.monotonic() - started >= 0.4
        assert run.count() == 1


@pytest.mark.parametrize(("headers", "expected"), [(KEY, 1), (None, 2)])
def test_a_slow_write_still_lands_after_the_client_gave_up(
    headers: dict[str, str] | None, expected: int
) -> None:
    with running(once(Fault.SLOW), timeout=0.1) as run:
        with pytest.raises(httpx.ReadTimeout):
            run.write(headers=headers)
        assert run.count() == 0
        run.tms.timeout = httpx.Timeout(5)
        assert run.write(headers=headers).status_code == 200
        time.sleep(0.6)
        assert run.count() == expected


def test_reads_can_fail_too() -> None:
    script = [
        FaultRule(Fault.ERROR_BEFORE, operation=Operation.LIST_NDR),
        FaultRule(Fault.LOST_RESPONSE, operation=Operation.SHIPMENT),
    ]
    with running(FaultPlan(script=script)) as run:
        assert run.tms.get("/v1/ndr").status_code == 500
        with pytest.raises(httpx.RemoteProtocolError):
            run.tms.get(f"/v1/shipments/{run.awb}")
        assert run.tms.get("/v1/pincodes/560038").status_code == 200


def test_a_replay_can_be_lost_again() -> None:
    script = [FaultRule(Fault.LOST_RESPONSE, operation=Operation.REATTEMPT)]
    with running(FaultPlan(script=script)) as run:
        for _ in range(3):
            with pytest.raises(httpx.RemoteProtocolError):
                run.write()
        assert run.count() == 1


def test_calls_refused_by_the_real_limit_do_not_use_up_a_fault() -> None:
    rule = FaultRule(Fault.ERROR_BEFORE, operation=Operation.REATTEMPT, nth=1)
    app = create_app(FaultPlan(script=[rule]), clock := ManualClock(MONDAY))
    key = app.new_key()
    awb = app.seed_shipment(key)
    headers = {"Authorization": f"Bearer {key}"}
    with serve(app) as url, httpx.Client(base_url=url, headers=headers) as tms:
        run = Run(app, tms, awb)
        for _ in range(30):
            tms.get("/v1/ndr")
        assert run.write().status_code == 429
        clock.advance(60)
        assert run.write().status_code == 500


def test_simultaneous_requests_with_one_key_have_one_effect() -> None:
    with running(FaultPlan()) as run, ThreadPoolExecutor(10) as pool:
        replies = list(pool.map(lambda _: run.write(), range(20)))
        assert [reply.status_code for reply in replies] == [200] * 20
        assert sum("idempotent-replay" not in reply.headers for reply in replies) == 1
        assert run.count() == 1


@pytest.mark.parametrize("fault", [Fault.LOST_RESPONSE, Fault.TIMEOUT])
def test_a_dropped_connection_is_never_faked_without_a_real_port(fault: Fault) -> None:
    app = create_app(FaultPlan(script=[FaultRule(fault)]), ManualClock(MONDAY))
    key = app.new_key()
    awb = app.seed_shipment(key)

    async def call() -> None:
        transport = httpx.ASGITransport(app)
        async with httpx.AsyncClient(transport=transport, base_url="http://tms") as tms:
            headers = {"Authorization": f"Bearer {key}"}
            await tms.post(f"/v1/shipments/{awb}/reattempt", json=SLOT, headers=headers)

    with pytest.raises(RuntimeError, match="real connection"):
        asyncio.run(call())
    assert app.effects(awb) == []


def test_the_server_stops_while_a_request_still_hangs() -> None:
    with ThreadPoolExecutor(1) as pool:
        with running(FaultPlan(script=[FaultRule(Fault.TIMEOUT)]), timeout=30) as run:
            hanging = pool.submit(run.write)
            while run.count() == 0:
                time.sleep(0.01)
            started = time.monotonic()
        with pytest.raises(httpx.TransportError):
            hanging.result(timeout=5)
        assert time.monotonic() - started < 5
