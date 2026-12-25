"""The JSON of every response, in one place.

Copied from responses captured on the real sandbox on 24 December 2026. Still guessed:
that `ndr_events` is a count, that `per_page` is the number of rows only when filtering
by AWB, and the 404 and 500 messages.
"""

from collections.abc import Container, Sequence
from datetime import UTC, datetime

from tms_simulator.courier import Address, Ndr, Shipment, is_pincode

type Json = dict[str, object]


def error(code: str, message: str) -> Json:
    return {"error": {"code": code, "message": message}}


def tenant(tenant_id: str, api_key: str, ndr_events: int) -> Json:
    return {"tenant_id": tenant_id, "api_key": api_key, "ndr_events": ndr_events}


def pincode(value: str, served: Container[str]) -> Json:
    return {
        "pincode": value,
        "valid": is_pincode(value),
        "serviceable": is_pincode(value) and value in served,
    }


def page(
    found: Sequence[Shipment], number: int, per_page: int, *, with_status: bool = False
) -> Json:
    """Only the answer about one AWB says if the event is open. The rows of the long list do
    not (seen on 25 December 2026)."""

    def row(shipment: Shipment) -> Json:
        status = {"status": "open" if shipment.ndr_open else "closed"}
        return ndr(shipment.ndr) | (status if with_status else {})

    start = (number - 1) * per_page
    more = start + per_page < len(found)
    return {
        "data": [row(shipment) for shipment in found[start : start + per_page]],
        "page": number,
        "per_page": per_page,
        "total": len(found),
        "next_page": number + 1 if more else None,
    }


def ndr(event: Ndr) -> Json:
    return {
        "ndr_id": event.ndr_id,
        "awb": event.awb,
        "brand": event.brand,
        "reason_code": event.reason_code,
        "courier_remark": event.courier_remark,
        "attempt_no": 1,
        "attempted_at": _utc(event.attempted_at),
        "payment_mode": event.payment_mode,
        "cod_amount": event.cod_amount,
        "customer": {
            "name": event.customer_name,
            "phone": event.phone,
            "preferred_language": event.preferred_language,
        },
        "address": _address(event.address),
        "items": [{"sku": "SKU-TEST", "name": "Test item", "qty": 1}],
    }


def write_result(shipment: Shipment) -> Json:
    """The answer to a write. The link is always there, even as null."""
    return _state(shipment) | {"payment_link": shipment.payment_link}


def shipment(value: Shipment) -> Json:
    """The answer to a read. It has more fields, and no link until there is one."""
    content = _state(value) | {
        "brand": value.ndr.brand,
        "cod_amount": value.ndr.cod_amount,
        "timeline": [
            {"at": _utc(entry.at), "event": entry.event, "detail": entry.detail}
            for entry in value.timeline
        ],
    }
    if value.payment_link is not None:
        content["payment_link"] = value.payment_link
    return content


def _state(shipment: Shipment) -> Json:
    return {
        "awb": shipment.ndr.awb,
        "status": shipment.status,
        "next_attempt": shipment.next_attempt,
        "address": _address(shipment.address),
        "payment_mode": shipment.payment_mode,
        "opted_out": shipment.opted_out,
    }


def _address(address: Address) -> Json:
    content: Json = {"line1": address.line1, "city": address.city, "pincode": address.pincode}
    if address.landmark is not None or address.updated:
        content["landmark"] = address.landmark
    return content


def _utc(at: datetime) -> str:
    return at.astimezone(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")
