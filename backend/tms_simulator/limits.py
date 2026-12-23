"""The courier's rate limit: 30 requests a minute for each API key."""

import math
from collections import deque
from datetime import datetime, timedelta

LIMIT = 30
WINDOW = timedelta(seconds=60)


class RateWindow:
    """Allows 30 calls in any 60 seconds.

    We do not know if the real window slides or restarts each minute. Sliding is the
    stricter guess: a client that passes here also passes a window that restarts.
    """

    def __init__(self) -> None:
        self._calls: deque[datetime] = deque()

    def retry_after(self, now: datetime) -> int | None:
        """Count the call and return None, or return the seconds to wait."""
        while self._calls and now - self._calls[0] >= WINDOW:
            self._calls.popleft()
        if len(self._calls) < LIMIT:
            self._calls.append(now)
            return None
        return math.ceil((self._calls[0] + WINDOW - now).total_seconds())
