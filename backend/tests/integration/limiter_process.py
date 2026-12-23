"""Run by test_limiter.py as a second and third process: take calls until none are left.

Arguments: database URL, key fingerprint, priority. Prints how many calls it got.
"""

import asyncio
import sys
import time
import uuid

from secondknock.db.engine import create_engine
from secondknock.tms.limiter import Limiter, LimiterTimeout


async def main(url: str, key: str) -> None:
    engine = create_engine(url)
    limiter = Limiter(engine, uuid.uuid4())
    print("ready", flush=True)
    sys.stdin.readline()
    taken = 0
    # One second is far less than the window, so a refusal means the minute is used up.
    deadline = time.monotonic() + 1
    try:
        for _ in range(40):
            await limiter.acquire(key, "customer", deadline=deadline)
            taken += 1
    except LimiterTimeout:
        pass
    print(taken, flush=True)
    await engine.dispose()


asyncio.run(main(sys.argv[1], sys.argv[2]))
