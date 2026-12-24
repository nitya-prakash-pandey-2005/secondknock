"""Signing in, and what an attacker without a password can learn or break."""

import asyncio
import json
import threading
import uuid
from collections.abc import AsyncIterator
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime

import argon2
import httpx
import pytest
from sqlalchemy import func, select, update

from integration.signing_in import PASSWORD, Site, open_site, sign_in
from secondknock.admin import create_user, ensure_demo
from secondknock.api.auth import MAX_PASSWORD, _Door, hash_password
from secondknock.db.models import Role, Session, Tenant, TenantKind, User
from secondknock.safety.logging import configure_logging

COOKIE = "__Host-secondknock"
WRONG = "wrong"
MINUTE = 60
START = datetime(2026, 12, 21, 6, 0, tzinfo=UTC)


@pytest.fixture
async def site(database_url: str) -> AsyncIterator[Site]:
    async with open_site(database_url) as site:
        yield site


async def try_login(
    browser: httpx.AsyncClient, login: str, password: str = WRONG
) -> httpx.Response:
    return await browser.post("/api/auth/login", json={"login": login, "password": password})


def code(answer: httpx.Response) -> tuple[int, str]:
    return answer.status_code, answer.json()["error"]["code"]


async def session_count(site: Site, user: User) -> int:
    async with site.sessions() as db:
        query = select(func.count()).where(Session.user_id == user.id)
        return await db.scalar(query) or 0


async def test_login_says_who_you_are_and_sets_a_strict_cookie(site: Site) -> None:
    user = await site.add_user(Role.AGENT)
    browser = site.browser()
    answer = await try_login(browser, user.login, PASSWORD)
    assert answer.status_code == 200
    me = answer.json()
    token = me.pop("csrf_token")
    assert me == {"login": user.login, "role": "agent", "guest": False}
    assert len(token) == 64

    name_and_value, *attributes = answer.headers["Set-Cookie"].split("; ")
    name, value = name_and_value.split("=")
    assert name == COOKIE
    # 32 bytes in base64 without padding.
    assert len(value) == 43
    # A Domain attribute would hand the cookie to other sites, and the prefix forbids it.
    assert {a.lower() for a in attributes} == {
        "httponly",
        "secure",
        "samesite=lax",
        "path=/",
        "max-age=43200",
    }
    assert value not in answer.text
    assert (await browser.get("/api/auth/me")).json() == answer.json()


async def test_the_database_never_holds_the_cookie(site: Site) -> None:
    user = await site.add_user()
    browser = await site.signed_in(user)
    async with site.sessions() as db:
        stored = await db.scalar(select(Session.token_hash).where(Session.user_id == user.id))
    assert stored
    assert stored != browser.cookies[COOKIE]
    thief = site.browser()
    thief.cookies.set(COOKIE, stored, domain="api.test")
    assert code(await thief.get("/api/auth/me")) == (401, "not_signed_in")


async def test_every_sign_in_makes_a_new_session(site: Site) -> None:
    """A token that somebody planted before must not become the visitor's session."""
    user = await site.add_user()
    browser = site.browser()
    planted = "p" * 43
    browser.cookies.set(COOKIE, planted, domain="api.test")
    first = (await try_login(browser, user.login, PASSWORD)).headers["Set-Cookie"]
    second = (await try_login(browser, user.login, PASSWORD)).headers["Set-Cookie"]
    assert planted not in first
    assert first != second
    assert await session_count(site, user) == 2


@pytest.mark.parametrize("change", [str.upper, str.title, lambda name: f"  {name}\t"])
async def test_case_and_outer_spaces_of_the_login_do_not_matter(site: Site, change: object) -> None:
    assert callable(change)
    user = await site.add_user()
    assert (await sign_in(site.browser(), change(user.login)))["login"] == user.login


async def test_a_wrong_login_and_a_wrong_password_look_the_same(site: Site) -> None:
    known, disabled = await site.add_user(), await site.add_user(disabled_at=site.clock.now())
    answers = [
        await try_login(site.browser("203.0.113.1"), known.login),
        await try_login(site.browser("203.0.113.2"), "nobody"),
        await try_login(site.browser("203.0.113.3"), disabled.login, PASSWORD),
        await try_login(site.browser("203.0.113.4"), "", ""),
        await try_login(site.browser("203.0.113.5"), "nul\x00byte", PASSWORD),
        await try_login(site.browser("203.0.113.6"), "' OR 1=1 --", PASSWORD),
    ]
    assert {code(answer) for answer in answers} == {(401, "wrong_login")}
    assert len({answer.text for answer in answers}) == 1
    assert not any("Set-Cookie" in answer.headers for answer in answers)


async def test_an_unknown_login_costs_the_same_work(
    site: Site, monkeypatch: pytest.MonkeyPatch
) -> None:
    checked: list[argon2.Parameters] = []
    real = argon2.PasswordHasher.verify

    def spy(self: argon2.PasswordHasher, stored: str, password: str) -> bool:
        checked.append(argon2.extract_parameters(stored))
        return real(self, stored, password)

    monkeypatch.setattr(argon2.PasswordHasher, "verify", spy)
    disabled = await site.add_user(disabled_at=site.clock.now())
    for login in ((await site.add_user()).login, "nobody", "not a login!", "guest", disabled.login):
        await try_login(site.browser(), login)
    assert len(checked) == 5
    assert len(set(map(str, checked))) == 1
    assert checked[0].type is argon2.Type.ID
    assert checked[0].memory_cost >= 19 * 1024


async def test_password_checks_do_not_stop_other_requests_and_only_two_run(
    site: Site, monkeypatch: pytest.MonkeyPatch
) -> None:
    gate = threading.Event()
    lock = threading.Lock()
    running = most = 0

    def slow(self: argon2.PasswordHasher, stored: str, password: str) -> bool:
        nonlocal running, most
        with lock:
            running += 1
            most = max(most, running)
        gate.wait(5)
        with lock:
            running -= 1
        return True

    users = [await site.add_user() for _ in range(5)]
    monkeypatch.setattr(argon2.PasswordHasher, "verify", slow)
    waiting = [asyncio.create_task(try_login(site.browser(), u.login)) for u in users]
    try:
        async with asyncio.timeout(3):
            while running < 2:
                await asyncio.sleep(0.01)
            assert (await site.browser().get("/healthz")).status_code == 200
            await asyncio.sleep(0.1)
    finally:
        gate.set()
    assert {answer.status_code for answer in await asyncio.gather(*waiting)} == {200}
    assert most == 2


async def test_a_long_password_is_refused_before_any_work(
    site: Site, monkeypatch: pytest.MonkeyPatch
) -> None:
    user = await site.add_user()

    def never(self: argon2.PasswordHasher, stored: str, password: str) -> bool:
        raise AssertionError("a password was checked")

    monkeypatch.setattr(argon2.PasswordHasher, "verify", never)
    answer = await try_login(site.browser(), user.login, "x" * (MAX_PASSWORD + 1))
    assert code(answer) == (422, "invalid_request")


@pytest.mark.parametrize("field", ["login", "password"])
async def test_half_a_letter_is_refused_and_breaks_nothing(site: Site, field: str) -> None:
    """JSON can hold it, but it has no bytes, so neither Postgres nor Argon2 can take it."""
    user = await site.add_user()
    body = {"login": user.login, "password": PASSWORD} | {field: "\ud800"}
    answer = await site.browser().post(
        "/api/auth/login",
        content=json.dumps(body),
        headers={"Content-Type": "application/json"},
    )
    assert answer.status_code in {401, 422}


async def test_five_failures_close_a_login_for_that_visitor_only(site: Site) -> None:
    user = await site.add_user()
    attacker = site.browser("203.0.113.66")
    spellings = [user.login, user.login.upper(), f" {user.login}", f"{user.login} ", user.login]
    for spelling in spellings:
        answer = await try_login(attacker, spelling)
        assert code(answer) == (401, "wrong_login")
        site.clock.advance(MINUTE)
    # The right password must be refused too, or guessing could go on.
    refused = await try_login(attacker, user.login, PASSWORD)
    assert code(refused) == (429, "slow_down")
    assert refused.headers["Retry-After"] == str(10 * MINUTE)
    # Otherwise anybody could lock the owner out, again and again.
    await sign_in(site.browser("203.0.113.99"), user.login)
    site.clock.advance(10 * MINUTE)
    await sign_in(attacker, user.login)


async def test_two_hundred_failures_from_many_addresses_close_a_login_for_everyone() -> None:
    with ThreadPoolExecutor(1) as pool:
        door = _Door(pool)
    for number in range(200):
        assert door.take_try(f"203.0.113.{number}", "agent", START) == 0
    assert door.take_try("198.51.100.1", "agent", START) == 15 * MINUTE
    # A refused try uses up nothing, and other logins stay open.
    for _ in range(5):
        assert door.take_try("198.51.100.1", "other", START) == 0


async def test_unknown_logins_close_in_the_same_way(site: Site) -> None:
    """Otherwise a 429 would tell which logins exist."""
    name = f"nobody-{uuid.uuid4().hex}"
    answers = [await try_login(site.browser(), name) for _ in range(6)]
    assert [answer.status_code for answer in answers] == [401] * 5 + [429]


async def test_many_guesses_at_the_same_moment_do_not_slip_through(site: Site) -> None:
    user = await site.add_user()
    tries = [try_login(site.browser(), user.login) for _ in range(15)]
    statuses = [answer.status_code for answer in await asyncio.gather(*tries)]
    assert statuses.count(401) == 5
    assert statuses.count(429) == 10


async def test_an_address_is_closed_after_twenty_failures_and_others_are_not(site: Site) -> None:
    user = await site.add_user()
    attacker = site.browser("203.0.113.66")
    for number in range(20):
        assert (await try_login(attacker, f"guess-{number}")).status_code == 401
    assert code(await try_login(attacker, user.login, PASSWORD)) == (429, "slow_down")
    await sign_in(site.browser("203.0.113.1"), user.login)


async def test_success_and_refusals_do_not_count_as_failures(site: Site) -> None:
    user, closed = await site.add_user(), await site.add_user()
    browser = site.browser()
    for _ in range(25):
        await sign_in(browser, user.login)
    answers = [await try_login(browser, closed.login) for _ in range(30)]
    assert [answer.status_code for answer in answers] == [401] * 5 + [429] * 25
    # Five failures so far from this address, so fifteen are left.
    for number in range(15):
        assert (await try_login(browser, f"other-{number}")).status_code == 401
    assert (await try_login(browser, "one-more")).status_code == 429


async def test_our_own_failure_does_not_close_a_login(
    site: Site, monkeypatch: pytest.MonkeyPatch
) -> None:
    user = await site.add_user()

    def broken(self: argon2.PasswordHasher, stored: str, password: str) -> bool:
        raise MemoryError

    with monkeypatch.context() as patch:
        patch.setattr(argon2.PasswordHasher, "verify", broken)
        for _ in range(6):
            with pytest.raises(MemoryError):
                await try_login(site.browser(), user.login, PASSWORD)
    await sign_in(site.browser(), user.login)


@pytest.mark.parametrize("path", ["/api/auth/login", "/api/auth/guest"])
@pytest.mark.parametrize("origin", ["cross-site", "same-site"])
async def test_another_site_cannot_sign_a_visitor_in(site: Site, path: str, origin: str) -> None:
    user = await site.add_user()
    answer = await site.browser().post(
        path,
        json={"login": user.login, "password": PASSWORD},
        headers={"Sec-Fetch-Site": origin},
    )
    assert code(answer) == (403, "csrf")
    assert "Set-Cookie" not in answer.headers


@pytest.fixture
async def demo(site: Site) -> AsyncIterator[Site]:
    await ensure_demo(site.sessions)
    yield site
    async with site.sessions.begin() as db:
        await db.execute(
            update(User)
            .where(User.login == "guest")
            .values(role=Role.VIEWER, password_hash="!", disabled_at=None)
        )


async def test_a_password_changed_during_the_check_opens_no_session(
    demo: Site, monkeypatch: pytest.MonkeyPatch
) -> None:
    async with demo.sessions() as db:
        tenant = (await db.scalars(select(Tenant).where(Tenant.name == "demo"))).one()
    user = await demo.add_user(tenant_id=tenant.id)
    real = _Door.fits

    async def change_it_meanwhile(self: _Door, found: User | None, password: str) -> bool:
        fits = await real(self, found, password)
        new, now = "another long password", demo.clock.now()
        await create_user(demo.sessions, "demo", user.login, Role.AGENT, new, now)
        return fits

    with monkeypatch.context() as patch:
        patch.setattr(_Door, "fits", change_it_meanwhile)
        answer = await try_login(demo.browser(), user.login, PASSWORD)
    assert code(answer) == (401, "wrong_login")
    assert "Set-Cookie" not in answer.headers
    assert await session_count(demo, user) == 0
    await sign_in(demo.browser(), user.login, "another long password")


async def test_a_guest_is_a_viewer_of_the_demo(demo: Site) -> None:
    browser = demo.browser()
    answer = await browser.post("/api/auth/guest")
    assert answer.status_code == 200
    me = answer.json()
    assert (me["login"], me["role"], me["guest"]) == ("guest", "viewer", True)
    assert (await browser.get("/api/auth/me")).json() == me
    async with demo.sessions() as db:
        kind = await db.scalar(
            select(Tenant.kind).join(User, User.tenant_id == Tenant.id).where(User.login == "guest")
        )
    assert kind == TenantKind.DEMO


async def test_a_guest_stays_a_viewer_and_has_no_password_whatever_the_database_says(
    demo: Site,
) -> None:
    before = demo.browser()
    await before.post("/api/auth/guest")
    async with demo.sessions.begin() as db:
        await db.execute(
            update(User)
            .where(User.login == "guest")
            .values(role=Role.ADMIN, password_hash=hash_password(PASSWORD))
        )
    assert (await before.get("/api/auth/me")).json()["role"] == "viewer"
    assert (await demo.browser().post("/api/auth/guest")).json()["role"] == "viewer"
    for spelling in ("guest", "GUEST", " guest "):
        answer = await try_login(demo.browser(), spelling, PASSWORD)
        assert code(answer) == (401, "wrong_login")


async def test_a_disabled_guest_closes_the_guest_view(demo: Site) -> None:
    async with demo.sessions.begin() as db:
        await db.execute(
            update(User).where(User.login == "guest").values(disabled_at=demo.clock.now())
        )
    answer = await demo.browser().post("/api/auth/guest")
    assert code(answer) == (503, "guest_unavailable")


async def test_thirty_guests_an_hour_from_one_address(demo: Site) -> None:
    browser = demo.browser()
    statuses = [(await browser.post("/api/auth/guest")).status_code for _ in range(31)]
    assert statuses == [200] * 30 + [429]
    assert (await demo.browser("203.0.113.2").post("/api/auth/guest")).status_code == 200
    demo.clock.advance(60 * MINUTE)
    assert (await browser.post("/api/auth/guest")).status_code == 200


async def test_no_log_line_holds_a_login_a_password_or_a_token(
    demo: Site, capsys: pytest.CaptureFixture[str]
) -> None:
    configure_logging()
    user = await demo.add_user()
    browser = await demo.signed_in(user)
    secrets_ = [user.login, PASSWORD, browser.cookies[COOKIE], browser.headers["X-CSRF-Token"]]
    await browser.post("/api/auth/logout")
    for _ in range(6):
        await try_login(demo.browser("203.0.113.9"), user.login, "canary-password")
    await demo.browser().post("/api/auth/guest")
    output = capsys.readouterr().out
    events = {json.loads(line)["event"] for line in output.splitlines()}
    assert events >= {
        "signed_in",
        "signed_out",
        "wrong_login",
        "sign_in_throttled",
        "guest_signed_in",
    }
    for secret in [*secrets_, "canary-password", "203.0.113.9"]:
        assert secret not in output
