"""Run by test_outbox_crashes.py as another process: drain one conversation.

Arguments: database URL, courier URL, API key, conversation ID. Prints the types of the results.
"""

import asyncio
import sys
import time

from pydantic import SecretStr

from integration.support import settings
from secondknock.db.engine import create_engine
from secondknock.outbox.writer import Outbox
from secondknock.tms.client import TmsClient, TmsKey, open_http
from secondknock.tms.limiter import Limiter


async def main(database_url: str, tms_url: str, api_key: str, conversation_id: str) -> None:
    engine = create_engine(database_url)
    # Both processes must make the same fingerprint, so that they share one limit.
    key = TmsKey.create(api_key, SecretStr("k" * 32))
    async with engine.connect(), open_http(settings(tms_url)) as http:
        queue = await Outbox(engine)._store.find_queue(conversation_id)
        client = TmsClient(key, Limiter(engine, queue.tenant_id), http)
        print("ready", flush=True)
        sys.stdin.readline()
        results = await Outbox(engine).drain(conversation_id, client, time.monotonic() + 30)
    print(*(type(result).__name__ for result in results), flush=True)
    await engine.dispose()


asyncio.run(main(*sys.argv[1:5]))
