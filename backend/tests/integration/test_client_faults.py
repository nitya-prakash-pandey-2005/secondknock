"""The client against the simulated courier on a real port, with every fault it can produce."""

import asyncio
import json
import socket
import uuid
from collections.abc import AsyncIterator

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncEngine
from starlette.responses import PlainTextResponse, StreamingResponse
from starlette.types import Receive, Scope, Send

from integration.support import PAYLOADS, calling, courier
from secondknock.contracts import PincodeStatus, WriteOp
from secondknock.tms.client import MAX_RESPONSE_BYTES
from secondknock.tms.errors import (
    TmsNotFound,
    TmsRejected,
    TmsUnauthorized,
    TmsUnavailable,
    TmsUnknownResult,
    TmsWrongShipment,
)
from secondknock.tms.limiter import CALLS_PER_WINDOW
from tms_simulator.faults import Fault, FaultPlan, FaultRule, Operation

# The first attempt wrote, so the retry gets the stored answer.
WRITTEN_FIRST_TIME = {
    Fault.LOST_RESPONSE,
    Fault.TIMEOUT,
    Fault.ERROR_AFTER,
    Fault.MALFORMED,
}


def once(fault: Fault) -> FaultPlan:
    return FaultPlan(script=[FaultRule(fault, nth=1)], slow_seconds=0.05)


def always(fault: Fault) -> FaultPlan:
    return FaultPlan(script=[FaultRule(fault)])


@pytest.mark.parametrize("op", WriteOp)
@pytest.mark.parametrize("fault", Fault)
async def test_one_fault_still_gives_exactly_one_effect(
    engine: AsyncEngine, fault: Fault, op: WriteOp
) -> None:
    async with courier(engine, once(fault), call_timeout=0.3) as tms:
        state = await tms.client.write(tms.awb, op, PAYLOADS[op], uuid.uuid4())
        assert len(tms.app.effects(tms.awb)) == 1
        assert state.replayed is (fault in WRITTEN_FIRST_TIME)
        assert len(tms.sent) == (1 if fault is Fault.SLOW else 2)


async def test_the_answer_shows_what_the_courier_did(engine: AsyncEngine) -> None:
    async with courier(engine) as tms:

        async def write(op: WriteOp) -> object:
            return await tms.client.write(tms.awb, op, PAYLOADS[op], uuid.uuid4())

        await write(WriteOp.ADDRESS)
        await write(WriteOp.PREPAID)
        state = await tms.client.write(
            tms.awb, WriteOp.REATTEMPT, PAYLOADS[WriteOp.REATTEMPT], uuid.uuid4()
        )
        assert state.status == "REATTEMPT_SCHEDULED"
        assert state.next_attempt is not None
        assert state.next_attempt.date.isoformat() == "2026-12-22"
        assert state.next_attempt.slot == "morning"
        assert (state.address.line1, state.address.pincode) == ("Flat 5, Test Street", "400021")
        assert state.address.landmark is None
        assert state.payment_mode == "PREPAID_PENDING"
        assert state.payment_link
        assert not state.opted_out
        assert state.timeline == ()

        read = await tms.client.get_shipment(tms.awb)
        assert read.brand == "Test Brand"
        assert read.cod_amount == 499
        assert [entry.event for entry in read.timeline] == [
            "DELIVERY_FAILED",
            "ADDRESS_UPDATED",
            "PAYMENT_LINK_SENT",
            "REATTEMPT_SCHEDULED",
        ]
        same = {"brand", "cod_amount", "timeline"}
        assert read.model_dump(exclude=same) == state.model_dump(exclude=same)


async def test_the_payload_arrives_complete_with_its_empty_fields(engine: AsyncEngine) -> None:
    async with courier(engine) as tms:
        payload = PAYLOADS[WriteOp.ADDRESS]
        await tms.client.write(tms.awb, WriteOp.ADDRESS, payload, uuid.uuid4())
        [effect] = tms.app.effects(tms.awb)
        assert effect.payload == payload
        assert payload["landmark"] == ""


async def test_an_opted_out_shipment_is_a_refusal(engine: AsyncEngine) -> None:
    async with courier(engine) as tms:
        await tms.client.write(tms.awb, WriteOp.OPT_OUT, {}, uuid.uuid4())
        with pytest.raises(TmsRejected) as caught:
            await tms.client.write(tms.awb, WriteOp.RTO, {}, uuid.uuid4())
        assert caught.value.code == "OPTED_OUT"
        assert len(tms.sent) == 2


async def test_a_key_used_for_another_shipment_is_noticed(engine: AsyncEngine) -> None:
    async with courier(engine) as tms:
        [api_key] = [tms.key.secret.get_secret_value()]
        other = tms.app.seed_shipment(api_key)
        key = uuid.uuid4()
        await tms.client.write(tms.awb, WriteOp.RTO, {}, key)
        with pytest.raises(TmsWrongShipment):
            await tms.client.write(other, WriteOp.RTO, {}, key)
        assert tms.app.effects(other) == []


async def test_a_key_used_for_another_action_shows_the_old_answer(engine: AsyncEngine) -> None:
    async with courier(engine) as tms:
        key = uuid.uuid4()
        await tms.client.write(tms.awb, WriteOp.RTO, {}, key)
        state = await tms.client.write(tms.awb, WriteOp.OPT_OUT, {}, key)
        assert state.replayed
        assert not state.opted_out


@pytest.mark.parametrize(
    ("fault", "expected"),
    [
        (Fault.LOST_RESPONSE, None),  # the replay is lost too
        (Fault.ERROR_AFTER, None),
        (Fault.MALFORMED, None),
        (Fault.ERROR_BEFORE, None),  # we cannot see that it did not happen
        (Fault.ERROR_IN_200, None),
        (Fault.RATE_LIMIT, TmsUnavailable),
    ],
)
async def test_a_fault_that_never_ends(
    engine: AsyncEngine, fault: Fault, expected: type[Exception] | None
) -> None:
    async with courier(engine, always(fault)) as tms:
        with pytest.raises(expected or TmsUnknownResult) as caught:
            await tms.client.write(tms.awb, WriteOp.RTO, {}, uuid.uuid4())
        assert type(caught.value) is (expected or TmsUnknownResult)
        with pytest.raises(TmsUnavailable):
            await tms.client.get_shipment(tms.awb)


async def test_nobody_listens_so_nothing_happened(engine: AsyncEngine) -> None:
    with socket.socket() as unused:
        unused.bind(("127.0.0.1", 0))
        url = f"http://127.0.0.1:{unused.getsockname()[1]}"
        async with calling(engine, url) as caller:
            with pytest.raises(TmsUnavailable):
                await caller.client.write("DLVTEST100001", WriteOp.RTO, {}, uuid.uuid4())


@pytest.mark.parametrize("fault", Fault)
async def test_reads_recover_from_every_fault(engine: AsyncEngine, fault: Fault) -> None:
    async with courier(engine, once(fault), call_timeout=0.3) as tms:
        assert (await tms.client.get_shipment(tms.awb)).status == "NDR"


async def test_ndr_events_are_a_snapshot(engine: AsyncEngine) -> None:
    async with courier(engine) as tms:
        await tms.client.write(tms.awb, WriteOp.ADDRESS, PAYLOADS[WriteOp.ADDRESS], uuid.uuid4())
        event = await tms.client.get_ndr(tms.awb)
        assert event.awb == tms.awb
        assert event.reason_code == "CUSTOMER_NOT_REACHABLE"
        assert event.customer.phone == "9000000001"
        assert event.customer.preferred_language is None
        assert event.address.pincode == "560038"
        assert event.attempted_at == tms.time.clock.now()


async def test_pages(engine: AsyncEngine) -> None:
    async with courier(engine) as tms:
        for _ in range(50):
            tms.app.seed_shipment(tms.key.secret.get_secret_value())
        first, second = await tms.client.list_ndrs(1), await tms.client.list_ndrs(2)
        assert (len(first.events), first.next_page, first.total) == (50, 2, 51)
        assert (len(second.events), second.next_page, second.page) == (1, None, 2)
        assert first.unreadable == 0


async def test_pincodes(engine: AsyncEngine) -> None:
    async with courier(engine) as tms:
        check = tms.client.check_pincode
        assert await check("560038") is PincodeStatus.OK
        assert await check("700001") is PincodeStatus.NOT_SERVED
        assert len(tms.sent) == 2
        for wrong in ("5600", "5600381", "५६००३८", "../ndr", "", "560038\n"):
            assert await check(wrong) is PincodeStatus.BAD_FORMAT
        assert len(tms.sent) == 2


@pytest.mark.parametrize("awb", ["DLVUNKNOWN1", "../ndr", "a/b", "x?y=1", "", "@evil", "A\n"])
async def test_an_unknown_or_impossible_awb_is_not_found(engine: AsyncEngine, awb: str) -> None:
    async with courier(engine) as tms:
        with pytest.raises(TmsNotFound):
            await tms.client.get_ndr(awb)
        with pytest.raises(TmsNotFound):
            await tms.client.get_shipment(awb)
        with pytest.raises(TmsNotFound):
            await tms.client.write(awb, WriteOp.RTO, {}, uuid.uuid4())
        assert len(tms.sent) in (0, 3)


async def test_a_wrong_api_key(engine: AsyncEngine) -> None:
    async with courier(engine) as tms, calling(engine, tms.app, api_key="other") as stranger:
        with pytest.raises(TmsUnauthorized):
            await stranger.client.get_ndr(tms.awb)
        assert len(stranger.sent) == 1


async def test_the_client_never_meets_the_couriers_limit(engine: AsyncEngine) -> None:
    """One clock drives the client, the limiter and the courier's own window."""
    async with courier(engine) as tms:
        statuses = []

        async def note(response: httpx.Response) -> None:
            statuses.append(response.status_code)

        tms.client._http.event_hooks["response"].append(note)
        for _ in range(CALLS_PER_WINDOW * 2 + 5):
            await tms.client.check_pincode("560038")
        assert statuses == [200] * (CALLS_PER_WINDOW * 2 + 5)
        assert 60 <= sum(tms.time.slept) <= 130


async def test_a_429_is_waited_out(engine: AsyncEngine) -> None:
    plan = FaultPlan(script=[FaultRule(Fault.RATE_LIMIT, nth=1)], retry_after_seconds=53)
    async with courier(engine, plan) as tms:
        await tms.client.write(tms.awb, WriteOp.RTO, {}, uuid.uuid4())
        assert 52.9 < sum(tms.time.slept) < 55
        assert len(tms.app.effects(tms.awb)) == 1


async def test_an_endless_answer_ends_at_the_timeout(engine: AsyncEngine) -> None:
    """Each byte comes quickly, so only a limit on the whole call can stop it."""

    async def drip() -> AsyncIterator[bytes]:
        while True:
            yield b" "
            await asyncio.sleep(0.02)

    async def app(scope: Scope, receive: Receive, send: Send) -> None:
        await StreamingResponse(drip(), media_type="application/json")(scope, receive, send)

    async with calling(engine, app, call_timeout=0.1) as caller:
        async with asyncio.timeout(2):
            with pytest.raises(TmsUnknownResult):
                await caller.client.write("DLVTEST100001", WriteOp.RTO, {}, uuid.uuid4())


async def test_a_huge_answer_is_dropped(engine: AsyncEngine) -> None:
    valid = json.dumps({"awb": "DLVTEST100001", "status": "NDR"})

    async def app(scope: Scope, receive: Receive, send: Send) -> None:
        await PlainTextResponse(valid + " " * MAX_RESPONSE_BYTES)(scope, receive, send)

    async with calling(engine, app) as caller:
        with pytest.raises(TmsUnavailable):
            await caller.client.get_shipment("DLVTEST100001")


async def test_a_redirect_is_never_followed_and_cookies_are_not_kept(engine: AsyncEngine) -> None:
    visits: list[str] = []

    async def app(scope: Scope, receive: Receive, send: Send) -> None:
        visits.append(scope["path"])
        cookies = [value for name, value in scope["headers"] if name == b"cookie"]
        assert cookies == []
        headers = {"Location": "/elsewhere", "Set-Cookie": "session=other-tenant"}
        await PlainTextResponse("", 302, headers)(scope, receive, send)

    async with calling(engine, app) as caller:
        with pytest.raises(TmsUnavailable):
            await caller.client.get_shipment("DLVTEST100001")
    assert set(visits) == {"/v1/shipments/DLVTEST100001"}


def test_operations_have_the_same_names_here_and_in_the_simulator() -> None:
    assert {op.value for op in WriteOp} <= {op.value for op in Operation}
