"""The TMS endpoints. Shipment rules are in courier.py, JSON shapes in wire.py."""

import asyncio
import json
from collections.abc import Callable, Container
from dataclasses import dataclass, field

from fastapi import FastAPI, Request, Response

from secondknock.clock import Clock
from tms_simulator import wire
from tms_simulator.courier import (
    SERVED_PINCODES,
    WRITES,
    Address,
    Body,
    Effect,
    Ndr,
    Refused,
    Shipment,
    TimelineEntry,
    write,
)
from tms_simulator.faults import Fault, FaultPicker, FaultPlan, Operation
from tms_simulator.limits import RateWindow
from tms_simulator.server import DroppedConnection, connection_closer

MAX_PER_PAGE = 50


@dataclass(slots=True)
class Tenant:
    """Everything one API key owns. Idempotency keys are global inside it."""

    api_key: str
    code: str
    window: RateWindow = field(default_factory=RateWindow)
    shipments: dict[str, Shipment] = field(default_factory=dict)
    responses: dict[str, bytes] = field(default_factory=dict)


class SimulatorApp(FastAPI):
    """The API, plus what tests need: keys, shipments and the real effects."""

    served: Container[str] = SERVED_PINCODES
    # A parcel that the product asks for, as the button "Try as customer" does.
    new_brand = "Test Brand"

    def __init__(self, faults: FaultPlan, clock: Clock) -> None:
        super().__init__(title="TMS simulator", docs_url=None, redoc_url=None, openapi_url=None)
        self._faults = faults
        self._picker = FaultPicker(faults)
        self._clock = clock
        self._tenants: dict[str, Tenant] = {}
        self._add_routes()

    def new_key(self) -> str:
        """Create an API key with no shipments."""
        code = f"SIM{len(self._tenants) + 1:04d}"
        api_key = f"key-{code}"
        self._tenants[api_key] = Tenant(api_key, code)
        return api_key

    def seed_shipment(
        self,
        api_key: str,
        *,
        reason_code: str = "CUSTOMER_NOT_REACHABLE",
        language: str | None = None,
        customer_name: str = "Test Customer",
        phone: str = "9000000001",
        courier_remark: str = "No answer on phone",
        city: str = "Bengaluru",
        brand: str | None = None,
    ) -> str:
        """Add a shipment with an open NDR and return its AWB."""
        tenant = self._tenants[api_key]
        number = len(tenant.shipments)
        now = self._clock.now()
        address = Address(line1="Flat 1, Example Street", city=city, pincode="560038")
        ndr = Ndr(
            ndr_id=f"NDR{tenant.code}{number:05d}",
            awb=f"DLV{tenant.code}{100000 + number}",
            brand=brand or self.new_brand,
            reason_code=reason_code,
            courier_remark=courier_remark,
            attempted_at=now,
            customer_name=customer_name,
            phone=phone,
            preferred_language=language,
            address=address,
        )
        failed = TimelineEntry(now, "DELIVERY_FAILED", reason_code)
        tenant.shipments[ndr.awb] = Shipment(ndr, address, served=self.served, timeline=[failed])
        return ndr.awb

    def effects(self, awb: str) -> list[Effect]:
        """Return every change that really happened. An unknown AWB raises KeyError."""
        for tenant in self._tenants.values():
            if awb in tenant.shipments:
                return list(tenant.shipments[awb].effects)
        raise KeyError(awb)

    def _add_routes(self) -> None:
        @self.post("/v1/sandbox/tenants")
        async def create_tenant() -> Response:
            tenant = self._tenants[self.new_key()]
            content = wire.tenant(tenant.code, tenant.api_key, len(tenant.shipments))
            return _reply(201, content)

        @self.post("/v1/sandbox/ndr")
        async def create_ndr(request: Request) -> Response:
            body = await _read_body(request)

            def act(tenant: Tenant) -> Response:
                awb = self.seed_shipment(
                    tenant.api_key,
                    reason_code=str(body.get("reason_code") or "CUSTOMER_NOT_REACHABLE"),
                    language=str(body["language"]) if body.get("language") else None,
                    customer_name=str(body.get("customer_name") or "Test Customer"),
                )
                return _reply(201, wire.ndr(tenant.shipments[awb].ndr))

            return await self._answer(request, Operation.CREATE_NDR, act)

        @self.get("/v1/ndr")
        async def list_ndr(request: Request) -> Response:
            query = request.query_params

            def act(tenant: Tenant) -> Response:
                awb, status = query.get("awb"), query.get("status") or "open"
                shipments = tenant.shipments
                if awb is not None:
                    # The real one ignores the wanted status here, and says the status it has.
                    one = [shipments[awb]] if awb in shipments else []
                    return _reply(200, wire.page(one, 1, len(one), with_status=True))
                found = [
                    shipment
                    for shipment in shipments.values()
                    if status == ("open" if shipment.ndr_open else "closed")
                ]
                per_page = min(_positive(query.get("per_page"), MAX_PER_PAGE), MAX_PER_PAGE)
                return _reply(200, wire.page(found, _positive(query.get("page"), 1), per_page))

            return await self._answer(request, Operation.LIST_NDR, act)

        @self.get("/v1/pincodes/{pincode}")
        async def check_pincode(request: Request, pincode: str) -> Response:
            def act(tenant: Tenant) -> Response:
                return _reply(200, wire.pincode(pincode, self.served))

            return await self._answer(request, Operation.PINCODE, act)

        @self.get("/v1/shipments/{awb}")
        async def read_shipment(request: Request, awb: str) -> Response:
            def act(tenant: Tenant) -> Response:
                return _reply(200, wire.shipment(_find(tenant, awb)))

            return await self._answer(request, Operation.SHIPMENT, act)

        @self.post("/v1/shipments/{awb}/{action}")
        async def write_shipment(request: Request, awb: str, action: str) -> Response:
            if action not in WRITES:
                return _refusal(Refused(404, "NOT_FOUND", "no such endpoint"))
            operation = Operation(action)
            body = await _read_body(request)
            key = request.headers.get("idempotency-key") or None

            def act(tenant: Tenant) -> Response:
                # The key is looked up before the AWB and the body, as on the real TMS.
                if key is not None and key in tenant.responses:
                    replay = {"idempotent-replay": "true"}
                    return Response(tenant.responses[key], 200, replay, "application/json")
                shipment = _find(tenant, awb)
                write(shipment, operation, body, key, self._clock.now())
                reply = _reply(200, wire.write_result(shipment))
                if key is not None:
                    tenant.responses[key] = bytes(reply.body)
                return reply

            return await self._answer(request, operation, act)

    async def _answer(
        self, request: Request, operation: Operation, act: Callable[[Tenant], Response]
    ) -> Response:
        scheme, _, key = request.headers.get("authorization", "").partition(" ")
        tenant = self._tenants.get(key) if scheme == "Bearer" else None
        if tenant is None:
            return _refusal(Refused(401, "UNAUTHORIZED", "Missing or invalid API key"))
        wait = tenant.window.retry_after(self._clock.now())
        if wait is not None:
            return _rate_limited(wait)

        fault = self._picker.next(operation)
        match fault:
            case Fault.RATE_LIMIT:
                return _rate_limited(self._faults.retry_after_seconds)
            case Fault.ERROR_BEFORE:
                return _server_error(500)
            case Fault.ERROR_IN_200:
                return _server_error(200)
            case Fault.LOST_RESPONSE | Fault.TIMEOUT:
                connection_closer(request.scope)  # fail now, before anything is written
            case Fault.SLOW:
                await asyncio.sleep(self._faults.slow_seconds)

        # act() never awaits, so two requests with one key cannot interleave.
        try:
            reply = act(tenant)
        except Refused as refused:
            reply = _refusal(refused)

        match fault:
            case Fault.ERROR_AFTER:
                return _server_error(500)
            case Fault.MALFORMED:
                half = reply.body[: len(reply.body) // 2]
                return Response(half, reply.status_code, media_type="application/json")
            case Fault.LOST_RESPONSE:
                return DroppedConnection()
            case Fault.TIMEOUT:
                return DroppedConnection(after_seconds=self._faults.hang_seconds)
        return reply


def create_app(faults: FaultPlan, clock: Clock) -> SimulatorApp:
    """Build a TMS with no keys and no shipments.

    The clock also drives the rate limit. With a clock that never moves, a key stops
    for good after 30 calls: use ManualClock, or one key per test.
    """
    return SimulatorApp(faults, clock)


def _find(tenant: Tenant, awb: str) -> Shipment:
    try:
        return tenant.shipments[awb]
    except KeyError:
        raise Refused(404, "NOT_FOUND", "shipment not found") from None


async def _read_body(request: Request) -> Body:
    """Read a JSON object. Anything else counts as empty, so the field checks refuse it."""
    try:
        body = json.loads(await request.body())
    except ValueError:
        return {}
    return body if isinstance(body, dict) else {}


def _positive(text: str | None, default: int) -> int:
    return int(text) if text and text.isdecimal() and int(text) > 0 else default


def _reply(status: int, content: wire.Json, headers: dict[str, str] | None = None) -> Response:
    return Response(json.dumps(content), status, headers, "application/json")


def _refusal(refused: Refused) -> Response:
    return _reply(refused.status, wire.error(refused.code, refused.message))


def _rate_limited(seconds: int) -> Response:
    content = wire.error("RATE_LIMITED", "Too many requests")
    return _reply(429, content, {"Retry-After": str(seconds)})


def _server_error(status: int) -> Response:
    return _reply(status, wire.error("INTERNAL", "something went wrong"))
