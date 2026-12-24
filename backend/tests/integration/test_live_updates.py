"""Server-sent events: what arrives, who may listen, and how a stream ends."""

import asyncio
import json
import os
import signal
import subprocess
import sys
import time
from collections.abc import AsyncIterator
from contextlib import AbstractAsyncContextManager
from datetime import datetime, timedelta
from typing import Any

import httpx
import pytest
from sqlalchemy import event, func, select, update

from integration.desk_support import DESK, Team, add_team
from integration.signing_in import Site, open_site
from integration.stream import Stream, open_stream
from secondknock.api import events
from secondknock.api.access import COOKIE, new_session
from secondknock.db.models import Role, Session, TimelineEvent, User

EVENTS = f"{DESK}/events"
QUICK = 0.02


@pytest.fixture(autouse=True)
def quick(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(events, "LOOK_EVERY_SECONDS", QUICK)


@pytest.fixture
async def site(database_url: str) -> AsyncIterator[Site]:
    async with open_site(database_url) as site:
        yield site


@pytest.fixture
async def team(site: Site) -> Team:
    return await add_team(site)


async def cookie(team: Team, user: User | None = None) -> str:
    user = user or await team.user(Role.VIEWER)
    async with team.sessions.begin() as db:
        return new_session(db, user, team.site.clock.now())


def listen(
    team: Team, token: str, last: int | str | None = None, address: str = "203.0.113.1"
) -> AbstractAsyncContextManager[Stream]:
    headers = {"Cookie": f"{COOKIE}={token}"}
    if last is not None:
        headers["Last-Event-ID"] = str(last)
    return open_stream(team.site.app, EVENTS, headers, address)


async def ago(team: Team, seconds: float) -> datetime:
    """By the clock of the database, which gives every event its time."""
    async with team.sessions() as db:
        now: datetime = (await db.execute(select(func.now()))).scalar_one()
    return now - timedelta(seconds=seconds)


# --- what arrives ------------------------------------------------------------------------


async def test_a_change_arrives_with_its_name_only(team: Team) -> None:
    row = await team.conversation()
    async with listen(team, await cookie(team)) as page:
        assert page.status == 200
        assert page.headers["content-type"].startswith("text/event-stream")
        assert page.headers["cache-control"] == "no-store"
        assert page.headers["x-accel-buffering"] == "no"
        entry = await team.note(row, "taken_over", data={"private": "canary"})
        await page.until(entry.seq)
        assert page.events == [(entry.seq, {"ref": str(row.ref), "kind": "taken_over"})]
        await asyncio.sleep(5 * QUICK)  # The same entry is read again in every look.
        assert page.numbers == [entry.seq]
        assert row.id not in page.text
        assert "canary" not in page.text


async def test_another_tenant_hears_nothing_of_it(team: Team) -> None:
    others = await add_team(team.site)
    theirs, ours = await others.conversation(), await team.conversation()
    # Both tenants listen, so the one reader of the timeline finds the entries of both.
    async with (
        listen(team, await cookie(team)) as page,
        listen(others, await cookie(others)) as their_page,
    ):
        hidden = await others.note(theirs, "taken_over")
        entry = await team.note(ours, "taken_over")
        await page.until(entry.seq)
        await their_page.until(hidden.seq)
        assert their_page.numbers == [hidden.seq]
        assert page.numbers == [entry.seq]
    # Also not with their number as the last one.
    async with listen(team, await cookie(team), hidden.seq) as page:
        await page.until(entry.seq)
        assert str(theirs.ref) not in page.text


async def test_a_page_that_comes_back_gets_what_it_missed(team: Team) -> None:
    row, long_ago = await team.conversation(), await ago(team, 3600)
    first = await team.note(row, "message_received", at=long_ago - timedelta(minutes=1))
    second = await team.note(row, "message_sent", at=long_ago)
    third = await team.note(row, "write_settled", at=long_ago)
    async with listen(team, await cookie(team), first.seq) as page:
        await page.until(third.seq)
        assert page.numbers == [second.seq, third.seq]


@pytest.mark.parametrize("last", [None, "", "0", "x", "-1", "9" * 30, "٣"])
async def test_a_new_page_starts_with_the_last_ten_seconds(team: Team, last: str | None) -> None:
    row = await team.conversation()
    await team.note(row, "message_received", at=await ago(team, 60))
    recent = await team.note(row, "message_sent", at=await ago(team, 5))
    async with listen(team, await cookie(team), last) as page:
        await page.until(recent.seq)
        assert page.numbers == [recent.seq]


async def test_a_lower_number_that_is_saved_later_still_arrives(team: Team) -> None:
    """The number is given out before the transaction ends, so numbers can overtake."""
    row = await team.conversation()
    token = await cookie(team)
    async with listen(team, token) as page:
        async with team.sessions.begin() as slow:
            late = TimelineEvent(
                tenant_id=team.tenant_id,
                shipment_id=row.shipment_id,
                conversation_id=row.id,
                kind="message_received",
                actor="customer",
            )
            slow.add(late)
            await slow.flush()
            quick = await team.note(row, "message_sent")
            assert late.seq < quick.seq
            await page.until(quick.seq)
        await page.until(late.seq)
        assert page.numbers == [quick.seq, late.seq]
    # A page that had seen only the higher number gets the lower one too.
    async with listen(team, token, quick.seq) as page:
        await page.until(late.seq)


async def test_a_very_long_absence_brings_only_the_newest(
    team: Team, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(events, "MOST_REPLAYED", 2)
    row, long_ago = await team.conversation(), await ago(team, 3600)
    numbers = [(await team.note(row, "message_sent", at=long_ago)).seq for _ in range(4)]
    async with listen(team, await cookie(team), numbers[0]) as page:
        await page.until(numbers[-1])
        assert page.numbers == numbers[-2:]


async def test_a_short_failure_of_the_database_loses_nothing(
    team: Team, monkeypatch: pytest.MonkeyPatch
) -> None:
    row = await team.conversation()
    look, failures = events.Hub._look, 0

    async def broken(*args: Any) -> Any:
        nonlocal failures
        failures += 1
        raise OSError

    async with listen(team, await cookie(team)) as page:
        first = await team.note(row, "message_received")
        await page.until(first.seq)
        monkeypatch.setattr(events.Hub, "_look", broken)
        second = await team.note(row, "message_sent")
        while failures < 3:
            await asyncio.sleep(QUICK)
        assert page.numbers == [first.seq]
        monkeypatch.setattr(events.Hub, "_look", look)
        await page.until(second.seq)


# --- what it costs -----------------------------------------------------------------------


async def test_one_look_for_all_pages_and_none_without_a_page(team: Team) -> None:
    looks = 0

    def count(connection: Any, cursor: Any, statement: str, *rest: Any) -> None:
        nonlocal looks
        looks += "FROM timeline_events" in statement

    engine = team.site.app.state.engine
    tokens = [await cookie(team) for _ in range(5)]
    event.listen(engine.sync_engine, "before_cursor_execute", count)
    await asyncio.sleep(5 * QUICK)
    assert looks == 0
    pages = [listen(team, token) for token in tokens]
    for page in pages:
        await page.__aenter__()
    # Every page read once for itself when it opened. From here on there is one reader.
    looks, started = 0, time.monotonic()
    await asyncio.sleep(20 * QUICK)
    # A pause lies between two looks, so more than this is impossible for one reader.
    assert 1 <= looks <= (time.monotonic() - started) / QUICK + 1
    for page in pages:
        await page.__aexit__(None, None, None)
    await asyncio.sleep(2 * QUICK)
    looks = 0
    await asyncio.sleep(5 * QUICK)
    assert looks == 0


async def test_an_open_page_holds_no_connection(
    team: Team, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(events, "LOOK_EVERY_SECONDS", 60)
    pool = team.site.app.state.engine.pool
    async with listen(team, await cookie(team)), listen(team, await cookie(team)):
        async with asyncio.timeout(5):
            while pool.checkedout():
                await asyncio.sleep(QUICK)
        for _ in range(10):
            await asyncio.sleep(QUICK)
            assert pool.checkedout() == 0


async def test_a_page_that_does_not_read_is_cut_off(
    team: Team, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(events, "MOST_WAITING", 3)
    row = await team.conversation()
    async with listen(team, await cookie(team)) as page:
        page.reads.clear()
        for _ in range(8):
            last = await team.note(row, "message_sent")
            await asyncio.sleep(3 * QUICK)
        page.reads.set()
        await page.end()
        # It comes back with its last number and gets the rest.
        assert last.seq not in page.numbers


# --- who may listen ----------------------------------------------------------------------


async def test_a_stream_needs_a_session(team: Team) -> None:
    async with listen(team, "wrong") as page:
        assert page.status == 401


async def test_only_so_many_pages_for_one_visitor(team: Team) -> None:
    user = await team.user(Role.VIEWER)
    token = await cookie(team, user)
    pages = [listen(team, token) for _ in range(events.STREAMS_PER_VISITOR)]
    opened = [await page.__aenter__() for page in pages]
    assert {page.status for page in opened} == {200}
    # Another login of the same user at the same place counts together with it.
    async with listen(team, await cookie(team, user)) as page:
        assert page.status == 429
        assert json.loads(page.text)["error"]["code"] == "too_many_streams"
        assert page.headers["retry-after"] == "30"
    # Guests share one login, so somebody elsewhere is not kept out.
    async with listen(team, token, address="198.51.100.7") as page:
        assert page.status == 200
    async with listen(team, await cookie(team)) as page:
        assert page.status == 200
    await opened[0].close()
    async with listen(team, token) as page:
        assert page.status == 200
    for page in opened:
        await page.close()


async def test_many_pages_at_the_same_moment_do_not_pass_the_limit(team: Team) -> None:
    token = await cookie(team)
    pages = [listen(team, token) for _ in range(events.STREAMS_PER_VISITOR + 4)]
    opened = await asyncio.gather(*(page.__aenter__() for page in pages))
    await asyncio.sleep(5 * QUICK)
    still_open = [page for page in opened if not page.task.done()]
    assert len(still_open) == events.STREAMS_PER_VISITOR
    for page in opened:
        await page.close()


async def test_one_login_cannot_take_everything(
    team: Team, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(events, "STREAMS_PER_USER", 2)
    token = await cookie(team)
    async with (
        listen(team, token, address="198.51.100.1"),
        listen(team, token, address="198.51.100.2"),
        listen(team, token, address="198.51.100.3") as third,
    ):
        assert third.status == 429


# --- how it ends -------------------------------------------------------------------------


@pytest.mark.parametrize("reason", ["signed out", "disabled", "expired"])
async def test_a_session_that_ends_closes_the_stream(
    team: Team, reason: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(events, "CHECK_EVERY_SECONDS", 5 * QUICK)
    user, now = await team.user(Role.VIEWER), team.site.clock.now()
    colleague = await team.user(Role.VIEWER)
    async with (
        listen(team, await cookie(team, user)) as page,
        listen(team, await cookie(team, colleague)) as other,
    ):
        await page.until(": still here", times=2)
        async with team.sessions.begin() as db:
            if reason == "signed out":
                mine = update(Session).where(Session.user_id == user.id)
                await db.execute(mine.values(revoked_at=now))
            elif reason == "expired":
                mine = update(Session).where(Session.user_id == user.id)
                await db.execute(mine.values(expires_at=now))
            else:
                await db.execute(update(User).where(User.id == user.id).values(disabled_at=now))
        await page.end()
        entry = await team.note(await team.conversation(), "taken_over")
        await other.until(entry.seq)
        assert entry.seq not in page.numbers


async def test_a_page_that_is_open_for_long_stays_signed_in(
    team: Team, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A session ends after two hours without use. Watching the desk is a use."""
    monkeypatch.setattr(events, "CHECK_EVERY_SECONDS", QUICK)
    async with listen(team, await cookie(team)) as page:
        for hours in range(1, 4):
            team.site.clock.advance(3600)
            await page.until(": still here", times=page.text.count(": still here") + 2)
            assert not page.task.done(), hours


async def test_when_the_server_stops_the_streams_end_at_once(team: Team) -> None:
    token = await cookie(team)
    async with listen(team, token) as page:
        team.site.app.state.live.stop()
        await page.end()
    async with listen(team, token) as page:
        assert page.status == 503
        assert json.loads(page.text)["error"]["code"] == "restarting"


async def test_the_real_server_does_not_wait_for_open_pages(team: Team, database_url: str) -> None:
    """Without our own signal handler it would wait 30 seconds for each open page."""
    async with team.sessions.begin() as db:
        # This server lives in the present, and the session has to do the same.
        now = (await db.execute(select(func.now()))).scalar_one()
        token = new_session(db, await team.user(), now)
    server = subprocess.Popen(
        [sys.executable, "-m", "secondknock.api.app"],
        env=os.environ
        | {
            "DATABASE_URL": database_url,
            "SECRET_KEY": "k" * 32,
            "TMS_BASE_URL": "http://tms.test",
        },
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        async with httpx.AsyncClient(base_url="http://127.0.0.1:8000", timeout=10) as browser:
            for _ in range(200):
                try:
                    await browser.get("/healthz")
                    break
                except httpx.ConnectError:
                    await asyncio.sleep(0.05)
            headers = {"Cookie": f"{COOKIE}={token}"}
            async with browser.stream("GET", EVENTS, headers=headers) as answer:
                assert answer.status_code == 200
                parts = answer.aiter_text()
                assert "retry:" in await anext(parts)
                server.send_signal(signal.SIGTERM)
                started = time.monotonic()
                # The answer ends properly, so the browser comes back by itself.
                assert [part async for part in parts] == []
                await asyncio.to_thread(server.wait, 10)
                assert time.monotonic() - started < 5
    finally:
        server.kill()
        server.wait()
