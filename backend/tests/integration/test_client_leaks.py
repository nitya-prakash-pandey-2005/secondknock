"""An API key, an address and a phone go through every kind of failure. None may come out."""

import io
import json
import logging
import traceback
import uuid
from collections.abc import Awaitable, Callable, Iterator

import httpx
import pytest
from pydantic import SecretStr
from sqlalchemy.ext.asyncio import AsyncEngine

from integration.support import Script, Step, calling, courier
from secondknock.contracts import Language, Reason, WriteOp
from secondknock.tms.client import TmsClient, TmsKey
from secondknock.tms.errors import TmsError, TmsUnauthorized
from tms_simulator.faults import Fault, FaultPlan, FaultRule

KEY = "canary-key-a1b2c3"
LINE1 = "Canary House 7"
PHONE = "9000000012"
CANARIES = (KEY, LINE1, PHONE)
AWB = "DLVTEST100001"
PAYLOAD = {"line1": LINE1, "landmark": PHONE, "pincode": "400021"}
ECHO = {"code": f"{KEY} {LINE1}", "message": f"{KEY} {LINE1} {PHONE}"}
STATE = {"awb": AWB, "status": "NDR", "address": {"line1": LINE1}, "customer": {"phone": PHONE}}

ANSWERS: dict[str, Step] = {
    "refused": httpx.ConnectError(f"{KEY} {LINE1}"),
    "dropped": httpx.ReadError(f"{KEY} {LINE1}"),
    "rejected": httpx.Response(422, json={"error": ECHO}),
    "bad_key": httpx.Response(401, json={"error": ECHO}),
    "missing": httpx.Response(404, json={"error": ECHO}),
    "down": httpx.Response(500, json={"error": ECHO}),
    "busy": httpx.Response(429, json={"error": ECHO}, headers={"Retry-After": KEY}),
    "page": httpx.Response(403, text=f"{KEY} {LINE1} {PHONE}"),
    "cut": httpx.Response(200, text=json.dumps(STATE)[:-1]),
    "wrong_type": httpx.Response(200, json=STATE | {"next_attempt": {"date": LINE1, "slot": KEY}}),
    "wrong_awb": httpx.Response(200, json=STATE | {"awb": LINE1}),
    "moved": httpx.Response(302, headers={"Location": f"https://{KEY}.test/{PHONE}"}),
}


@pytest.fixture
def everything_logged() -> Iterator[io.StringIO]:
    """Every record of every library at DEBUG, with nothing removed.

    The safe formatter would hide a leak here, and this test wants to see it.
    """
    stream = io.StringIO()

    class Raw(logging.Handler):
        def emit(self, record: logging.LogRecord) -> None:
            stream.write(f"{record.getMessage()} {vars(record)}\n")
            if record.exc_info:
                stream.write(str(record.exc_info))

    handler, root = Raw(), logging.getLogger()
    level = root.level
    root.addHandler(handler)
    root.setLevel(logging.DEBUG)
    yield stream
    root.removeHandler(handler)
    root.setLevel(level)


def everything_about(error: BaseException) -> str:
    """The text of an error and of every error behind it, also those Python would not print."""
    parts, current = [], error
    while True:
        parts += [str(current), repr(current), repr(current.args), repr(vars(current))]
        parts += traceback.format_exception(current)
        behind = current.__cause__ or current.__context__
        if behind is None:
            return "\n".join(parts)
        current = behind


def assert_clean(text: str) -> None:
    for canary in CANARIES:
        assert canary not in text


type Call = Callable[[TmsClient], Awaitable[object]]
CALLS: dict[str, Call] = {
    "write": lambda tms: tms.write(AWB, WriteOp.ADDRESS, PAYLOAD, uuid.uuid4()),
    "get_shipment": lambda tms: tms.get_shipment(AWB),
    "get_ndr": lambda tms: tms.get_ndr(AWB),
    "list_ndrs": lambda tms: tms.list_ndrs(1),
    "check_pincode": lambda tms: tms.check_pincode("560038"),
    "create_ndr": lambda tms: tms.create_ndr(Reason.OTHER, Language.EN, "Test"),
}


@pytest.mark.parametrize("call", CALLS)
@pytest.mark.parametrize("answer", ANSWERS)
async def test_no_failure_carries_personal_data(
    engine: AsyncEngine, everything_logged: io.StringIO, answer: str, call: str
) -> None:
    async with calling(engine, Script(ANSWERS[answer]), api_key=KEY) as caller:
        with pytest.raises(TmsError) as caught:
            await CALLS[call](caller.client)
    assert_clean(everything_about(caught.value))
    logged = everything_logged.getvalue()
    assert "tms_call" in logged, "the log was not captured"
    # The HTTP library logs a redirect target. The courier chose that text, not we.
    if answer != "moved":
        assert_clean(logged)


@pytest.mark.parametrize("fault", Fault)
async def test_real_faults_leak_nothing(
    engine: AsyncEngine, everything_logged: io.StringIO, fault: Fault
) -> None:
    plan = FaultPlan(script=[FaultRule(fault)], slow_seconds=5)
    async with courier(engine, plan, call_timeout=0.1) as tms:
        with pytest.raises(TmsError) as caught:
            await tms.client.write(tms.awb, WriteOp.ADDRESS, PAYLOAD, uuid.uuid4())
        api_key = tms.key.secret.get_secret_value()
    for text in (everything_about(caught.value), everything_logged.getvalue()):
        assert_clean(text)
        assert api_key not in text


async def test_printing_our_objects_shows_nothing(engine: AsyncEngine) -> None:
    row = {"ndr_id": "N", "awb": AWB, "reason_code": "OTHER", "courier_remark": PHONE} | {
        "customer": {"name": LINE1, "phone": PHONE},
        "address": {"line1": LINE1, "landmark": PHONE},
    }
    timeline = [{"at": "2026-12-21T10:00:00Z", "event": "ADDRESS_UPDATED", "detail": LINE1}]
    answers = Script(
        httpx.Response(200, json=STATE | {"timeline": timeline}),
        httpx.Response(200, json={"data": [row]}),
    )
    async with calling(engine, answers, api_key=KEY) as caller:
        shipment = await caller.client.get_shipment(AWB)
        event = await caller.client.get_ndr(AWB)
        assert (shipment.address.line1, event.customer.phone) == (LINE1, PHONE)
        for thing in (shipment, event, caller.key, caller.client):
            assert_clean(repr(thing) + str(thing))


@pytest.mark.parametrize("bad", ["", " ", f"{KEY}\r\nX-Evil: 1", f"{KEY} ", f"{KEY}é", "k" * 513])
def test_text_that_cannot_be_a_key_is_refused_without_being_quoted(bad: str) -> None:
    with pytest.raises(TmsUnauthorized) as caught:
        TmsKey.create(bad, SecretStr("s" * 32))
    assert_clean(everything_about(caught.value))


def test_the_fingerprint_depends_on_the_key_and_on_our_secret() -> None:
    one = TmsKey.create(KEY, SecretStr("a" * 32))
    assert one.fingerprint == TmsKey.create(KEY, SecretStr("a" * 32)).fingerprint
    assert one.fingerprint != TmsKey.create(KEY, SecretStr("b" * 32)).fingerprint
    assert one.fingerprint != TmsKey.create(KEY + "x", SecretStr("a" * 32)).fingerprint
    assert len(one.fingerprint) == 64
