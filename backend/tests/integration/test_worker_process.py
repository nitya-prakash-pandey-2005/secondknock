"""The real worker process: it does its work, says nothing private and stops when asked."""

import json
import os
import signal
import subprocess
import sys
import time
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from functools import partial
from pathlib import Path

import pytest
from sqlalchemy.ext.asyncio import AsyncEngine

from integration.support import STAGE
from integration.worker_support import Office, open_office

type OpenOffice = Callable[..., AbstractAsyncContextManager[Office]]
SECRET = "canary-secret-" + "k" * 32
NAME, REMARK = "Canary Name", "canary remark"


@pytest.fixture
def offices(engine: AsyncEngine, database_url: str) -> OpenOffice:
    return partial(open_office, engine, database_url)


def start(url: str, api_key: str, home: Path) -> subprocess.Popen[str]:
    """`home` stands for the container: each worker has its own /tmp there."""
    environment = {
        "TMPDIR": str(home),
        "PATH": os.environ["PATH"],
        "DATABASE_URL": url,
        "SECRET_KEY": SECRET,
        "TMS_BASE_URL": STAGE.url,
        "TMS_API_KEY": api_key,
    }
    return subprocess.Popen(
        [sys.executable, "-m", "secondknock.workers.main"],
        env=environment,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )


def healthy(home: Path) -> bool:
    check = [sys.executable, "-m", "secondknock.workers.health"]
    environment = os.environ | {"TMPDIR": str(home)}
    return subprocess.run(check, env=environment, check=False).returncode == 0


async def test_two_workers_by_mistake_then_sigterm(
    offices: OpenOffice, database_url: str, tmp_path_factory: pytest.TempPathFactory
) -> None:
    homes = [tmp_path_factory.mktemp("worker") for _ in range(2)]
    options = {"customer_name": NAME, "courier_remark": REMARK}
    async with offices(real_time=True, **options) as office:
        assert not any(healthy(home) for home in homes)
        workers = [start(database_url, office.shop.api_key, home) for home in homes]
        try:
            for _ in range(100):
                if await office.conversations() and all(healthy(home) for home in homes):
                    break
                time.sleep(0.2)
            assert all(healthy(home) for home in homes)
            (conversation,) = await office.conversations()
            assert await office.said_by_bot(conversation.id) == [
                "title_brand_cash+open_not_reachable"
            ]
            asked = time.monotonic()
            for worker in workers:
                worker.send_signal(signal.SIGTERM)
            outputs = [worker.communicate(timeout=20)[0] for worker in workers]
            assert time.monotonic() - asked < 10
        finally:
            for worker in workers:
                worker.kill()
                worker.wait()
        assert [worker.returncode for worker in workers] == [0, 0]
        assert not any(healthy(home) for home in homes)

    for output in outputs:
        lines = [json.loads(line) for line in output.splitlines()]
        events = [line["event"] for line in lines]
        assert (events[0], events[-1]) == ("worker_started", "worker_stopped")
        assert "text_removed" not in events
        assert not any("errors" in line for line in lines)
        private = ("anary", "Example Street", "900000000", conversation.id, office.shop.api_key)
        assert not [text for text in private if text in output]


async def test_it_refuses_two_tenants_on_one_courier_key(
    offices: OpenOffice, database_url: str, tmp_path: Path
) -> None:
    async with offices(real_time=True) as office:
        await office.shop.our_tenant()
        worker = start(database_url, office.shop.api_key, tmp_path)
        output, _ = worker.communicate(timeout=20)
        assert worker.returncode == 1
        assert "2 tenants that are not evaluators share TMS_API_KEY" in output
        assert office.shop.api_key not in output
        assert office.calls == []
        assert await office.conversations() == []
        assert not healthy(tmp_path)


async def test_it_stays_alive_without_a_database(tmp_path: Path) -> None:
    url = "postgresql+asyncpg://app:canary-password@127.0.0.1:1/none"
    worker = start(url, "canary-key", tmp_path)
    try:
        # A busy computer may need many seconds to start it.
        for _ in range(60):
            if healthy(tmp_path):
                break
            time.sleep(0.2)
        # Long enough to try the database more than once.
        time.sleep(4)
        assert worker.poll() is None
        assert healthy(tmp_path)
        worker.send_signal(signal.SIGTERM)
        output, _ = worker.communicate(timeout=20)
    finally:
        worker.kill()
        worker.wait()
    assert worker.returncode == 0
    assert "canary" not in output
    assert "worker_no_database" in [json.loads(line)["event"] for line in output.splitlines()]
