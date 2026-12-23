"""The JSON of every response, in one place.

Documented or observed: `next_page`, `status`, `timeline`, `next_attempt`, the status
value NDR, PREPAID_PENDING, the error codes, and the event fields.

Guessed, because no local note shows a full response: the `error` wrapper, the `data`
list, `serviceable`, `api_key`, the names inside a timeline entry, `opted_out`,
`payment_link`, and that a write answers with the whole shipment. If the real sandbox
differs, this is the only file to change.
"""

from collections.abc import Sequence
from datetime import UTC, datetime

from tms_simulator.courier import SERVED_PINCODES, Shipment

type Json = dict[str, object]


def error(code: str, message: str) -> Json:
    return {"error": {"code": code, "message": message}}


def tenant(api_key: str) -> Json:
    return {"api_key": api_key}


def pincode(value: str) -> Json:
    return {"pincode": value, "serviceable": value in SERVED_PINCODES}


def page(events: Sequence[Shipment], number: int, per_page: int) -> Json:
    start = (number - 1) * per_page
    more = start + per_page < len(events)
    return {
        "data": [ndr(event) for event in events[start : start + per_page]],
        "page": number,
        "per_page": per_page,
        "next_page": number + 1 if more else None,
    }


def ndr(shipment: Shipment) -> Json:
    return {
        "ndr_id": shipment.ndr_id,
        "awb": shipment.awb,
        "status": "open" if shipment.ndr_open else "closed",
        "brand": shipment.brand,
        "reason_code": shipment.reason_code,
        "courier_remark": shipment.courier_remark,
        "attempt_no": 1,
        "attempted_at": _utc(shipment.attempted_at),
        "payment_mode": shipment.payment_mode,
        "cod_amount": shipment.cod_amount,
        "customer": {
            "name": shipment.customer_name,
            "phone": shipment.phone,
            "preferred_language": shipment.preferred_language,
        },
        "address": _address(shipment),
        "items": [{"sku": "SKU-TEST", "name": "Test item", "qty": 1}],
    }


def shipment(value: Shipment) -> Json:
    return {
        "awb": value.awb,
        "status": value.status,
        "payment_mode": value.payment_mode,
        "payment_link": value.payment_link,
        "address": _address(value),
        "next_attempt": value.next_attempt,
        "opted_out": value.opted_out,
        "timeline": [
            {"at": _utc(entry.at), "event": entry.event, "detail": entry.detail}
            for entry in value.timeline
        ],
    }


def _address(shipment: Shipment) -> Json:
    return {
        "line1": shipment.line1,
        "landmark": shipment.landmark,
        "city": shipment.city,
        "pincode": shipment.pincode,
    }


def _utc(at: datetime) -> str:
    return at.astimezone(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")
