"""The app without a database: it must stay alive, say little and log nothing private."""

import json
import os
import signal
import socket
import subprocess
import sys
import time
from collections.abc import Iterator

import httpx
import pytest
from pydantic import SecretStr

from secondknock.api.app import create_app
from secondknock.config import Settings

SECRET_KEY = "canary-secret-" + "k" * 32
DB_PASSWORD = "canary-db-password"
CONVERSATION_ID = "canary" + "c" * 37
QUERY = "canary-query"


def closed_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port: int = probe.getsockname()[1]
        return port


def settings() -> Settings:
    url = f"postgresql+asyncpg://app:{DB_PASSWORD}@127.0.0.1:{closed_port()}/none"
    return Settings(
        database_url=SecretStr(url),
        secret_key=SecretStr(SECRET_KEY),
        tms_base_url="http://tms.test",
    )


async def test_alive_but_not_ready_without_a_database() -> None:
    app = create_app(settings())
    transport = httpx.ASGITransport(app)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=transport, base_url="http://api.test") as browser,
    ):
        alive = await browser.get("/healthz")
        ready = await browser.get("/readyz")
    assert (alive.status_code, alive.json()) == (200, {"status": "ok"})
    # The answer is public, so it must not say what is wrong.
    assert (ready.status_code, ready.json()) == (503, {"status": "unavailable"})


@pytest.mark.parametrize("path", ["/docs", "/redoc", "/openapi.json"])
async def test_there_are_no_public_api_docs(path: str) -> None:
    transport = httpx.ASGITransport(create_app(settings()))
    async with httpx.AsyncClient(transport=transport, base_url="http://api.test") as browser:
        assert (await browser.get(path)).status_code == 404


async def test_the_courier_client_lives_as_long_as_the_app() -> None:
    app = create_app(settings())
    async with app.router.lifespan_context(app):
        assert not app.state.http.is_closed
        assert str(app.state.http.base_url) == "http://tms.test"
    assert app.state.http.is_closed


def environment(**changes: str) -> dict[str, str]:
    values = settings()
    return {
        "PATH": os.environ["PATH"],
        "DATABASE_URL": values.database_url.get_secret_value(),
        "SECRET_KEY": SECRET_KEY,
        "TMS_BASE_URL": values.tms_base_url,
    } | changes


@pytest.fixture
def server() -> Iterator[subprocess.Popen[str]]:
    """The real start command, as in the production image."""
    process = subprocess.Popen(
        [sys.executable, "-m", "secondknock.api.app"],
        env=environment(),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    yield process
    process.kill()
    process.wait()


def test_no_line_of_the_running_server_holds_anything_private(
    server: subprocess.Popen[str],
) -> None:
    base = "http://127.0.0.1:8000"
    for _ in range(200):
        try:
            httpx.get(f"{base}/healthz")
            break
        except httpx.ConnectError:
            time.sleep(0.05)
    answer = httpx.post(f"{base}/api/chat/{CONVERSATION_ID}/messages?token={QUERY}", content=QUERY)
    # The chat takes JSON only, and this is not. What counts here is the log below.
    assert answer.status_code == 415
    assert "server" not in answer.headers
    assert httpx.get(f"{base}/readyz").status_code == 503

    server.send_signal(signal.SIGTERM)
    output, _ = server.communicate(timeout=20)
    assert "canary" not in output
    lines = [json.loads(line) for line in output.splitlines()]
    # Uvicorn's own lines go through the safe formatter too.
    assert "uvicorn.error" in {line["logger"] for line in lines}
    requests = [line for line in lines if line["event"] == "request"]
    # Health checks run every few seconds, so they are not logged.
    assert [line["status_code"] for line in requests] == [415]
    assert requests[0]["duration_ms"] >= 0
    assert "not_ready" in {line["event"] for line in lines}


@pytest.mark.parametrize("secret_key", ["", "canary-short"])
def test_a_missing_or_short_secret_stops_the_start(secret_key: str) -> None:
    result = subprocess.run(
        [sys.executable, "-m", "secondknock.api.app"],
        env=environment(SECRET_KEY=secret_key),
        capture_output=True,
        text=True,
        timeout=20,
    )
    assert result.returncode != 0
    assert result.stderr == "Missing or invalid settings: SECRET_KEY\n"
    assert "canary" not in result.stdout
