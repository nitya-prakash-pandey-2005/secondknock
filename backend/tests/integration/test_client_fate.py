"""After a write, does the client know whether it happened?

Only two things prove that a write did not happen: every attempt was a 429 or never reached
the courier, or the courier refused before any attempt was in doubt. Once one attempt is in
doubt, only a good answer to the same key removes the doubt. A later refusal does not: the
first attempt may still be on its way, or may be the reason for the refusal.
"""

import asyncio
import json
import uuid
from typing import Any

import httpx
import pytest
from sqlalchemy.exc import OperationalError
from sqlalchemy.ext.asyncio import AsyncEngine

from integration.support import PAYLOADS, Caller, Script, Step, calling
from secondknock.contracts import WriteOp
from secondknock.tms.client import MAX_ATTEMPTS
from secondknock.tms.errors import (
    TmsError,
    TmsNotFound,
    TmsRejected,
    TmsUnauthorized,
    TmsUnavailable,
    TmsUnknownResult,
    TmsWrongShipment,
)
from secondknock.tms.models import ShipmentState

AWB = "DLVTEST100001"
BOOKED = {
    "awb": AWB,
    "status": "REATTEMPT_SCHEDULED",
    "next_attempt": {"date": "2026-12-22", "slot": "morning"},
}


def refusal(status: int, code: str) -> httpx.Response:
    return httpx.Response(status, json={"error": {"code": code, "message": "no"}})


STEPS: dict[str, Step] = {
    # never reached the courier
    "refused": httpx.ConnectError("x"),
    "no_route": httpx.ConnectTimeout("x"),
    "busy": httpx.Response(429, headers={"Retry-After": "1"}),
    # in doubt
    "silent": httpx.ReadTimeout("x"),
    "dropped": httpx.RemoteProtocolError("x"),
    "half_sent": httpx.WriteError("x"),
    "strange": RuntimeError("x"),
    "down": refusal(500, "INTERNAL"),
    "gateway": httpx.Response(502, text="<html>bad gateway</html>"),
    "cut": httpx.Response(200, text=json.dumps(BOOKED)[:40]),
    "error_in_200": refusal(200, "INTERNAL"),
    "moved": httpx.Response(302, headers={"Location": "http://127.0.0.1:1/"}),
    "page": httpx.Response(403, text="<html>blocked</html>"),
    # a clear answer
    "bad_date": refusal(422, "BAD_DATE"),
    "opted_out": refusal(409, "OPTED_OUT"),
    "bad_key": refusal(401, "UNAUTHORIZED"),
    "missing": refusal(404, "NOT_FOUND"),
    "ok": httpx.Response(200, json=BOOKED),
    "replay": httpx.Response(200, json=BOOKED, headers={"idempotent-replay": "true"}),
}


def script(names: str) -> Script:
    return Script(*(STEPS[name] for name in names.split()))


async def book(caller: Caller, **options: float) -> ShipmentState:
    payload = PAYLOADS[WriteOp.REATTEMPT]
    return await caller.client.write(AWB, WriteOp.REATTEMPT, payload, uuid.uuid4(), **options)


async def failure(engine: AsyncEngine, names: str) -> tuple[TmsError, int]:
    """Run one write against the steps. Return its error and the number of requests."""
    steps = script(names)
    async with calling(engine, steps) as caller:
        with pytest.raises(TmsError) as caught:
            await book(caller)
    return caught.value, steps.calls


@pytest.mark.parametrize("names", ["refused", "no_route", "busy", "refused busy", "busy refused"])
async def test_never_delivered_means_it_did_not_happen(engine: AsyncEngine, names: str) -> None:
    error, calls = await failure(engine, names)
    assert type(error) is TmsUnavailable
    assert calls == MAX_ATTEMPTS


@pytest.mark.parametrize(
    ("names", "expected", "calls"),
    [
        ("bad_date", TmsRejected, 1),
        ("opted_out", TmsRejected, 1),
        ("bad_key", TmsUnauthorized, 1),
        ("missing", TmsNotFound, 1),
        ("refused bad_date", TmsRejected, 2),
        ("busy bad_date", TmsRejected, 2),
        ("busy refused bad_key", TmsUnauthorized, 3),
    ],
)
async def test_a_refusal_without_doubt_is_final_and_not_repeated(
    engine: AsyncEngine, names: str, expected: type[TmsError], calls: int
) -> None:
    error, sent = await failure(engine, names)
    assert type(error) is expected
    assert sent == calls


async def test_the_refusal_code_reaches_the_caller(engine: AsyncEngine) -> None:
    error, _ = await failure(engine, "opted_out")
    assert isinstance(error, TmsRejected)
    assert error.code == "OPTED_OUT"


@pytest.mark.parametrize(
    "names",
    [
        "silent",
        "dropped",
        "half_sent",
        "strange",
        "down",
        "gateway",
        "cut",
        "error_in_200",
        "moved",
        # a later "it did not happen" is about the later attempt only
        "silent refused",
        "down busy",
        "busy silent refused",
        "refused cut busy",
    ],
)
async def test_one_doubtful_attempt_keeps_the_result_unknown(
    engine: AsyncEngine, names: str
) -> None:
    error, calls = await failure(engine, names)
    assert type(error) is TmsUnknownResult
    assert calls == MAX_ATTEMPTS


@pytest.mark.parametrize(
    ("names", "calls"),
    [
        ("silent bad_date", 2),
        ("down opted_out", 2),
        ("cut bad_key", 2),
        ("dropped missing", 2),
        ("busy down refused bad_date", 4),
        # A 4xx without the courier's own error code came from something in between.
        ("page", 1),
    ],
)
async def test_a_refusal_after_doubt_stays_unknown(
    engine: AsyncEngine, names: str, calls: int
) -> None:
    error, sent = await failure(engine, names)
    assert type(error) is TmsUnknownResult
    assert sent == calls


@pytest.mark.parametrize(
    ("names", "replayed"),
    [
        ("ok", False),
        ("refused ok", False),
        ("busy ok", False),
        ("silent replay", True),
        ("down cut replay", True),
        ("error_in_200 ok", False),
    ],
)
async def test_a_good_answer_settles_it(engine: AsyncEngine, names: str, replayed: bool) -> None:
    async with calling(engine, script(names)) as caller:
        state = await book(caller)
    assert state.replayed is replayed
    assert state.next_attempt is not None
    assert (state.next_attempt.date.isoformat(), state.next_attempt.slot) == (
        "2026-12-22",
        "morning",
    )


@pytest.mark.parametrize("before", [(), ("down",)])
async def test_an_answer_about_another_shipment_is_not_accepted(
    engine: AsyncEngine, before: tuple[str, ...]
) -> None:
    other = httpx.Response(
        200, json=BOOKED | {"awb": "DLVTEST100002"}, headers={"idempotent-replay": "true"}
    )
    steps = Script(*(STEPS[name] for name in before), other)
    async with calling(engine, steps) as caller:
        with pytest.raises(TmsWrongShipment):
            await book(caller)
    assert steps.calls == len(before) + 1


async def test_every_attempt_sends_the_same_key_and_bytes(engine: AsyncEngine) -> None:
    key = uuid.uuid4()
    payload = {"slot": "evening", "date": "2026-12-22", "note": ""}
    async with calling(engine, script("down silent busy ok")) as caller:
        await caller.client.write(AWB, WriteOp.REATTEMPT, payload, key)
    assert [r.headers["idempotency-key"] for r in caller.sent] == [str(key)] * 4
    [body] = {request.content for request in caller.sent}
    assert json.loads(body) == payload


async def test_the_bytes_do_not_depend_on_the_order_of_the_fields(engine: AsyncEngine) -> None:
    """The body is stored as JSON, and Postgres does not keep the order of the fields."""
    key = uuid.uuid4()
    async with calling(engine, script("ok")) as caller:
        await caller.client.write(AWB, WriteOp.REATTEMPT, {"date": "a", "slot": "b"}, key)
        await caller.client.write(AWB, WriteOp.REATTEMPT, {"slot": "b", "date": "a"}, key)
    assert caller.sent[0].content == caller.sent[1].content


@pytest.mark.parametrize("key", ["", "k1", None])
async def test_a_write_without_a_real_key_is_never_sent(engine: AsyncEngine, key: Any) -> None:
    async with calling(engine, script("ok")) as caller:
        with pytest.raises(TypeError):
            await caller.client.write(AWB, WriteOp.RTO, {}, key)
    assert caller.sent == []


async def test_a_deadline_before_the_first_attempt_means_nothing_happened(
    engine: AsyncEngine,
) -> None:
    async with calling(engine, script("ok")) as caller:
        with pytest.raises(TmsUnavailable):
            await book(caller, deadline=caller.time.timer())
    assert caller.sent == []


async def test_a_deadline_after_a_doubtful_attempt_means_unknown(engine: AsyncEngine) -> None:
    async with calling(engine, script("down")) as caller:
        end = caller.time.timer() + 2
        with pytest.raises(TmsUnknownResult):
            await book(caller, deadline=end)
        assert caller.time.timer() <= end
    assert 1 < len(caller.sent) < MAX_ATTEMPTS


async def test_a_long_retry_after_gives_up_at_once_instead_of_sleeping(
    engine: AsyncEngine,
) -> None:
    busy = httpx.Response(429, headers={"Retry-After": "53"})
    async with calling(engine, Script(busy)) as caller:
        with pytest.raises(TmsUnavailable):
            await book(caller, deadline=caller.time.timer() + 20)
        assert sum(caller.time.slept) < 20
    assert len(caller.sent) == 1


async def test_a_broken_database_does_not_hide_a_doubtful_write(
    engine: AsyncEngine, monkeypatch: pytest.MonkeyPatch
) -> None:
    lost = OperationalError("x", None, Exception())

    async def fail(*args: object, **kwargs: object) -> None:
        raise lost

    async with calling(engine, script("down")) as caller:
        real = caller.limiter.acquire

        async def fail_later(*args: object, **kwargs: object) -> None:
            await (fail() if caller.sent else real(caller.key.fingerprint, "customer"))

        monkeypatch.setattr(caller.limiter, "acquire", fail_later)
        with pytest.raises(TmsUnknownResult):
            await book(caller)

    async with calling(engine, script("busy")) as caller:
        monkeypatch.setattr(caller.limiter, "pause", fail)
        with pytest.raises(OperationalError):
            await book(caller)


async def test_a_stuck_database_does_not_outlast_the_deadline(engine: AsyncEngine) -> None:
    async with calling(engine, script("ok")) as caller, engine.begin() as blocker:
        await caller.limiter._lock(blocker, caller.key.fingerprint)
        async with asyncio.timeout(3):
            with pytest.raises(TmsUnavailable):
                await book(caller, deadline=caller.time.timer() + 0.2)
    assert caller.sent == []
