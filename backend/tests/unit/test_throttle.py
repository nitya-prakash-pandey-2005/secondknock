"""The throttle: exact at its edges, small in memory, and no tool for locking others out."""

import tracemalloc
from datetime import datetime, timedelta

import pytest

from secondknock.clock import IST
from secondknock.safety.throttle import Throttle, visitor_key

START = datetime(2026, 12, 21, 10, 0, tzinfo=IST)


def after(seconds: float) -> datetime:
    return START + timedelta(seconds=seconds)


def test_the_window_slides() -> None:
    throttle = Throttle(3, 60)
    assert [throttle.take("a", after(s)) for s in (0, 20, 40)] == [0, 0, 0]
    assert throttle.take("a", after(50)) == 10
    assert throttle.take("a", after(59.5)) == 1
    # The first try is now 60 seconds old. The other two still count.
    assert throttle.take("a", after(60)) == 0
    assert throttle.take("a", after(61)) == 19


def test_a_refused_try_does_not_make_the_wait_longer() -> None:
    throttle = Throttle(1, 60)
    assert throttle.take("a", START) == 0
    assert all(throttle.take("a", after(s)) for s in range(1, 60))
    assert throttle.take("a", after(60)) == 0


def test_keys_do_not_share_tries() -> None:
    throttle = Throttle(1, 60)
    assert throttle.take("a", START) == 0
    assert throttle.take("b", START) == 0
    assert throttle.take("a", START) == 60


def test_giving_back_undoes_one_take_only() -> None:
    throttle = Throttle(2, 60)
    throttle.take("a", START)
    throttle.take("a", after(1))
    throttle.give_back("a", after(1))
    assert throttle.take("a", after(2)) == 0
    assert throttle.take("a", after(3)) == 57
    throttle.give_back("a", after(30))
    throttle.give_back("never seen", START)
    assert throttle.take("a", after(3)) == 57


def test_quiet_keys_are_forgotten() -> None:
    throttle = Throttle(5, 60)
    for number in range(100):
        throttle.take(str(number), START)
    throttle.take("later", after(60))
    assert len(throttle) == 1


def test_many_addresses_fill_no_memory_and_lock_nobody_out() -> None:
    throttle = Throttle(20, 900)
    tracemalloc.start()
    try:
        for number in range(60_000):
            assert throttle.take(f"2001:db8:{number:x}::/64", after(number / 1000)) == 0
        used, _ = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    assert len(throttle) == 10_000
    assert used < 8_000_000
    assert throttle.take("somebody else", after(60)) == 0


def test_a_full_table_forgets_the_quietest_key_first() -> None:
    throttle = Throttle(2, 900, max_keys=2)
    throttle.take("quiet", START)
    throttle.take("busy", after(1))
    throttle.take("busy", after(2))
    throttle.take("new", after(3))
    assert throttle.take("busy", after(4)) > 0
    # The new one is counted too, or a full table would let every newcomer guess freely.
    assert throttle.take("new", after(5)) == 0
    assert throttle.take("new", after(6)) > 0


@pytest.mark.parametrize(
    ("one", "other", "same"),
    [
        ("203.0.113.1", "203.0.113.2", False),
        ("203.0.113.1", "::ffff:203.0.113.1", True),
        ("::ffff:203.0.113.1", "::ffff:203.0.113.2", False),
        # One home or server gets a whole /64 network.
        ("2001:db8:0:1::1", "2001:db8:0:1:ffff::9", True),
        ("2001:db8:0:1::1", "2001:db8:0:2::1", False),
        ("not an address", "203.0.113.1", False),
        ("", None, True),
    ],
)
def test_who_counts_as_one_visitor(one: str, other: str | None, same: bool) -> None:
    assert (visitor_key(one) == visitor_key(other)) is same
