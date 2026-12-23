"""A clock that tests move by hand, so a rate limit window passes without waiting."""

from dataclasses import dataclass
from datetime import datetime, timedelta

from secondknock.clock import IST


@dataclass(slots=True)
class ManualClock:
    at: datetime

    def now(self) -> datetime:
        return self.at.astimezone(IST)

    def advance(self, seconds: float) -> None:
        self.at += timedelta(seconds=seconds)
