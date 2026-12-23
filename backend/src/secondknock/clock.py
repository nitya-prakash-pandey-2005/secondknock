"""Time, in one place.

Couriers work on Indian dates. Between midnight and 05:30 in India the UTC date is
still yesterday, so "tomorrow" computed in UTC would book the wrong day. Every module
receives a Clock instead of calling datetime.now(), which also lets tests fix the time.
"""

from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Protocol
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")


class Clock(Protocol):
    def now(self) -> datetime:
        """Return the current time as an aware datetime in IST."""
        ...


class SystemClock:
    def now(self) -> datetime:
        return datetime.now(UTC).astimezone(IST)


@dataclass(frozen=True, slots=True)
class FixedClock:
    at: datetime

    def __post_init__(self) -> None:
        if self.at.tzinfo is None:
            raise ValueError("FixedClock needs a timezone-aware datetime")

    def now(self) -> datetime:
        return self.at.astimezone(IST)


def today(clock: Clock) -> date:
    """Return the current date in India."""
    return clock.now().date()
