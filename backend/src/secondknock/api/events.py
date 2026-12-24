"""Live updates: tells every open desk which conversation has changed.

The browser gets {"ref", "kind"} and reads the conversation again, so an event holds nothing
private, and one that comes twice does no harm.

One task reads the timeline for all listeners, once a second and only while somebody listens.
The numbers of the timeline are given out before a transaction commits, so a lower number can
appear after a higher one. That is why every look goes back 10 seconds further than the last
one, and why what was already seen is skipped.
"""

import asyncio
import json
import logging
import re
import signal
import threading
import uuid
from collections import Counter, deque
from collections.abc import AsyncIterator, Callable, Iterator, Sequence
from contextlib import asynccontextmanager, contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import StrEnum
from types import FrameType
from typing import Annotated, Any

from fastapi import APIRouter, Depends, FastAPI, Request
from fastapi.responses import StreamingResponse
from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from secondknock.api.access import COOKIE, RouteClock, SignedIn, find_session, require
from secondknock.api.errors import ApiError
from secondknock.clock import Clock
from secondknock.db.models import Conversation, Role, TimelineEvent
from secondknock.safety.throttle import visitor_key

LOOK_EVERY_SECONDS = 1.0
LOOK_BACK = timedelta(seconds=10)
# A signed-out reader hears nothing more after this time. The line that is sent then also
# keeps proxies from closing a quiet stream.
CHECK_EVERY_SECONDS = 10.0
# More than this after a long break is pointless: the page then reads everything again.
MOST_REPLAYED = 1_000
# A browser that does not read its events is cut off, and comes back with its last number.
MOST_WAITING = 1_000

# The guest and the demo login are shared by many visitors. So the small limit is for one user
# at one address, and the large one keeps a single login from taking everything.
STREAMS_PER_VISITOR = 6
STREAMS_PER_USER = 100

_NUMBER = re.compile(r"[0-9]{1,18}")
_log = logging.getLogger(__name__)


class LiveEvent(StrEnum):
    LOOK_FAILED = "live_updates_failed"


@dataclass(frozen=True, slots=True)
class Change:
    seq: int
    tenant_id: uuid.UUID
    ref: uuid.UUID
    kind: str

    def as_message(self) -> str:
        data = json.dumps({"ref": str(self.ref), "kind": self.kind})
        return f"id: {self.seq}\ndata: {data}\n\n"


@dataclass(eq=False, slots=True)
class Listener:
    """One open stream."""

    tenant_id: uuid.UUID
    user: str
    visitor: str
    waiting: deque[Change] = field(default_factory=deque)
    awake: asyncio.Event = field(default_factory=asyncio.Event)
    cut_off: bool = False

    def offer(self, change: Change) -> None:
        if len(self.waiting) >= MOST_WAITING:
            self.cut_off = True
        else:
            self.waiting.append(change)
        self.awake.set()

    async def wait(self, seconds: float) -> list[Change]:
        """What is new. Empty after this time without news."""
        try:
            async with asyncio.timeout(seconds):
                await self.awake.wait()
        except TimeoutError:
            return []
        self.awake.clear()
        changes = list(self.waiting)
        self.waiting.clear()
        return changes


class Hub:
    """Reads the timeline once for everybody and passes each change to its tenant."""

    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions
        self._listeners: set[Listener] = set()
        self._needed = asyncio.Event()
        self.stopping = False

    @contextmanager
    def listen(self, who: SignedIn, address: str) -> Iterator[Listener]:
        user = str(who.user_id)
        listener = Listener(who.tenant_id, user, f"{user} {address}")
        self._listeners.add(listener)
        self._needed.set()
        try:
            yield listener
        finally:
            self._listeners.discard(listener)
            if not self._listeners:
                self._needed.clear()

    def is_full(self, who: SignedIn, address: str) -> bool:
        users = Counter(listener.user for listener in self._listeners)
        visitors = Counter(listener.visitor for listener in self._listeners)
        user = str(who.user_id)
        return (
            visitors[f"{user} {address}"] >= STREAMS_PER_VISITOR or users[user] >= STREAMS_PER_USER
        )

    def stop(self) -> None:
        """End every stream now. The server waits for open answers before it goes down."""
        self.stopping = True
        for listener in self._listeners:
            listener.awake.set()

    async def run(self) -> None:
        since: datetime | None = None
        seen: set[int] = set()
        while True:
            if not self._needed.is_set():
                await self._needed.wait()
                # Whoever comes now asks for the time before this moment itself.
                since, seen = None, set()
            try:
                changes, now = await self._look(since)
            except Exception:
                # `since` stays, so the next look covers this gap too.
                _log.warning(LiveEvent.LOOK_FAILED, exc_info=True)
            else:
                for change in changes:
                    if change.seq not in seen:
                        self._pass_on(change)
                since, seen = now - LOOK_BACK, {change.seq for change in changes}
            await asyncio.sleep(LOOK_EVERY_SECONDS)

    def _pass_on(self, change: Change) -> None:
        for listener in self._listeners:
            if listener.tenant_id == change.tenant_id:
                listener.offer(change)

    async def _look(self, since: datetime | None) -> tuple[Sequence[Change], datetime]:
        tenants = {listener.tenant_id for listener in self._listeners}
        async with self._sessions() as db:
            now: datetime = (await db.execute(select(func.now()))).scalar_one()
            query = _changes().where(
                TimelineEvent.tenant_id.in_(tenants),
                TimelineEvent.at >= (since or now - LOOK_BACK),
            )
            found = await db.execute(query.order_by(TimelineEvent.seq))
            return [Change(*row) for row in found], now

    async def missed(self, tenant_id: uuid.UUID, last_seen: int | None) -> list[Change]:
        """What a new stream starts with: everything after its last event, or the last moments.

        Something with a lower number may have been saved after that event, so this looks back
        from it as well. The browser may get a few of them twice.
        """
        async with self._sessions() as db:
            since = await _time_of(db, tenant_id, last_seen) if last_seen else None
            query = _changes().where(TimelineEvent.tenant_id == tenant_id)
            if since is None:
                query = query.where(TimelineEvent.at >= func.now() - LOOK_BACK)
            else:
                query = query.where(
                    or_(
                        TimelineEvent.seq > last_seen,
                        and_(TimelineEvent.at >= since - LOOK_BACK, TimelineEvent.seq < last_seen),
                    )
                )
            newest = query.order_by(TimelineEvent.seq.desc()).limit(MOST_REPLAYED)
            return [Change(*row) for row in await db.execute(newest)][::-1]


async def _time_of(db: AsyncSession, tenant_id: uuid.UUID, seq: int) -> datetime | None:
    query = select(TimelineEvent.at).where(
        TimelineEvent.tenant_id == tenant_id, TimelineEvent.seq == seq
    )
    return await db.scalar(query)


def _changes() -> Any:
    """Entries without a conversation, such as a new shipment, are nothing the desk shows."""
    return select(
        TimelineEvent.seq, TimelineEvent.tenant_id, Conversation.ref, TimelineEvent.kind
    ).join(
        Conversation,
        and_(
            Conversation.tenant_id == TimelineEvent.tenant_id,
            Conversation.id == TimelineEvent.conversation_id,
        ),
    )


# --- starting and stopping ---------------------------------------------------------------


@asynccontextmanager
async def _open_hub(app: FastAPI) -> AsyncIterator[None]:
    hub = app.state.live = Hub(app.state.sessions)
    task = asyncio.create_task(hub.run())
    try:
        with _on_shutdown(hub.stop):
            yield
    finally:
        hub.stop()
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)


@contextmanager
def _on_shutdown(stop: Callable[[], None]) -> Iterator[None]:
    """Call `stop` as soon as the server is told to go down.

    Uvicorn waits for open answers first and only then ends the app. A stream never ends by
    itself, so without this every restart would take the full waiting time. We listen to the
    same signals and then let uvicorn's own handler do its work.
    """
    if threading.current_thread() is not threading.main_thread():
        yield  # Only the main thread may do this. In tests the server runs beside it.
        return
    loop = asyncio.get_running_loop()
    earlier: dict[int, Any] = {}

    def tell(number: int, frame: FrameType | None) -> None:
        loop.call_soon_threadsafe(stop)
        handler = earlier[number]
        if callable(handler):
            handler(number, frame)

    number: int
    for number in (signal.SIGTERM, signal.SIGINT):
        # If nobody handles it, the process ends at once, and that is fine.
        if callable(signal.getsignal(number)):
            earlier[number] = signal.signal(number, tell)
    try:
        yield
    finally:
        for number, handler in earlier.items():
            signal.signal(number, handler)


router = APIRouter(prefix="/api/console", lifespan=_open_hub)


# --- the route ---------------------------------------------------------------------------


@router.get("/events")
async def events(
    request: Request, clock: RouteClock, who: Annotated[SignedIn, Depends(require(Role.VIEWER))]
) -> StreamingResponse:
    hub: Hub = request.app.state.live
    address = visitor_key(request.client.host if request.client else None)
    if hub.stopping:
        raise ApiError(503, "restarting", "Please try again.", headers={"Retry-After": "5"})
    if hub.is_full(who, address):
        headers = {"Retry-After": "30"}
        raise ApiError(429, "too_many_streams", "Too many open pages.", headers=headers)
    given = request.headers.get("Last-Event-ID", "")
    last_seen = int(given) if _NUMBER.fullmatch(given) else None
    return StreamingResponse(
        _stream(hub, request, clock, who, address, last_seen),
        media_type="text/event-stream",
        # Told to every proxy on the way: pass it on at once and keep nothing.
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
    )


async def _stream(
    hub: Hub, request: Request, clock: Clock, who: SignedIn, address: str, last_seen: int | None
) -> AsyncIterator[str]:
    if hub.is_full(who, address):
        return  # Many came at the same moment. The next try gets the proper answer.
    sessions, token = request.app.state.sessions, request.cookies[COOKIE]
    timer = asyncio.get_running_loop().time
    with hub.listen(who, address) as listener:
        # Listening starts before this read, so nothing falls between the two.
        start = await hub.missed(who.tenant_id, last_seen)
        sent = {change.seq for change in start}
        yield "retry: 3000\n\n" + "".join(change.as_message() for change in start)
        check_at = timer() + CHECK_EVERY_SECONDS
        while not (hub.stopping or listener.cut_off):
            changes = await listener.wait(max(0, check_at - timer()))
            if timer() >= check_at:
                if await find_session(sessions, token, clock.now()) is None:
                    return
                check_at = timer() + CHECK_EVERY_SECONDS
                yield ": still here\n\n"
            for change in changes:
                if change.seq not in sent:
                    yield change.as_message()
