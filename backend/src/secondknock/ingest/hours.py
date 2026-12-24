"""When a brand lets us write first."""

from datetime import datetime, time

from secondknock.clock import IST


def may_write_first(start: time | None, end: time | None, now: datetime) -> bool:
    """True inside the brand's contact hours, or if it has none.

    Only for messages that nobody asked for: the first one and the reminder. Whoever writes to
    us at night gets an answer at night.
    """
    if start is None or end is None:
        return True
    return start <= now.astimezone(IST).time() < end
