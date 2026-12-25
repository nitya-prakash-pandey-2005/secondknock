"""Calls the courier's API and says honestly what happened.

A lost answer is the dangerous case: the courier may have booked the delivery although we saw
an error. So each attempt of a write is judged on its own. Either it certainly did not
happen, or it is in doubt. One doubtful attempt keeps the whole write in doubt until the
courier gives a good answer to the same key. No later error removes the doubt.
"""

import asyncio
import datetime as dt
import hashlib
import hmac
import json
import logging
import random
import re
import time
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass
from enum import StrEnum
from http.cookiejar import DefaultCookiePolicy
from typing import Any, Self, cast
from uuid import UUID

import httpx
from pydantic import SecretStr, ValidationError

from secondknock.config import Settings
from secondknock.contracts import Language, PincodeStatus, Reason, WriteOp
from secondknock.tms.errors import (
    RejectCode,
    TmsError,
    TmsNotFound,
    TmsRejected,
    TmsUnauthorized,
    TmsUnavailable,
    TmsUnknownResult,
    TmsWrongShipment,
)
from secondknock.tms.limiter import Limiter, LimiterTimeout, Priority
from secondknock.tms.models import NdrEvent, NdrPage, ShipmentState
from secondknock.tms.port import DEFAULT_TOTAL_SECONDS, EVENTS_PER_PAGE

CALL_TIMEOUT_SECONDS = 5.0
MAX_ATTEMPTS = 5
FIRST_BACKOFF_SECONDS = 0.5
# Used when a 429 does not say how long to wait: the whole window.
DEFAULT_RETRY_AFTER_SECONDS = 60
MAX_RESPONSE_BYTES = 512 * 1024

_NEVER = dt.datetime.min.replace(tzinfo=dt.UTC)
_API_KEY = re.compile(r"[!-~]{1,512}")
_AWB = re.compile(r"[A-Za-z0-9_-]{1,64}")
_PINCODE = re.compile(r"[0-9]{6}")

_random_share = random.SystemRandom().random
_log = logging.getLogger(__name__)


class ReadOp(StrEnum):
    GET_NDR = "get_ndr"
    LIST_NDRS = "list_ndrs"
    GET_SHIPMENT = "get_shipment"
    CHECK_PINCODE = "check_pincode"


class SandboxOp(StrEnum):
    CREATE_NDR = "create_ndr"


class TmsEvent(StrEnum):
    CALL = "tms_call"
    LIMITER_FAILED = "tms_limiter_failed"


class _Outcome(StrEnum):
    """How one attempt ended, and so whether a write may have happened."""

    ANSWERED = "answered"  # yes, or an earlier attempt did it
    REFUSED = "refused"  # no
    NOT_SENT = "not_sent"  # no
    RATE_LIMITED = "rate_limited"  # no
    NO_ANSWER = "no_answer"  # maybe
    SERVER_ERROR = "server_error"  # maybe
    UNREADABLE = "unreadable"  # maybe
    WRONG_SHIPMENT = "wrong_shipment"  # maybe


_DOUBTFUL = frozenset(
    {_Outcome.NO_ANSWER, _Outcome.SERVER_ERROR, _Outcome.UNREADABLE, _Outcome.WRONG_SHIPMENT}
)


@dataclass(frozen=True, slots=True)
class TmsKey:
    """An API key and the keyed hash that stands for it in the database and the limiter."""

    secret: SecretStr
    fingerprint: str

    @classmethod
    def create(cls, api_key: str, server_secret: SecretStr) -> Self:
        """Raises TmsUnauthorized for text that cannot be a key.

        Such text would fail inside the HTTP library, whose error quotes the header.
        """
        if _API_KEY.fullmatch(api_key) is None:
            raise TmsUnauthorized
        message = b"tms-key:" + api_key.encode()
        digest = hmac.new(server_secret.get_secret_value().encode(), message, hashlib.sha256)
        return cls(SecretStr(api_key), digest.hexdigest())


def open_http(settings: Settings) -> httpx.AsyncClient:
    """The one HTTP client for the courier. Its address comes from settings and nowhere else."""
    http = httpx.AsyncClient(
        base_url=settings.tms_base_url,
        follow_redirects=False,
        # Ignore proxy settings in the environment: they would send the key somewhere else.
        trust_env=False,
    )
    # All tenants share this client, so a cookie set for one must not be sent for another.
    http.cookies.jar.set_policy(DefaultCookiePolicy(allowed_domains=[]))
    return http


@dataclass(frozen=True, slots=True)
class _Request[T]:
    op: ReadOp | SandboxOp | WriteOp
    method: str
    path: str
    parse: Callable[[Any, bool], T]
    params: Mapping[str, str] | None = None
    headers: Mapping[str, str] | None = None
    body: bytes | None = None

    @property
    def writes(self) -> bool:
        return isinstance(self.op, WriteOp)


@dataclass(frozen=True, slots=True)
class _Attempt[T]:
    outcome: _Outcome
    value: T | None = None
    error: TmsError | None = None  # set when another attempt cannot help
    retry_after: int = 0
    status_code: int | None = None


class _WrongShipment(Exception):
    """Internal: the answer is readable but about another AWB."""


class TmsClient:
    """The courier's API for one key.

    `deadline` is a moment on `timer`, so by default `time.monotonic() + seconds`. It is not a
    `Clock` time: that clock decides Indian dates and may be fixed in tests, and a deadline on
    a clock that stands still would never come. A call ends by its deadline, however many
    retries are left.

    A cancelled write is in doubt too, and no error can say so. Whoever cancels must treat it
    like TmsUnknownResult.
    """

    def __init__(
        self,
        key: TmsKey,
        limiter: Limiter,
        http: httpx.AsyncClient,
        *,
        priority: Priority = "customer",
        call_timeout: float = CALL_TIMEOUT_SECONDS,
        timer: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        jitter: Callable[[], float] = _random_share,
    ) -> None:
        self._key = key
        self._limiter = limiter
        self._http = http
        self._priority: Priority = priority
        self._call_timeout = call_timeout
        self._timer = timer
        self._sleep = sleep
        self._jitter = jitter

    async def get_ndr(self, awb: str, *, deadline: float | None = None) -> NdrEvent:
        """Return the latest failed attempt of a shipment.

        It is a snapshot of that moment. Its address and payment mode never change, whatever
        is written later: for the current values use `get_shipment`.
        """

        def parse(body: Any, replayed: bool) -> NdrEvent | None:
            events = [NdrEvent.model_validate(row) for row in body["data"]]
            if any(event.awb != awb for event in events):
                raise _WrongShipment
            return max(events, key=lambda event: event.attempted_at or _NEVER, default=None)

        _check_awb(awb)
        request = _Request(ReadOp.GET_NDR, "GET", "/v1/ndr", parse, params={"awb": awb})
        event = await self._call(request, deadline)
        if event is None:
            raise TmsNotFound
        return event

    async def list_ndrs(self, page: int, *, deadline: float | None = None) -> NdrPage:
        """Return one page of up to 50 failed attempts that are open. New ones may be on any
        page."""

        def parse(body: Any, replayed: bool) -> NdrPage:
            events, unreadable = [], 0
            for row in body["data"]:
                try:
                    event = NdrEvent.model_validate(row)
                except ValidationError:
                    unreadable += 1
                else:
                    # The rows do not say that they are open. We have asked for nothing else.
                    events.append(event.model_copy(update={"status": event.status or "open"}))
            content = body | {"events": events, "unreadable": unreadable}
            return NdrPage.model_validate(content)

        params = {"status": "open", "page": str(page), "per_page": str(EVENTS_PER_PAGE)}
        request = _Request(ReadOp.LIST_NDRS, "GET", "/v1/ndr", parse, params=params)
        return await self._call(request, deadline)

    async def get_shipment(self, awb: str, *, deadline: float | None = None) -> ShipmentState:
        """Return the shipment as it is now. Only this shows the current address and payment
        mode; `get_ndr` and `list_ndrs` keep showing the ones from the failed attempt."""
        _check_awb(awb)
        path = f"/v1/shipments/{awb}"
        request = _Request(ReadOp.GET_SHIPMENT, "GET", path, _shipment_parser(awb))
        return await self._call(request, deadline)

    async def check_pincode(self, pin: str, *, deadline: float | None = None) -> PincodeStatus:
        """Never returns UNCHECKED: if the courier does not answer, TmsUnavailable is raised."""

        def parse(body: Any, replayed: bool) -> PincodeStatus:
            if body["pincode"] != pin:
                raise _WrongShipment
            if body["valid"] is not True:
                return PincodeStatus.BAD_FORMAT
            return PincodeStatus.OK if body["serviceable"] is True else PincodeStatus.NOT_SERVED

        # Saves a call, and keeps anything but six digits out of the URL.
        if _PINCODE.fullmatch(pin) is None:
            return PincodeStatus.BAD_FORMAT
        request = _Request(ReadOp.CHECK_PINCODE, "GET", f"/v1/pincodes/{pin}", parse)
        return await self._call(request, deadline)

    async def create_ndr(
        self,
        reason: Reason,
        language: Language,
        customer_name: str,
        *,
        deadline: float | None = None,
    ) -> NdrEvent:
        """Make a new failed delivery. Only the sandbox can do that.

        This has no idempotency key. After a lost answer the retry makes a second shipment.
        That one hurts nobody: polling knows the names that we give and leaves it alone.
        """

        def parse(body: Any, replayed: bool) -> NdrEvent:
            # The answer has no status, and what has just been made is open.
            return NdrEvent.model_validate({"status": "open"} | body)

        content = {
            "reason_code": reason.value,
            "language": language.value,
            "customer_name": customer_name,
        }
        body = json.dumps(content).encode()
        headers = {"Content-Type": "application/json"}
        path = "/v1/sandbox/ndr"
        request = _Request(SandboxOp.CREATE_NDR, "POST", path, parse, headers=headers, body=body)
        return await self._call(request, deadline)

    async def write(
        self,
        awb: str,
        op: WriteOp,
        payload: Mapping[str, str],
        idempotency_key: UUID,
        *,
        deadline: float | None = None,
    ) -> ShipmentState:
        """Do one courier action and return the shipment as the courier answered.

        The caller must compare the answer with what it asked for: a key that was used before
        returns its old answer with status 200, whatever is asked now.

        The payload is sent exactly as given, empty fields too. The courier erases a landmark
        that is missing from an address, so leaving a field out is never harmless.

        TmsUnknownResult means it may have happened. See errors.py for the other errors.
        """
        # Without a key, a retry would book twice. "None" as text would pass as a key.
        if not isinstance(idempotency_key, UUID):
            raise TypeError("idempotency_key must be a UUID")
        _check_awb(awb)
        # Sorted, so the same payload gives the same bytes after a trip through the database.
        body = json.dumps(dict(payload), sort_keys=True).encode()
        headers = {"Idempotency-Key": str(idempotency_key), "Content-Type": "application/json"}
        path = f"/v1/shipments/{awb}/{op.value}"
        request = _Request(op, "POST", path, _shipment_parser(awb), headers=headers, body=body)
        return await self._call(request, deadline)

    async def _call[T](self, request: _Request[T], deadline: float | None) -> T:
        end = self._timer() + DEFAULT_TOTAL_SECONDS if deadline is None else deadline
        in_doubt = False
        for number in range(1, MAX_ATTEMPTS + 1):
            try:
                if not await self._may_send(number, end):
                    break
                attempt = await self._attempt(request, number, end)
                if attempt.outcome is _Outcome.RATE_LIMITED:
                    await self._limiter.pause(self._key.fingerprint, attempt.retry_after)
            except Exception:
                # Only our own database can fail here. An earlier attempt may still have
                # written, and that matters more than this error.
                if not in_doubt:
                    raise
                _log.error(TmsEvent.LIMITER_FAILED, extra={"op": request.op, "attempt": number})
                break

            if attempt.outcome is _Outcome.ANSWERED:
                return cast("T", attempt.value)
            in_doubt = in_doubt or (request.writes and attempt.outcome in _DOUBTFUL)
            if attempt.error is not None:
                if in_doubt and not isinstance(attempt.error, TmsUnknownResult):
                    break
                raise attempt.error
        raise TmsUnknownResult if in_doubt else TmsUnavailable

    async def _may_send(self, number: int, end: float) -> bool:
        """Wait for the backoff and for the limiter. False if the deadline comes first."""
        if number > 1:
            longest = FIRST_BACKOFF_SECONDS * 2 ** (number - 2)
            # Between half and all of it, so that clients which failed together spread out.
            pause = longest * (0.5 + self._jitter() / 2)
            if self._timer() + pause >= end:
                return False
            await self._sleep(pause)
        try:
            # The limiter plans its waits around the deadline. This also covers a slow database.
            async with asyncio.timeout(max(end - self._timer(), 0)):
                await self._limiter.acquire(self._key.fingerprint, self._priority, deadline=end)
        except (LimiterTimeout, TimeoutError):
            return False
        return self._timer() < end

    async def _attempt[T](self, request: _Request[T], number: int, end: float) -> _Attempt[T]:
        started = self._timer()
        attempt = await self._send(request, min(self._call_timeout, end - started))
        _log.info(
            TmsEvent.CALL,
            extra={
                "op": request.op,
                "attempt": number,
                "outcome": attempt.outcome,
                "status_code": attempt.status_code or 0,  # 0: no answer
                "duration_ms": (self._timer() - started) * 1000,
            },
        )
        return attempt

    async def _send[T](self, request: _Request[T], seconds: float) -> _Attempt[T]:
        """Send once. Errors become values, so none of them can carry the request away."""
        headers = {
            "Authorization": f"Bearer {self._key.secret.get_secret_value()}",
            # A small compressed answer could unpack to more than the size limit.
            "Accept-Encoding": "identity",
        }
        # httpx limits each step, asyncio limits the sum: a courier that sends one byte a
        # second must not hold us. Connecting gets less time than the sum, so that a dead
        # host is seen as "not sent" and not as "in doubt".
        limits = httpx.Timeout(seconds, connect=seconds * 0.6, pool=seconds * 0.6)
        try:
            async with (
                asyncio.timeout(seconds),
                self._http.stream(
                    request.method,
                    request.path,
                    params=request.params,
                    headers=headers | dict(request.headers or {}),
                    content=request.body,
                    timeout=limits,
                    follow_redirects=False,
                ) as response,
            ):
                body = await _read(response)
        except (httpx.ConnectError, httpx.ConnectTimeout, httpx.PoolTimeout):
            return _Attempt(_Outcome.NOT_SENT)
        except Exception:
            # Anything else may come after the request went out, even errors we do not know.
            return _Attempt(_Outcome.NO_ANSWER)
        return _judge(request, response.status_code, response.headers, body)


def _judge[T](
    request: _Request[T], status: int, headers: httpx.Headers, body: bytes | None
) -> _Attempt[T]:
    unknown = TmsUnknownResult() if request.writes else TmsUnavailable()
    if status == 429:
        wait = _retry_after(headers.get("retry-after", ""))
        return _Attempt(_Outcome.RATE_LIMITED, retry_after=wait, status_code=status)
    if status == 401:
        return _Attempt(_Outcome.REFUSED, error=TmsUnauthorized(), status_code=status)
    if status == 404:
        return _Attempt(_Outcome.REFUSED, error=TmsNotFound(), status_code=status)

    content = _json_object(body)
    error = content.get("error") if content else None
    if 400 <= status < 500:
        code = error.get("code") if isinstance(error, dict) else None
        if isinstance(code, str):
            rejected = TmsRejected(RejectCode.parse(code))
            return _Attempt(_Outcome.REFUSED, error=rejected, status_code=status)
        # Not the courier's own error format, so something in between answered.
        return _Attempt(_Outcome.UNREADABLE, error=unknown, status_code=status)
    if not 200 <= status < 300:
        return _Attempt(_Outcome.SERVER_ERROR, status_code=status)
    if content is None or error:
        return _Attempt(_Outcome.UNREADABLE, status_code=status)

    try:
        value = request.parse(content, headers.get("idempotent-replay", "").lower() == "true")
    except _WrongShipment:
        # For a write, the key belongs to another shipment: repeating it cannot help.
        wrong = TmsWrongShipment() if request.writes else None
        return _Attempt(_Outcome.WRONG_SHIPMENT, error=wrong, status_code=status)
    except (ValidationError, KeyError, TypeError, AttributeError):
        return _Attempt(_Outcome.UNREADABLE, status_code=status)
    return _Attempt(_Outcome.ANSWERED, value=value, status_code=status)


def _shipment_parser(awb: str) -> Callable[[Any, bool], ShipmentState]:
    def parse(body: Any, replayed: bool) -> ShipmentState:
        state = ShipmentState.model_validate(body | {"replayed": replayed})
        if state.awb != awb:
            raise _WrongShipment
        return state

    return parse


def _check_awb(awb: str) -> None:
    """No shipment has such a number, and it could change the path of the URL."""
    if _AWB.fullmatch(awb) is None:
        raise TmsNotFound


async def _read(response: httpx.Response) -> bytes | None:
    """Return the body, or None if it is larger than any real answer."""
    body = b""
    async for chunk in response.aiter_raw():
        body += chunk
        if len(body) > MAX_RESPONSE_BYTES:
            return None
    return body


def _json_object(body: bytes | None) -> dict[str, Any] | None:
    try:
        content = json.loads(body or b"")
    except (ValueError, RecursionError):
        return None
    return content if isinstance(content, dict) else None


def _retry_after(text: str) -> int:
    # The length check keeps int() away from absurd input. The limiter caps the pause.
    if text.isascii() and text.isdecimal() and len(text) <= 9:
        return max(int(text), 1)
    return DEFAULT_RETRY_AFTER_SECONDS
