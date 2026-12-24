"""Reads an answer that never ends. httpx waits for the whole body of an app in this process, so
the test for live updates calls the app itself."""

import asyncio
import json
from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI
from starlette.types import Message, Scope


class Stream:
    """One open page. `text` is everything it has received."""

    def __init__(self, app: FastAPI, path: str, headers: Mapping[str, str], address: str) -> None:
        self.status = 0
        self.headers: dict[str, str] = {}
        self.text = ""
        self.reads = asyncio.Event()  # Clear it, and the page stops taking what we send.
        self.reads.set()
        self._news = asyncio.Condition()
        self._gone = asyncio.Event()
        self._asked = False
        scope: Scope = {
            "type": "http",
            "asgi": {"version": "3.0", "spec_version": "2.3"},
            "http_version": "1.1",
            "method": "GET",
            "scheme": "https",
            "path": path,
            "raw_path": path.encode(),
            "query_string": b"",
            "root_path": "",
            "headers": [(name.lower().encode(), v.encode()) for name, v in headers.items()],
            "client": (address, 50000),
            "server": ("api.test", 443),
        }
        self.task = asyncio.create_task(self._run(app, scope))

    async def _run(self, app: FastAPI, scope: Scope) -> None:
        try:
            await app(scope, self._receive, self._send)
        finally:
            async with self._news:
                self._news.notify_all()

    async def _receive(self) -> Message:
        if not self._asked:
            self._asked = True
            return {"type": "http.request", "body": b"", "more_body": False}
        await self._gone.wait()
        return {"type": "http.disconnect"}

    async def _send(self, message: Message) -> None:
        await self.reads.wait()
        async with self._news:
            if message["type"] == "http.response.start":
                self.status = message["status"]
                self.headers = {k.decode(): v.decode() for k, v in message["headers"]}
            else:
                self.text += message.get("body", b"").decode()
            self._news.notify_all()

    @property
    def events(self) -> list[tuple[int, dict[str, Any]]]:
        """(number, data) of each event so far."""
        found = []
        for block in self.text.split("\n\n")[:-1]:
            lines = dict(line.split(": ", 1) for line in block.splitlines() if line[0] != ":")
            if "id" in lines:
                found.append((int(lines["id"]), json.loads(lines["data"])))
        return found

    @property
    def numbers(self) -> list[int]:
        return [number for number, _ in self.events]

    async def begin(self) -> None:
        async with asyncio.timeout(5), self._news:
            await self._news.wait_for(lambda: bool(self.text) or self.task.done())

    async def until(self, words: str | int, times: int = 1) -> None:
        """Wait until these words, or the event with this number, have come."""
        words = f"id: {words}\n" if isinstance(words, int) else words
        async with asyncio.timeout(5), self._news:
            await self._news.wait_for(lambda: self.text.count(words) >= times or self.task.done())
        assert self.text.count(words) >= times, (self.status, self.text)

    async def end(self) -> None:
        """Wait until the server ends the answer."""
        async with asyncio.timeout(5):
            await self.task

    async def close(self) -> None:
        """The visitor closes the page."""
        self._gone.set()
        self.reads.set()
        await self.end()


@asynccontextmanager
async def open_stream(
    app: FastAPI, path: str, headers: Mapping[str, str], address: str = "203.0.113.1"
) -> AsyncIterator[Stream]:
    """A stream whose first part has arrived, or a refusal."""
    stream = Stream(app, path, headers, address)
    try:
        await stream.begin()
        yield stream
    finally:
        await stream.close()
