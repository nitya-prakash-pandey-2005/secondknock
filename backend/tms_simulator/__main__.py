"""The simulated courier as a program, to try the product without an account anywhere.

    python -m tms_simulator

compose.demo.yaml starts it. It has one shop with some failed deliveries, and one bad habit on
purpose: every fifth write is done, but its answer never arrives. It forgets everything when it
stops.
"""

from collections.abc import Container
from datetime import datetime, timedelta
from threading import Event

from secondknock.clock import SystemClock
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
# Of today, which polling finds, and older ones, which wait for simulated customers.
_HOURS_AGO = (*range(1, 80, 2),)


class _AlmostEverywhere(Container[str]):
    """The tests need a short list. Whoever tries the product types a pincode of their own."""

    def __contains__(self, pincode: object) -> bool:
        return pincode != "400001"


class _Clock(SystemClock):
    """The time now, or while the first parcels are made, so long ago."""

    ago = timedelta()

    def now(self) -> datetime:
        return super().now() - self.ago


class DemoCourier(SimulatorApp):
    served = _AlmostEverywhere()
    new_brand = BRANDS[0]


def create_demo() -> DemoCourier:
    clock = _Clock()
    lost = [FaultRule(Fault.LOST_RESPONSE, operation, rate=LOST_ANSWERS) for operation in WRITES]
    app = DemoCourier(FaultPlan(script=lost), clock)
    # The first key is always the same one: see deploy/demo.settings.
    key = app.new_key()
    for number, hours in enumerate(sorted(_HOURS_AGO, reverse=True)):
        clock.ago = timedelta(hours=hours)
        reason, remark = _REASONS[number % len(_REASONS)]
        app.seed_shipment(
            key,
            reason_code=reason,
            courier_remark=remark,
            language=_LANGUAGES[number % len(_LANGUAGES)],
            customer_name=f"Invented Customer {number + 1}",
            city=_CITIES[number % len(_CITIES)],
            brand=BRANDS[number % len(BRANDS)],
        )
    clock.ago = timedelta()
    return app


if __name__ == "__main__":
    # Only the containers of the demo can reach it: its port is not published.
    with serve(create_demo(), PORT, "0.0.0.0"):  # noqa: S104
        Event().wait()
