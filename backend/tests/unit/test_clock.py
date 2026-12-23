from datetime import UTC, date, datetime

import pytest

from secondknock.clock import FixedClock, SystemClock, today


@pytest.mark.parametrize(
    ("utc", "indian_date"),
    [
        (datetime(2026, 12, 23, 18, 29, tzinfo=UTC), date(2026, 12, 23)),  # 23:59 IST
        (datetime(2026, 12, 23, 18, 31, tzinfo=UTC), date(2026, 12, 24)),  # 00:01 IST
        (datetime(2026, 12, 23, 23, 59, tzinfo=UTC), date(2026, 12, 24)),  # 05:29 IST
    ],
)
def test_the_date_is_the_indian_date(utc: datetime, indian_date: date) -> None:
    assert today(FixedClock(utc)) == indian_date


def test_a_naive_time_is_refused() -> None:
    with pytest.raises(ValueError, match="timezone-aware"):
        FixedClock(datetime(2026, 12, 24))  # noqa: DTZ001


def test_the_system_clock_is_in_ist() -> None:
    assert str(SystemClock().now().tzinfo) == "Asia/Kolkata"
