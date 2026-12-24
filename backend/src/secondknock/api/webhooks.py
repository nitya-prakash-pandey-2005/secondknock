"""The courier's webhook. The answer is always 202, whatever comes in, so it tells nobody
whether a shipment exists or whether we liked the message. See ingest/webhook.py."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import timedelta

from fastapi import APIRouter, BackgroundTasks, FastAPI, Request, Response
from starlette.requests import ClientDisconnect

from secondknock.conversation.engine import Engine
from secondknock.ingest.background import background_engine
from secondknock.ingest.intake import Intake
from secondknock.ingest.webhook import LONGEST_BODY, HintLimit, find_awb, follow_hint
from secondknock.understanding.llm import NoProvider


@asynccontextmanager
async def _open_limit(app: FastAPI) -> AsyncIterator[None]:
    app.state.hint_limit = HintLimit()
    yield


router = APIRouter(prefix="/api/webhooks", lifespan=_open_limit)


@router.post("/tms")
async def courier_event(request: Request, tasks: BackgroundTasks) -> Response:
    state = request.app.state
    conversations: Engine = state.conversations
    times = conversations.couriers.times
    limit: HintLimit = state.hint_limit
    awb = find_awb(await _read(request))
    if awb and limit.allows(awb, times.clock.now()):
        engine = background_engine(state.settings, state.engine, state.http, NoProvider(), times)
        max_age = timedelta(hours=state.settings.new_failure_hours)
        intake = Intake(state.engine, engine, max_age)
        # Runs after the answer. If the process stops first, polling finds the event.
        tasks.add_task(follow_hint, state.engine, engine, intake, awb)
    return Response(status_code=202, background=tasks)


async def _read(request: Request) -> bytes:
    """The body, or as much of it as shows that it is too long."""
    body = b""
    try:
        async for chunk in request.stream():
            body += chunk
            if len(body) > LONGEST_BODY:
                break
    except ClientDisconnect:
        return b""
    return body
