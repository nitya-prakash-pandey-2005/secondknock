"""Odd but legal answers. The real API leaves fields out and may add new ones."""

from typing import Any

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncEngine

from integration.support import Script, calling
from secondknock.contracts import PincodeStatus
from secondknock.tms.client import MAX_ATTEMPTS
from secondknock.tms.errors import TmsUnavailable

AWB = "DLVTEST100001"
ROW = {"ndr_id": "N1", "awb": AWB, "reason_code": "SOMETHING_NEW"}


def answer(content: Any) -> Script:
    return Script(httpx.Response(200, json=content))


async def test_a_shipment_with_only_the_needed_fields(engine: AsyncEngine) -> None:
    body = {"awb": AWB, "status": "SOMETHING_NEW", "extra": {"a": [1]}, "replayed": True}
    async with calling(engine, answer(body)) as caller:
        state = await caller.client.get_shipment(AWB)
    assert state.status == "SOMETHING_NEW"
    assert state.next_attempt is None
    assert state.address.line1 is None
    assert state.opted_out is False
    assert state.replayed is False, "only the header may say so"


async def test_the_latest_of_several_failed_attempts(engine: AsyncEngine) -> None:
    rows = [
        ROW | {"ndr_id": "old", "attempted_at": "2026-12-19T10:00:00.000Z"},
        ROW | {"ndr_id": "new", "attempted_at": "2026-12-21T10:00:00.000Z"},
        ROW | {"ndr_id": "undated"},
    ]
    async with calling(engine, answer({"data": rows})) as caller:
        assert (await caller.client.get_ndr(AWB)).ndr_id == "new"


async def test_one_broken_row_does_not_hide_the_page(engine: AsyncEngine) -> None:
    page = {"data": [ROW, {"ndr_id": 5}, "x", ROW], "page": 1, "total": 4, "next_page": None}
    async with calling(engine, answer(page)) as caller:
        found = await caller.client.list_ndrs(1)
    assert (len(found.events), found.unreadable) == (2, 2)


@pytest.mark.parametrize(
    "body",
    [
        {"awb": "DLVTEST100002", "status": "NDR"},  # another shipment
        {"awb": AWB},
        {"awb": AWB, "status": "NDR", "next_attempt": {"date": "soon"}},
        [],
        None,
        "text",
    ],
)
async def test_a_read_that_makes_no_sense_is_retried_then_unavailable(
    engine: AsyncEngine, body: Any
) -> None:
    steps = answer(body)
    async with calling(engine, steps) as caller:
        with pytest.raises(TmsUnavailable):
            await caller.client.get_shipment(AWB)
    assert steps.calls == MAX_ATTEMPTS


@pytest.mark.parametrize("body", [{}, {"data": None}, {"data": [ROW | {"awb": "OTHER"}]}])
async def test_a_senseless_ndr_answer_is_not_called_unknown_shipment(
    engine: AsyncEngine, body: Any
) -> None:
    async with calling(engine, answer(body)) as caller:
        with pytest.raises(TmsUnavailable):
            await caller.client.get_ndr(AWB)


async def test_deeply_nested_json_is_only_a_bad_answer(engine: AsyncEngine) -> None:
    async with calling(engine, Script(httpx.Response(200, text="[" * 200_000))) as caller:
        with pytest.raises(TmsUnavailable):
            await caller.client.get_shipment(AWB)


async def test_a_pincode_answer_must_be_about_that_pincode(engine: AsyncEngine) -> None:
    good = {"pincode": "560038", "valid": True, "serviceable": True}
    async with calling(engine, answer(good)) as caller:
        assert await caller.client.check_pincode("560038") is PincodeStatus.OK
        with pytest.raises(TmsUnavailable):
            await caller.client.check_pincode("400021")


@pytest.mark.parametrize(
    ("header", "waited"),
    [("7", 7), ("0", 1), ("-5", 60), ("soon", 60), ("", 60), ("9" * 400, 60), ("999999", 300)],
)
async def test_retry_after_is_read_with_care(engine: AsyncEngine, header: str, waited: int) -> None:
    steps = Script(
        httpx.Response(429, headers={"Retry-After": header}),
        httpx.Response(200, json={"awb": AWB, "status": "NDR"}),
    )
    async with calling(engine, steps) as caller:
        await caller.client.get_shipment(AWB, deadline=caller.time.timer() + 1000)
        assert waited - 0.1 < sum(caller.time.slept) < waited + 0.5


async def test_backoff_grows(engine: AsyncEngine) -> None:
    async with calling(engine, Script(httpx.Response(500)), jitter=lambda: 1.0) as caller:
        with pytest.raises(TmsUnavailable):
            await caller.client.get_shipment(AWB)
        assert caller.time.slept == [0.5, 1.0, 2.0, 4.0]
