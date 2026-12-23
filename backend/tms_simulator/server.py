"""Runs the simulator on a real local port, in a thread.

A lost response must be a connection that really closes. ASGI has no message for that,
so the protocol below hands the app a function that closes the socket.
"""

import socket
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Any

import uvicorn
from starlette.types import ASGIApp, Receive, Scope, Send
from uvicorn.protocols.http.h11_impl import H11Protocol

_CLOSE = "tms_simulator.close_connection"


def connection_closer(scope: Scope) -> Callable[[], None]:
    """Return the function that drops this connection without an answer."""
    close: Callable[[], None] | None = scope.get("extensions", {}).get(_CLOSE)
    if close is None:
        raise RuntimeError("this fault needs a real connection: run the app with serve()")
    return close


class _DroppableProtocol(H11Protocol):
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        inner = self.app

        async def app(scope: Scope, receive: Receive, send: Send) -> None:
            scope.setdefault("extensions", {})[_CLOSE] = self.transport.close
            await inner(scope, receive, send)

        self.app = app


@contextmanager
def serve(app: ASGIApp, port: int = 0) -> Iterator[str]:
    """Serve the app and yield its base URL. Port 0 picks a free port."""
    config = uvicorn.Config(
        app,
        http=_DroppableProtocol,
        loop="asyncio",
        ws="none",
        lifespan="off",
        log_level="error",
        access_log=False,
        timeout_graceful_shutdown=1,
    )
    server = uvicorn.Server(config)
    with socket.create_server(("127.0.0.1", port)) as listener:
        thread = threading.Thread(target=server.run, args=([listener],), daemon=True)
        thread.start()
        while not server.started:
            if not thread.is_alive():
                raise RuntimeError("the simulator did not start")
            time.sleep(0.005)
        try:
            yield f"http://127.0.0.1:{listener.getsockname()[1]}"
        finally:
            server.should_exit = True
            thread.join()
