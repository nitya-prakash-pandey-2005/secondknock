"""Which TMS call fails, and how.

A plan never changes. The picker counts the calls, so one plan can be reused in many
tests and always gives the same faults for the same calls.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from hashlib import sha256


class Operation(StrEnum):
    """One name per endpoint. Write names are the last path segment, as in WriteOp."""

    LIST_NDR = "ndr"
    SHIPMENT = "shipment"
    PINCODE = "pincode"
    CREATE_NDR = "sandbox-ndr"
    ADDRESS = "address"
    PREPAID = "payment-mode"
    REATTEMPT = "reattempt"
    RTO = "rto"
    OPT_OUT = "opt-out"


class Fault(StrEnum):
    """What goes wrong, and whether the write still happened."""

    LOST_RESPONSE = "lost_response"  # written, then the connection is dropped
    TIMEOUT = "timeout"  # written, then silence until the client gives up
    ERROR_AFTER = "error_after"  # written, then 500
    MALFORMED = "malformed"  # written, then 200 with JSON cut in half
    SLOW = "slow"  # written late, then a normal answer
    ERROR_BEFORE = "error_before"  # not written, 500
    RATE_LIMIT = "rate_limit"  # not written, 429
    ERROR_IN_200 = "error_in_200"  # not written, but the status says 200


@dataclass(frozen=True, slots=True)
class FaultRule:
    """Hits the nth matching call (from 1), or a share of them, or all of them.

    Every HTTP request counts as a call, including retries. Requests refused for a bad
    key or by the real rate limit do not count.
    """

    fault: Fault
    operation: Operation | None = None
    nth: int | None = None
    rate: float | None = None

    def __post_init__(self) -> None:
        if self.nth is not None and self.rate is not None:
            raise ValueError("use nth or rate, not both")
        if self.nth is not None and self.nth < 1:
            raise ValueError("nth counts from 1")
        if self.rate is not None and not 0 < self.rate <= 1:
            raise ValueError("rate must be above 0 and at most 1")


@dataclass(frozen=True, slots=True)
class FaultPlan:
    """The faults of one test run. The first matching rule wins."""

    seed: int = 0
    script: Sequence[FaultRule] = ()
    slow_seconds: float = 1.0
    hang_seconds: float = 30.0
    retry_after_seconds: int = 1


class FaultPicker:
    def __init__(self, plan: FaultPlan) -> None:
        self._plan = plan
        self._calls = [0] * len(plan.script)

    def next(self, operation: Operation) -> Fault | None:
        """Count this call and return its fault, if it has one."""
        picked: Fault | None = None
        for index, rule in enumerate(self._plan.script):
            if rule.operation not in (None, operation):
                continue
            self._calls[index] += 1
            if picked is None and self._hits(index, rule):
                picked = rule.fault
        return picked

    def _hits(self, index: int, rule: FaultRule) -> bool:
        call = self._calls[index]
        if rule.nth is not None:
            return call == rule.nth
        if rule.rate is not None:
            return self._share(index, call) < rule.rate
        return True

    def _share(self, index: int, call: int) -> float:
        """A repeatable number from 0 to 1 that depends only on seed, rule and call."""
        digest = sha256(f"{self._plan.seed}:{index}:{call}".encode()).digest()
        return int.from_bytes(digest[:8]) / 2**64
