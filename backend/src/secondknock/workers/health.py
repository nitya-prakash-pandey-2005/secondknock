"""Tells Docker whether the worker is alive.

    healthcheck:
      test: [CMD, python, -m, secondknock.workers.health]

The worker has no port, so it touches a file every few seconds. The file gets old when the
process hangs. A database or a courier that is down does not count: a restart would not help.
"""

import sys
import tempfile
import time
from pathlib import Path

FILE = Path(tempfile.gettempdir()) / "secondknock-worker-alive"
BEAT_SECONDS = 10.0
TOO_OLD_SECONDS = 60.0


def beat(file: Path = FILE) -> None:
    file.touch()


def is_alive(file: Path = FILE) -> bool:
    try:
        age = time.time() - file.stat().st_mtime
    except OSError:
        return False
    return age < TOO_OLD_SECONDS


if __name__ == "__main__":
    sys.exit(0 if is_alive() else 1)
