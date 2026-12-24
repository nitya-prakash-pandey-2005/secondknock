"""The days a report covers."""

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from secondknock.clock import IST

# Limits for a date from outside, so that adding a day never leaves the calendar.
EARLIEST = date(2020, 1, 1)
LATEST = date(2100, 1, 1)


@dataclass(frozen=True, slots=True)
class Period:
    """Whole Indian days. The last one counts too."""

    first: date
    last: date

    @property
    def start(self) -> datetime:
        return datetime.combine(self.first, time.min, IST)

    @property
    def end(self) -> datetime:
        """The first moment that no longer counts."""
        return datetime.combine(self.last + timedelta(days=1), time.min, IST)
