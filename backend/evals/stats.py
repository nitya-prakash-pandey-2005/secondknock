"""How sure can we be of a percentage? Plain formulas, so that they can be checked by hand."""

from collections.abc import Sequence
from dataclasses import dataclass
from math import ceil, comb, sqrt

# 95% of a normal distribution lies within this many standard deviations.
Z = 1.959964


def wilson(passed: float, total: int) -> tuple[float, float]:
    """The range in which the true rate probably lies (95%). It stays honest near 0 and 100%:
    30 right of 30 gives 89% to 100%, not "100% for sure"."""
    if total == 0:
        return 0.0, 1.0
    rate = passed / total
    middle = rate + Z**2 / (2 * total)
    spread = Z * sqrt(rate * (1 - rate) / total + Z**2 / (4 * total**2))
    size = 1 + Z**2 / total
    return max(0.0, (middle - spread) / size), min(1.0, (middle + spread) / size)


@dataclass(frozen=True, slots=True)
class Paired:
    """Two approaches on the same conversations. Only those where they differ say anything."""

    total: int
    only_first: int
    only_second: int

    @property
    def difference(self) -> float:
        """How much better the second one is, as a share of all conversations."""
        return (self.only_second - self.only_first) / self.total if self.total else 0.0

    @property
    def interval(self) -> tuple[float, float]:
        """95% range of the difference (Agresti and Min 2005: add half to each of four cells)."""
        better, worse, total = self.only_second + 0.5, self.only_first + 0.5, self.total + 2
        middle = (better - worse) / total
        spread = Z * sqrt((better + worse) - (better - worse) ** 2 / total) / total
        return max(-1.0, middle - spread), min(1.0, middle + spread)

    @property
    def p_value(self) -> float:
        """Exact McNemar test: how often would a fair coin give a split this uneven?"""
        differing = self.only_first + self.only_second
        fewer = min(self.only_first, self.only_second)
        tail = sum(comb(differing, k) for k in range(fewer + 1)) / 2**differing
        return min(1.0, 2 * tail)


def paired(first: Sequence[bool], second: Sequence[bool]) -> Paired:
    pairs = list(zip(first, second, strict=True))
    return Paired(len(pairs), pairs.count((True, False)), pairs.count((False, True)))


def percentile(values: Sequence[float], share: float) -> float | None:
    """The smallest value that at least this share of all values does not exceed."""
    if not values:
        return None
    return sorted(values)[max(ceil(share * len(values)) - 1, 0)]
