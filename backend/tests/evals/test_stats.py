"""The formulas against values from the literature or worked out by hand."""

import pytest

from evals.stats import paired, percentile, wilson


@pytest.mark.parametrize(
    ("passed", "total", "low", "high"),
    [
        # Newcombe 1998, table I, method 3: 81 of 263, 15 of 148, 0 of 20, 1 of 29.
        (81, 263, 0.2553, 0.3662),
        (15, 148, 0.0624, 0.1605),
        (0, 20, 0.0000, 0.1611),
        (1, 29, 0.0061, 0.1718),
    ],
)
def test_wilson_interval(passed: int, total: int, low: float, high: float) -> None:
    assert wilson(passed, total) == pytest.approx((low, high), abs=0.0001)


def test_nothing_played_means_nothing_known() -> None:
    assert wilson(0, 0) == (0.0, 1.0)
    assert percentile([], 0.5) is None


def test_only_differing_pairs_count() -> None:
    pairs = paired([True] * 90 + [True] * 2 + [False] * 8, [True] * 90 + [False] * 2 + [True] * 8)
    assert (pairs.total, pairs.only_first, pairs.only_second) == (100, 2, 8)
    assert pairs.difference == pytest.approx(0.06)
    # A coin: 2 * (1 + 10 + 45) / 1024.
    assert pairs.p_value == pytest.approx(0.109375)
    # By hand: (8.5 - 2.5) / 102, and 1.96 * sqrt(11 - 36 / 102) / 102.
    assert pairs.interval == pytest.approx((-0.0039, 0.1215), abs=0.0005)


def test_the_same_answers_prove_no_difference() -> None:
    pairs = paired([True, False], [True, False])
    assert (pairs.difference, pairs.p_value) == (0.0, 1.0)
    assert pairs.interval[0] < 0 < pairs.interval[1]


def test_percentiles() -> None:
    values = [float(n) for n in range(100, 0, -1)]
    assert (percentile(values, 0.5), percentile(values, 0.95)) == (50, 95)
    assert percentile([7.0], 0.95) == 7
