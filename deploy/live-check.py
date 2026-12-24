"""Plays five customers against the running server and the real courier sandbox.

It runs inside the API's container, because that knows the courier key. From your computer:

    ssh -i "$SSH_KEY" azureuser@"$HOST" sudo /opt/secondknock/current/deploy/stack.sh \
      exec -T api python - < deploy/live-check.py

It needs EVAL_ENABLED=true and TMS_API_KEY. For each customer it makes a new failed delivery on
the sandbox, talks to our API as the evaluators do, and then asks the courier what it has on
record. It prints the conversations, which hold no real person's data, and never the key.
"""

import os
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any

import httpx

from secondknock.clock import IST

KEY = os.environ["TMS_API_KEY"]
courier = httpx.Client(
    base_url=os.environ["TMS_BASE_URL"],
    headers={"Authorization": f"Bearer {KEY}"},
    timeout=10,
)
ours = httpx.Client(base_url="http://127.0.0.1:8000", timeout=100)

today = datetime.now(IST).date()
# "The day after tomorrow", unless that is a Sunday. Then "tomorrow" is a Saturday.
in_two_days = (today + timedelta(days=2)).weekday() != 6
booked_for: date = today + timedelta(days=2 if in_two_days else 1)


@dataclass(frozen=True)
class Customer:
    name: str
    reason: str
    language: str
    says: tuple[str, ...]
    expected: str
    done: Callable[[dict[str, Any]], bool]
    silent_after: bool = False


def _visit(shipment: dict[str, Any], slot: str) -> bool:
    visit = shipment.get("next_attempt") or {}
    return visit.get("date") == booked_for.isoformat() and visit.get("slot") == slot


CUSTOMERS = (
    Customer(
        "English, not reachable",
        "CUSTOMER_NOT_REACHABLE",
        "en",
        (f"{'day after tomorrow' if in_two_days else 'tomorrow'} evening please", "yes"),
        f"a visit on {booked_for}, evening",
        lambda s: _visit(s, "evening"),
    ),
    Customer(
        "Hinglish, wrong address",
        "ADDRESS_ISSUE",
        "hinglish",
        ("Flat 12, Shanti Nagar, near Hanuman Mandir, 400076", "haan sahi hai"),
        "the new address",
        lambda s: (s.get("address") or {}).get("pincode") == "400076",
    ),
    Customer(
        "Hindi, refused",
        "CUSTOMER_REFUSED",
        "hi",
        ("नहीं चाहिए, वापस कर दो", "हाँ"),
        "a return",
        lambda s: s.get("status") == "RTO_CONFIRMED",
    ),
    Customer(
        "Tamil, no cash",
        "COD_NOT_READY",
        "ta",
        ("ஆன்லைனில் பணம் செலுத்துகிறேன்", "ஆம்"),
        "online payment",
        lambda s: str(s.get("payment_mode", "")).upper().startswith("PREPAID"),
    ),
    Customer(
        "Hinglish, wants no messages",
        "CUSTOMER_NOT_REACHABLE",
        "hinglish",
        ("STOP", "hello?"),
        "an opt-out and silence after it",
        lambda s: s.get("opted_out") is True,
        silent_after=True,
    ),
)


def ask(method: str, path: str, body: dict[str, str] | None = None) -> dict[str, Any]:
    """Call the courier. It fails at random and allows 30 calls a minute."""
    for _ in range(8):
        answer = courier.request(method, path, json=body)
        if answer.status_code < 400:
            return dict(answer.json())
        if answer.status_code != 429 and answer.status_code < 500:
            break
        time.sleep(float(answer.headers.get("Retry-After", 2)))
    raise SystemExit(f"the courier says {answer.status_code} to {method} {path.split('/')[2]}")


def say(path: str, body: dict[str, str]) -> dict[str, Any]:
    answer = ours.post(f"/api/eval/conversations{path}", json=body)
    if answer.status_code != 200:
        raise SystemExit(f"our own API says {answer.status_code}. Is EVAL_ENABLED=true?")
    return dict(answer.json())


def play(customer: Customer) -> bool:
    print(f"\n== {customer.name}")
    event = ask(
        "POST",
        "/v1/sandbox/ndr",
        {
            "reason_code": customer.reason,
            "language": customer.language,
            "customer_name": "Live Check",
        },
    )
    awb = str(event["awb"])
    started = say("", {"awb": awb, "tms_api_key": KEY})
    replies = [message["text"] for message in started["messages"]]
    print("  us:      ", " / ".join(replies))
    for text in customer.says:
        before = time.monotonic()
        answer = say(f"/{started['conversation_id']}/messages", {"text": text})
        replies = [message["text"] for message in answer["messages"]]
        print("  customer:", text)
        print(f"  us:       {' / '.join(replies) or '(silence)'}  [{time.monotonic() - before:.1f} s]")
    right = customer.done(ask("GET", f"/v1/shipments/{awb}"))
    if customer.silent_after and replies:
        right = False
    print(f"  courier:  {'has' if right else 'DOES NOT HAVE'} {customer.expected}")
    return right


results = [play(customer) for customer in CUSTOMERS]
print(f"\n{sum(results)} of {len(results)} right")
sys.exit(0 if all(results) else 1)
