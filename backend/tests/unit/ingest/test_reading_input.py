"""What we take from a webhook and from a CSV file: a shipment number, and nothing else."""

from datetime import UTC, datetime, time, timedelta

import pytest

from secondknock.clock import IST
from secondknock.ingest.csv_import import read_awbs
from secondknock.ingest.hours import may_write_first
from secondknock.ingest.poller import pages_in
from secondknock.ingest.webhook import LONGEST_BODY, HintLimit, find_awb

NOW = datetime(2026, 12, 21, 10, 0, tzinfo=IST)


@pytest.mark.parametrize(
    "body",
    [
        b'{"awb": "DLVTEST1"}',
        b'{"event": "ndr", "awb": "DLVTEST1", "other": {"awb": "DLVTEST2"}}',
        b'{"event": {"type": "ndr", "shipment": {"awb": "DLVTEST1"}}}',
        b'[{"data": [1, null, {"awb": "DLVTEST1"}]}]',
        b'{"awb": null, "shipment": {"awb": "DLVTEST1"}}',
    ],
)
def test_the_number_is_found_wherever_it_is(body: bytes) -> None:
    assert find_awb(body) == "DLVTEST1"


def test_a_body_that_is_too_long_is_not_read() -> None:
    body = b'{"awb": "DLVTEST1", "x": "' + b"x" * LONGEST_BODY + b'"}'
    assert find_awb(body) is None


def test_three_lookups_a_minute_and_one_for_each_shipment() -> None:
    limit = HintLimit()
    assert [limit.allows(f"A{n}", NOW) for n in range(5)] == [True] * 3 + [False] * 2
    later = NOW + timedelta(seconds=61)
    # A3 was refused before, so it is no repeat. A0 is one.
    assert not limit.allows("A0", later)
    assert limit.allows("A3", later)
    assert limit.allows("A0", NOW + timedelta(seconds=601))


@pytest.mark.parametrize(
    ("lines", "awbs", "invalid"),
    [
        (["awb", "A1", "A2", "A1"], ["A1", "A2"], 0),
        (["\ufeffOrder,AWB,Name", "7,A1,Test", "8,A2,Test"], ["A1", "A2"], 0),
        (["A1,Test", "A2,Test"], ["A1", "A2"], 0),
        (["awb", " A1 ", "", "../x", "=1+1"], ["A1"], 2),
        (["name,awb", "only one cell"], [], 1),
        ([], [], 0),
    ],
)
def test_the_numbers_in_a_csv_file(lines: list[str], awbs: list[str], invalid: int) -> None:
    assert read_awbs(lines) == (awbs, invalid)


@pytest.mark.parametrize(
    ("at", "allowed"),
    [
        ("2026-12-21T08:59:59+05:30", False),
        ("2026-12-21T09:00:00+05:30", True),
        ("2026-12-21T20:59:59+05:30", True),
        ("2026-12-21T21:00:00+05:30", False),
        # 09:00 in India, written as UTC.
        ("2026-12-21T03:30:00+00:00", True),
        ("2026-12-21T18:30:00+00:00", False),
    ],
)
def test_contact_hours_are_indian_time(at: str, allowed: bool) -> None:
    now = datetime.fromisoformat(at)
    assert may_write_first(time(9), time(21), now) is allowed
    assert may_write_first(None, None, now)


@pytest.mark.parametrize(("total", "pages"), [(0, 1), (1, 1), (50, 1), (51, 2), (2_000, 40)])
def test_pages(total: int, pages: int) -> None:
    assert pages_in(total) == pages


def test_utc_and_india_mean_the_same_moment_for_the_limit() -> None:
    limit = HintLimit()
    assert limit.allows("A1", NOW)
    assert not limit.allows("A1", NOW.astimezone(UTC))
