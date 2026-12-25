"""Runs the simulator on a real local port, in a thread.

A lost response must be a connection that really closes. ASGI has no message for that,
so the protocol below hands the app a function that closes the socket.
"""

import asyncio
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager, suppress
from typing import Any

import uvicorn
from starlette.responses import Response
from starlette.types import ASGIApp, Receive, Scope, Send
from uvicorn.protocols.http.h11_impl import H11Protocol

_CLOSE = "tms_simulator.close_connection"


def connection_closer(scope: Scope) -> Callable[[], None]:
    """Return the function that drops this connection without an answer."""
    close: Callable[[], None] | None = scope.get("extensions", {}).get(_CLOSE)
    if close is None:
        raise RuntimeError("this fault needs a real connection: run the app with serve()")
    return close


class DroppedConnection(Response):
    """Closes the connection without sending a byte, at once or after a silence."""

    def __init__(self, after_seconds: float = 0) -> None:
        super().__init__()
        self._after_seconds = after_seconds

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        close = connection_closer(scope)
        # Stop waiting early if the client gives up first.
        with suppress(TimeoutError):
            async with asyncio.timeout(self._after_seconds):
                await _client_gone(receive)
        close()
        # Uvicorn would answer 500 if we returned before it noticed the closed socket.
        await _client_gone(receive)


async def _client_gone(receive: Receive) -> None:
    while (await receive())["type"] != "http.disconnect":
        pass


class _DroppableProtocol(H11Protocol):
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        inner = self.app

        async def app(scope: Scope, receive: Receive, send: Send) -> None:
            scope.setdefault("extensions", {})[_CLOSE] = self.transport.close
            await inner(scope, receive, send)

        self.app = app


@contextmanager
def serve(app: ASGIApp, port: int = 0, host: str = "127.0.0.1") -> Iterator[str]:
    """Serve the app and yield its base URL. Port 0 picks a free port."""
    config = uvicorn.Config(
        app,
        host=host,
        port=port,
        http=_DroppableProtocol,
        loop="asyncio",
        ws="none",
        lifespan="off",
        log_level="error",
        access_log=False,
        timeout_graceful_shutdown=1,
    )
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    while not server.started:
        if not thread.is_alive():
            raise RuntimeError("the simulator did not start")
        time.sleep(0.005)
    try:
        yield f"http://127.0.0.1:{server.servers[0].sockets[0].getsockname()[1]}"
    finally:
        server.should_exit = True
        thread.join()
