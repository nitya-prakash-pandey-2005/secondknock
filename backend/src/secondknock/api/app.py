"""Builds the API and starts it.

Later modules add their routes in create_app. They find the shared connections in app.state.
"""

import asyncio
import logging
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from enum import StrEnum
from pathlib import Path

import uvicorn
from alembic.script import ScriptDirectory
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from sqlalchemy import text
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from secondknock.api import (
    auth,
    calls,
    chat,
    console,
    desk_actions,
    desk_story,
    eval_view,
    events,
    telegram,
    webhooks,
    whatsapp,
)
from secondknock.api import eval as evaluation
from secondknock.api.errors import install_errors
from secondknock.channels.telegram_bot import open_bot
from secondknock.channels.twilio import make_twilio
from secondknock.config import Settings
from secondknock.conversation.engine import open_engine
from secondknock.db.engine import create_engine, session_factory
from secondknock.safety.logging import configure_logging
from secondknock.tms.client import open_http
from secondknock.voice.calls import open_voice

READY_TIMEOUT_SECONDS = 3
# Longer than most answers. A courier write that is cut off is finished from the outbox.
SHUTDOWN_SECONDS = 30
_HEALTH_PATHS = frozenset({"/healthz", "/readyz"})
# The production image keeps the folders of this repository, so this works in both.
_MIGRATIONS = Path(__file__).resolve().parents[3] / "migrations"

_log = logging.getLogger(__name__)


class ApiEvent(StrEnum):
    REQUEST = "request"
    NOT_READY = "not_ready"


def create_app(settings: Settings) -> FastAPI:
    configure_logging()
    scripts = ScriptDirectory(str(_MIGRATIONS))
    newest = _newest_revision(scripts)
    known = {script.revision for script in scripts.walk_revisions()}

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.engine = create_engine(settings.database_url.get_secret_value())
        app.state.sessions = session_factory(app.state.engine)
        try:
            async with (
                open_http(settings) as app.state.http,
                open_engine(settings, app.state.engine, app.state.http) as app.state.conversations,
                open_voice(settings, app.state.engine, app.state.conversations) as app.state.voice,
                open_bot(settings) as app.state.bot,
            ):
                yield
        finally:
            await app.state.engine.dispose()

    # The interactive docs would show every route to everyone.
    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.state.settings = settings
    app.state.twilio = make_twilio(settings)
    app.add_middleware(_RequestLog)
    install_errors(app)
    app.include_router(auth.router)
    app.include_router(console.router)
    app.include_router(desk_actions.router)
    app.include_router(desk_story.router)
    app.include_router(events.router)

    if settings.eval_enabled:
        app.include_router(evaluation.router)
        app.include_router(eval_view.router)
    app.include_router(chat.router)
    app.include_router(calls.router)
    app.include_router(telegram.router)
    app.include_router(webhooks.router)
    if app.state.twilio:
        whatsapp.add_whatsapp(app, app.state.twilio)

    @app.get("/healthz")
    async def healthz() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/readyz")
    async def readyz() -> JSONResponse:
        try:
            async with asyncio.timeout(READY_TIMEOUT_SECONDS), app.state.engine.connect() as db:
                revision = await db.scalar(text("SELECT version_num FROM alembic_version"))
        except Exception:
            # Whatever is wrong, the public answer is the same. The log has the error's type.
            _log.warning(ApiEvent.NOT_READY, exc_info=True)
            revision = None
        # A revision this code does not know comes from a newer release: we were rolled back.
        if revision is None or (revision in known and revision != newest):
            return JSONResponse({"status": "unavailable"}, status_code=503)
        return JSONResponse({"status": "ok"})

    return app


def _newest_revision(scripts: ScriptDirectory) -> str | None:
    return scripts.get_current_head()


class _RequestLog:
    """One line for each request, without its address: that can hold a conversation ID."""

    def __init__(self, app: ASGIApp) -> None:
        self._app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["path"] in _HEALTH_PATHS:
            await self._app(scope, receive, send)
            return
        started = time.perf_counter()
        status = 500

        async def note_status(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
            await send(message)

        try:
            await self._app(scope, receive, note_status)
        finally:
            duration_ms = (time.perf_counter() - started) * 1000
            _log.info(ApiEvent.REQUEST, extra={"status_code": status, "duration_ms": duration_ms})


def main() -> None:
    configure_logging()
    try:
        settings = Settings()
    except ValidationError as error:
        names = sorted({str(problem["loc"][0]).upper() for problem in error.errors()})
        raise SystemExit(f"Missing or invalid settings: {', '.join(names)}") from None
    uvicorn.run(
        create_app(settings),
        # Every address of the container. Only the proxy can reach it there.
        host="",
        port=8000,
        log_config=None,
        # Uvicorn's own access lines quote the address. _RequestLog replaces them.
        access_log=False,
        server_header=False,
        # The proxy passes the visitor's IP address on.
        proxy_headers=True,
        forwarded_allow_ips="*",
        timeout_graceful_shutdown=SHUTDOWN_SECONDS,
    )


if __name__ == "__main__":
    main()
