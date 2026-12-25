"""The simulated courier as a program, to try the product without an account anywhere.

    python -m tms_simulator

compose.demo.yaml starts it. It has one shop with some failed deliveries, and a new one every half
minute, as on a busy day. It has one bad habit on purpose: every fifth write is done, but its answer
never arrives. It forgets everything when it stops.
"""

from collections.abc import Container
from datetime import datetime, timedelta
from threading import Event

from starlette.types import Receive, Scope, Send

from secondknock.clock import Clock, SystemClock
from tms_simulator.app import SimulatorApp
from tms_simulator.courier import WRITES
from tms_simulator.faults import Fault, FaultPlan, FaultRule
from tms_simulator.server import serve

PORT = 8000
LOST_ANSWERS = 0.2
# The brands that `secondknock.admin ensure-demo` makes, each with rules of its own.
BRANDS = ("Wakefit", "Mamaearth", "boAt")
_REASONS = (
    ("CUSTOMER_NOT_REACHABLE", "No answer on phone"),
    ("ADDRESS_ISSUE", "House number missing"),
    ("CUSTOMER_NOT_REACHABLE", "Door locked"),
    ("FUTURE_DELIVERY_REQUESTED", "Asked to come later"),
    ("COD_NOT_READY", "No cash at home"),
    ("CUSTOMER_NOT_REACHABLE", "Phone switched off"),
    ("CUSTOMER_REFUSED", "Did not take the parcel"),
)
_LANGUAGES = ("hinglish", "en", "hi", "ta", "hinglish", None)
_CITIES = ("Mumbai", "Bengaluru", "Chennai", "Delhi", "Lucknow", "Pune", "Hyderabad")
# Older than the shop's account, so nobody writes to these people by itself: they were called long
# ago. A few of them are for the simulated customers.
_HOURS_AGO = (*range(1, 80, 2),)
# Polling finds these, and writes to them.
NEW_EVERY = timedelta(seconds=30)
MOST_NEW = 120


class _AlmostEverywhere(Container[str]):
    """The tests need a short list. Whoever tries the product types a pincode of their own."""

    def __contains__(self, pincode: object) -> bool:
        return pincode != "400001"


class _Clock:
    """The real time, or while a parcel is made, the time of its failed delivery."""

    def __init__(self, real: Clock) -> None:
        self._real = real
        self.failed_at: datetime | None = None

    def now(self) -> datetime:
        return self.failed_at or self._real.now()


class DemoCourier(SimulatorApp):
    served = _AlmostEverywhere()
    new_brand = BRANDS[0]

    def __init__(self, clock: Clock) -> None:
        self._time = _Clock(clock)
        rules = [FaultRule(Fault.LOST_RESPONSE, write, rate=LOST_ANSWERS) for write in WRITES]
        super().__init__(FaultPlan(script=rules), self._time)
        # The first key is always the same one: see deploy/demo.settings.
        self._key = self.new_key()
        self._failed = 0
        self._began = clock.now()
        for hours in sorted(_HOURS_AGO, reverse=True):
            self._fail_one(self._began - timedelta(hours=hours))

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Before each answer, add what has failed since the last one."""
        due = min((self._time.now() - self._began) // NEW_EVERY, MOST_NEW)
        for number in range(self._failed - len(_HOURS_AGO), due):
            self._fail_one(self._began + (number + 1) * NEW_EVERY)
        await super().__call__(scope, receive, send)

    def _fail_one(self, at: datetime) -> None:
        number = self._failed
        reason, remark = _REASONS[number % len(_REASONS)]
        self._time.failed_at = at
        self.seed_shipment(
            self._key,
            reason_code=reason,
            courier_remark=remark,
            language=_LANGUAGES[number % len(_LANGUAGES)],
            customer_name=f"Invented Customer {number + 1}",
            city=_CITIES[number % len(_CITIES)],
            brand=BRANDS[number % len(BRANDS)],
        )
        self._time.failed_at = None
        self._failed += 1


if __name__ == "__main__":
    # Only the containers of the demo can reach it: its port is not published.
    with serve(DemoCourier(SystemClock()), PORT, "0.0.0.0"):  # noqa: S104
        Event().wait()
