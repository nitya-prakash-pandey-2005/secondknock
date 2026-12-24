"""A session on real routes: when it ends, whom it belongs to and what its role allows."""

from collections.abc import AsyncIterator
from typing import Annotated

import httpx
import pytest
from fastapi import Depends
from pydantic import SecretStr
from sqlalchemy import func, select, update

from integration.signing_in import PASSWORD, Site, open_site, sign_in
from secondknock.admin import ensure_demo
from secondknock.api.access import SignedIn, require
from secondknock.db.models import Role, Session, User

COOKIE = "__Host-secondknock"
CSRF = "X-CSRF-Token"
MINUTE = 60
HOUR = 60 * MINUTE


@pytest.fixture
async def site(database_url: str) -> AsyncIterator[Site]:
    """The real app, plus one route for each role that says who the app thinks is calling."""
    async with open_site(database_url) as site:
        for role in Role:

            async def probe(who: Annotated[SignedIn, Depends(require(role))]) -> SignedIn:
                return who

            site.app.add_api_route(
                f"/probe/{role}", probe, methods=["GET", "POST", "PUT", "PATCH", "DELETE"]
            )
        yield site


def code(answer: httpx.Response) -> tuple[int, str]:
    return answer.status_code, answer.json()["error"]["code"]


async def status(browser: httpx.AsyncClient) -> int:
    return (await browser.get("/api/auth/me")).status_code


@pytest.mark.parametrize("cookie", [None, "", "x" * 43, "é" * 43, "a" * 5000])
async def test_without_a_real_session_nothing_opens(site: Site, cookie: str | None) -> None:
    headers = [] if cookie is None else [(b"Cookie", f"{COOKIE}={cookie}".encode())]
    for method, path in [
        ("GET", "/api/auth/me"),
        ("POST", "/api/auth/logout"),
        ("GET", "/probe/viewer"),
        ("DELETE", "/probe/admin"),
    ]:
        answer = await site.browser().request(method, path, headers=headers)
        assert code(answer) == (401, "not_signed_in")


@pytest.mark.parametrize("has", list(Role))
@pytest.mark.parametrize("needs", list(Role))
async def test_a_role_opens_its_own_routes_and_the_lower_ones(
    site: Site, has: Role, needs: Role
) -> None:
    allowed = {
        (Role.VIEWER, Role.VIEWER),
        (Role.AGENT, Role.VIEWER),
        (Role.AGENT, Role.AGENT),
        (Role.ADMIN, Role.VIEWER),
        (Role.ADMIN, Role.AGENT),
        (Role.ADMIN, Role.ADMIN),
    }
    user = await site.add_user(has)
    browser = await site.signed_in(user)
    for method in ("GET", "POST"):
        answer = await browser.request(method, f"/probe/{needs}")
        if (has, needs) in allowed:
            assert answer.status_code == 200
            assert answer.json() == {
                "user_id": str(user.id),
                "tenant_id": str(user.tenant_id),
                "role": has,
                "guest": False,
            }
        else:
            assert code(answer) == (403, "not_allowed")


async def test_a_new_role_counts_on_the_next_request(site: Site) -> None:
    user = await site.add_user(Role.ADMIN)
    browser = await site.signed_in(user)
    async with site.sessions.begin() as db:
        await db.execute(update(User).where(User.id == user.id).values(role=Role.VIEWER))
    assert code(await browser.get("/probe/admin")) == (403, "not_allowed")


async def test_each_cookie_belongs_to_its_own_tenant(site: Site) -> None:
    ours, theirs = await site.add_user(), await site.add_user()
    assert ours.tenant_id != theirs.tenant_id
    browser, other = await site.signed_in(ours), await site.signed_in(theirs)
    # Whatever the request says about a tenant changes nothing.
    answer = await browser.get(
        f"/probe/viewer?tenant_id={theirs.tenant_id}",
        headers={"X-Tenant-ID": str(theirs.tenant_id)},
    )
    assert answer.json()["tenant_id"] == str(ours.tenant_id)
    # Their cookie with our CSRF token reads as them and changes nothing for them.
    browser.cookies.clear()
    browser.cookies.set(COOKIE, other.cookies[COOKIE], domain="api.test")
    assert (await browser.get("/probe/viewer")).json()["tenant_id"] == str(theirs.tenant_id)
    assert code(await browser.post("/probe/viewer")) == (403, "csrf")


@pytest.mark.parametrize("method", ["POST", "PUT", "PATCH", "DELETE"])
async def test_every_change_needs_the_csrf_token_of_this_session(site: Site, method: str) -> None:
    user = await site.add_user()
    browser, same_user = await site.signed_in(user), await site.signed_in(user)
    own = browser.headers.pop(CSRF)
    wrong = {
        "missing": None,
        "empty": "",
        "of another session": same_user.headers[CSRF],
        "the cookie itself": browser.cookies[COOKIE],
        "cut": own[:-1],
        "longer": own + "0",
        "not ascii": "é" * 64,
    }
    for name, token in wrong.items():
        headers = [] if token is None else [(CSRF.encode(), token.encode())]
        answer = await browser.request(method, "/probe/viewer", headers=headers)
        assert code(answer) == (403, "csrf"), name
    answer = await browser.request(method, "/probe/viewer", headers={CSRF: own})
    assert answer.status_code == 200


async def test_reading_needs_no_csrf_token(site: Site) -> None:
    browser = await site.signed_in(await site.add_user())
    del browser.headers[CSRF]
    assert (await browser.get("/probe/viewer")).status_code == 200


async def test_another_secret_makes_other_csrf_tokens(site: Site) -> None:
    browser = await site.signed_in(await site.add_user())
    site.app.state.settings.secret_key = SecretStr("other" * 8)
    assert code(await browser.post("/probe/viewer")) == (403, "csrf")


async def test_a_session_ends_after_two_quiet_hours(site: Site) -> None:
    browser = await site.signed_in(await site.add_user())
    site.clock.advance(2 * HOUR - 1)
    assert await status(browser) == 200
    # That use started the two hours again.
    site.clock.advance(2 * HOUR - 1)
    assert await status(browser) == 200
    site.clock.advance(2 * HOUR)
    assert await status(browser) == 401


async def test_a_busy_session_still_ends_after_twelve_hours(site: Site) -> None:
    browser = await site.signed_in(await site.add_user())
    for _ in range(11):
        site.clock.advance(HOUR)
        assert await status(browser) == 200
    site.clock.advance(HOUR - 1)
    assert await status(browser) == 200
    site.clock.advance(1)
    assert await status(browser) == 401


async def test_use_is_saved_once_a_minute_at_most(site: Site) -> None:
    user = await site.add_user()
    browser = await site.signed_in(user)
    start = site.clock.now()

    async def last_seen_after() -> float:
        async with site.sessions() as db:
            seen = await db.scalar(select(Session.last_seen_at).where(Session.user_id == user.id))
        assert seen
        return (seen - start).total_seconds()

    site.clock.advance(59)
    await browser.get("/api/auth/me")
    assert await last_seen_after() == 0
    site.clock.advance(1)
    await browser.get("/api/auth/me")
    assert await last_seen_after() == 60


async def test_a_disabled_user_is_out_at_once(site: Site) -> None:
    user = await site.add_user()
    browser = await site.signed_in(user)
    async with site.sessions.begin() as db:
        await db.execute(
            update(User).where(User.id == user.id).values(disabled_at=site.clock.now())
        )
    assert code(await browser.get("/probe/viewer")) == (401, "not_signed_in")
    assert code(await browser.post("/probe/viewer")) == (401, "not_signed_in")


async def test_signing_out_ends_this_session_only(site: Site) -> None:
    user = await site.add_user()
    phone, laptop = await site.signed_in(user), await site.signed_in(user)
    stolen = phone.cookies[COOKIE]
    answer = await phone.post("/api/auth/logout")
    assert (answer.status_code, answer.content) == (204, b"")
    # A browser ignores a change to a __Host- cookie without Secure and Path=/.
    removed = answer.headers["Set-Cookie"].lower()
    assert all(part in removed for part in ("max-age=0", "secure", "path=/", "httponly"))
    assert COOKIE not in phone.cookies
    thief = site.browser()
    thief.cookies.set(COOKIE, stolen, domain="api.test")
    assert await status(thief) == 401
    assert await status(laptop) == 200


async def test_signing_out_needs_the_csrf_token(site: Site) -> None:
    browser = await site.signed_in(await site.add_user())
    token = browser.headers.pop(CSRF)
    assert code(await browser.post("/api/auth/logout")) == (403, "csrf")
    assert await status(browser) == 200
    browser.headers[CSRF] = token
    assert (await browser.post("/api/auth/logout")).status_code == 204


async def test_a_guest_reads_and_never_acts(site: Site) -> None:
    await ensure_demo(site.sessions)
    browser = site.browser()
    me = (await browser.post("/api/auth/guest")).json()
    browser.headers[CSRF] = me["csrf_token"]
    seen = (await browser.get("/probe/viewer")).json()
    assert (seen["role"], seen["guest"]) == ("viewer", True)
    assert code(await browser.post("/probe/agent")) == (403, "not_allowed")
    assert (await browser.post("/api/auth/logout")).status_code == 204


async def test_signing_in_again_leaves_the_first_session_alone(site: Site) -> None:
    user = await site.add_user()
    first = await site.signed_in(user)
    await sign_in(site.browser(), user.login, PASSWORD)
    assert await status(first) == 200
    async with site.sessions() as db:
        count = await db.scalar(select(func.count()).where(Session.user_id == user.id))
    assert count == 2
