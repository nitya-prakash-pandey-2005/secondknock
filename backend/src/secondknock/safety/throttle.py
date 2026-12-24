"""Counts tries in memory, to stop password guessing and floods early.

There is one API process, so its memory is enough. A restart forgets every count.
"""

import math
from collections import OrderedDict
from datetime import datetime
from ipaddress import IPv6Address, ip_address

_IPV6_NETWORK_BITS = 64


class Throttle:
    """At most `limit` tries for one key in any stretch of `seconds`."""

    def __init__(self, limit: int, seconds: int, *, max_keys: int = 10_000) -> None:
        self._limit = limit
        self._seconds = seconds
        self._max_keys = max_keys
        # The key that has been quiet longest comes first.
        self._tries: OrderedDict[str, list[float]] = OrderedDict()

    def __len__(self) -> int:
        return len(self._tries)

    def take(self, key: str, now: datetime) -> int:
        """Use one try and return 0. If none is left, return the seconds until the next one."""
        at = now.timestamp()
        self._forget_before(at - self._seconds)
        recent = [t for t in self._tries.get(key, ()) if t > at - self._seconds]
        if len(recent) >= self._limit:
            return max(1, math.ceil(recent[0] + self._seconds - at))
        self._tries[key] = [*recent, at]
        self._tries.move_to_end(key)
        if len(self._tries) > self._max_keys:
            # Refusing new keys instead would let one attacker with many addresses lock out
            # everybody else.
            self._tries.popitem(last=False)
        return 0

    def give_back(self, key: str, taken_at: datetime) -> None:
        """Undo one take, for a try that should not count."""
        tries = self._tries.get(key, [])
        if taken_at.timestamp() in tries:
            tries.remove(taken_at.timestamp())
        if not tries:
            self._tries.pop(key, None)

    def _forget_before(self, start: float) -> None:
        while self._tries and next(iter(self._tries.values()))[-1] <= start:
            self._tries.popitem(last=False)


def visitor_key(host: str | None) -> str:
    """The key for one visitor's address.

    A home gets a whole IPv6 network, so counting single IPv6 addresses would count nothing.
    """
    try:
        address = ip_address(host or "")
    except ValueError:
        return host or "unknown"
    if not isinstance(address, IPv6Address):
        return str(address)
    if address.ipv4_mapped:
        return str(address.ipv4_mapped)
    return f"{int(address) >> (128 - _IPV6_NETWORK_BITS):x}::/{_IPV6_NETWORK_BITS}"
