"""The command line: safe to repeat, and careful with passwords."""

import asyncio
import os
import subprocess
import sys
import uuid
from collections.abc import AsyncIterator, Callable
from contextlib import AbstractContextManager

import pytest
from sqlalchemy import func, select, update

from integration.signing_in import PASSWORD, Site, open_site, sign_in
from integration.support import new_login
from secondknock.admin import AdminError, create_shop, create_user, ensure_demo
from secondknock.contracts import Language, WriteOp
from secondknock.db.engine import create_engine, session_factory
from secondknock.db.models import Brand, OptOutScope, Role, Session, Tenant, TenantKind, User

NEW_PASSWORD = "another long password"


@pytest.fixture
async def site(database_url: str) -> AsyncIterator[Site]:
    async with open_site(database_url) as site:
        await ensure_demo(site.sessions)
        yield site


async def create(
    site: Site,
    login: str,
    *,
    role: Role = Role.AGENT,
    password: str = PASSWORD,
    tenant: str = "demo",
) -> str:
    return await create_user(site.sessions, tenant, login, role, password, site.clock.now())


def test_repeating_ensure_demo_even_at_once_makes_one_demo(
    empty_database: Callable[[], AbstractContextManager[str]],
    migrate: Callable[[str, str], None],
) -> None:
    async def run(url: str) -> tuple[Tenant, list[Brand], User]:
        engine = create_engine(url)
        sessions = session_factory(engine)
        await asyncio.gather(*(ensure_demo(sessions) for _ in range(4)))
        await ensure_demo(sessions)
        async with sessions() as db:
            tenant = (await db.scalars(select(Tenant))).one()
            brands = list(await db.scalars(select(Brand).order_by(Brand.name.collate("C"))))
            guest = (await db.scalars(select(User))).one()
        await engine.dispose()
        return tenant, brands, guest

    with empty_database() as url:
        migrate(url, "head")
        tenant, brands, guest = asyncio.run(run(url))
    assert (tenant.kind, tenant.name) == (TenantKind.DEMO, "demo")
    assert tenant.opt_out_scope == OptOutScope.SHIPMENT
    assert {guest.tenant_id, *(brand.tenant_id for brand in brands)} == {tenant.id}
    # Each with rules of its own, so that the page Settings has something to compare.
    assert [brand.name for brand in brands] == ["Mamaearth", "Wakefit", "boAt"]
    assert set(brands[1].allowed_ops) == set(WriteOp)
    assert set(brands[1].languages) == set(Language)
    assert (brands[1].max_reschedules, brands[1].max_pincode_failures) == (2, 3)
    assert (brands[0].tone, brands[0].max_reschedules) == ("warm", 1)
    assert set(WriteOp) - set(brands[2].allowed_ops) == {WriteOp.RTO}
    assert set(Language) - set(brands[2].languages) == {Language.TA}
    assert (guest.login, guest.role) == ("guest", "viewer")


async def test_ensure_demo_keeps_what_an_admin_changed(site: Site) -> None:
    async with site.sessions.begin() as db:
        demo = select(Tenant.id).where(Tenant.kind == TenantKind.DEMO).scalar_subquery()
        first = select(Brand).where(Brand.tenant_id == demo, Brand.name == "Wakefit")
        brand = (await db.scalars(first)).one()
        brand.max_reschedules = 7
        # So it was called on the servers that ran before December's last release.
        brand.name = "Demo Store"
    await ensure_demo(site.sessions)
    async with site.sessions() as db:
        after = await db.get_one(Brand, brand.id)
        names = await db.scalars(select(Brand.name).where(Brand.tenant_id == demo))
        assert sorted(names) == ["Mamaearth", "Wakefit", "boAt"]
    assert (after.name, after.max_reschedules) == ("Wakefit", 7)


def test_a_server_belongs_to_one_shop(
    empty_database: Callable[[], AbstractContextManager[str]],
    migrate: Callable[[str, str], None],
) -> None:
    async def run(url: str) -> tuple[list[str], Tenant, list[Brand]]:
        engine = create_engine(url)
        sessions = session_factory(engine)
        said = [
            await create_shop(sessions, "acme", brand)
            for brand in ("Acme Shoes", "Acme Shoes", "Acme Bags")
        ]
        # An evaluator's tenant is nobody's shop, so it is not in the way.
        async with sessions.begin() as db:
            db.add(Tenant(kind=TenantKind.EVALUATION, opt_out_scope=OptOutScope.SHIPMENT))
        said.append(await create_shop(sessions, "acme", "Acme Hats"))
        with pytest.raises(AdminError, match='belongs to "acme"'):
            await create_shop(sessions, "other", "Other")
        async with sessions() as db:
            shop = (await db.scalars(select(Tenant).where(Tenant.kind == TenantKind.PILOT))).one()
            brands = list(await db.scalars(select(Brand).order_by(Brand.name)))
        await engine.dispose()
        return said, shop, brands

    with empty_database() as url:
        migrate(url, "head")
        said, shop, brands = asyncio.run(run(url))
    assert said == ["Brand created.", "Nothing to change.", "Brand created.", "Brand created."]
    # A real person who says STOP means every parcel.
    assert (shop.name, shop.opt_out_scope) == ("acme", OptOutScope.PERSON)
    assert [brand.name for brand in brands] == ["Acme Bags", "Acme Hats", "Acme Shoes"]
    assert {brand.tenant_id for brand in brands} == {shop.id}


async def test_no_shop_beside_the_demo(site: Site) -> None:
    with pytest.raises(AdminError, match='belongs to "demo"'):
        await create_shop(site.sessions, "demo", "Shop")


@pytest.mark.parametrize("name", ["", " ", " acme", "a" * 201])
async def test_impossible_shop_names(site: Site, name: str) -> None:
    for names in ((name, "Brand"), ("shop", name)):
        with pytest.raises(AdminError, match="1 to 200"):
            await create_shop(site.sessions, *names)


async def test_a_new_user_can_sign_in(site: Site) -> None:
    login = new_login()
    assert await create(site, f" {login.upper()} ") == "User created."
    me = await sign_in(site.browser(), login)
    assert (me["login"], me["role"]) == (login, "agent")
    async with site.sessions() as db:
        stored = await db.scalar(select(User.password_hash).where(User.login == login))
    assert stored
    assert stored.startswith("$argon2id$")
    assert PASSWORD not in stored


async def test_the_same_command_again_changes_nothing(site: Site) -> None:
    login = new_login()
    await create(site, login)
    browser = site.browser()
    await sign_in(browser, login)
    assert await create(site, login) == "Nothing to change."
    assert (await browser.get("/api/auth/me")).status_code == 200
    async with site.sessions() as db:
        assert await db.scalar(select(func.count()).where(User.login == login)) == 1


@pytest.mark.parametrize(
    ("role", "password"), [(Role.AGENT, NEW_PASSWORD), (Role.VIEWER, PASSWORD)]
)
async def test_a_new_password_or_role_signs_the_user_out(
    site: Site, role: Role, password: str
) -> None:
    login, bystander = new_login(), await site.add_user()
    other = await site.signed_in(bystander)
    await create(site, login)
    browser = site.browser()
    await sign_in(browser, login)
    await create(site, login, role=role, password=password)
    assert (await browser.get("/api/auth/me")).status_code == 401
    assert (await sign_in(site.browser(), login, password))["role"] == role
    assert (await other.get("/api/auth/me")).status_code == 200


async def test_a_login_of_another_tenant_is_never_taken_over(site: Site) -> None:
    theirs = await site.add_user(Role.ADMIN)
    with pytest.raises(AdminError, match="Another tenant"):
        await create(site, theirs.login, password=NEW_PASSWORD)
    assert (await sign_in(site.browser(), theirs.login))["role"] == "admin"


async def test_a_disabled_user_stays_disabled(site: Site) -> None:
    login = new_login()
    await create(site, login)
    async with site.sessions.begin() as db:
        await db.execute(
            update(User).where(User.login == login).values(disabled_at=site.clock.now())
        )
    with pytest.raises(AdminError, match="disabled"):
        await create(site, login, password=NEW_PASSWORD)
    answer = await site.browser().post(
        "/api/auth/login", json={"login": login, "password": NEW_PASSWORD}
    )
    assert answer.status_code == 401


@pytest.mark.parametrize("login", ["guest", " GUEST ", "", "two words", "प्रिया", "a" * 65])
async def test_impossible_login_names(site: Site, login: str) -> None:
    with pytest.raises(AdminError, match="login name"):
        await create(site, login)


@pytest.mark.parametrize("password", ["", "short", "x" * 129])
async def test_passwords_too_short_or_too_long(site: Site, password: str) -> None:
    with pytest.raises(AdminError, match="12 to 128") as problem:
        await create(site, new_login(), password=password)
    assert not password or password not in str(problem.value)


async def test_the_tenant_must_exist_once_and_not_be_an_evaluation(site: Site) -> None:
    name = uuid.uuid4().hex

    async def add(kind: TenantKind) -> None:
        async with site.sessions.begin() as db:
            db.add(Tenant(kind=kind, name=name, opt_out_scope=OptOutScope.SHIPMENT))

    await add(TenantKind.EVALUATION)
    with pytest.raises(AdminError, match="0 tenants"):
        await create(site, new_login(), tenant=name)
    await add(TenantKind.PILOT)
    assert await create(site, new_login(), tenant=name) == "User created."
    await add(TenantKind.PILOT)
    with pytest.raises(AdminError, match="2 tenants"):
        await create(site, new_login(), tenant=name)


def run(database_url: str, *arguments: str, stdin: str = "") -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "secondknock.admin", *arguments],
        env={
            "PATH": os.environ["PATH"],
            "DATABASE_URL": database_url,
            "SECRET_KEY": "k" * 32,
            "TMS_BASE_URL": "http://tms.test",
        },
        input=stdin,
        capture_output=True,
        text=True,
        timeout=30,
    )


async def test_the_real_commands(site: Site, database_url: str) -> None:
    login = new_login()
    for _ in range(2):
        done = await asyncio.to_thread(run, database_url, "ensure-demo")
        assert (done.returncode, done.stdout, done.stderr) == (0, "The demo is ready.\n", "")
    command = ("create-user", "--tenant", "demo", "--login", login, "--role", "agent")
    # Windows ends a line with \r\n, and neither character belongs to the password.
    done = await asyncio.to_thread(run, database_url, *command, stdin=PASSWORD + "\r\n")
    assert (done.returncode, done.stdout, done.stderr) == (0, "User created.\n", "")
    await sign_in(site.browser(), login)

    done = await asyncio.to_thread(run, database_url, *command, stdin="canary\n")
    assert done.returncode == 1
    assert done.stderr == "The password needs 12 to 128 characters.\n"
    done = await asyncio.to_thread(run, database_url, *command, "--password", PASSWORD)
    assert done.returncode == 2


async def test_a_failing_command_prints_no_password(site: Site) -> None:
    nowhere = "postgresql+asyncpg://app:canary-db@127.0.0.1:1/none"
    command = ("create-user", "--tenant", "demo", "--login", "x", "--role", "agent")
    done = await asyncio.to_thread(run, nowhere, *command, stdin="canary-password\n")
    assert done.returncode != 0
    assert "canary" not in done.stdout + done.stderr
    assert "ConnectionRefusedError" in done.stdout


async def test_revoked_sessions_keep_the_time_they_ended(site: Site) -> None:
    login = new_login()
    await create(site, login)
    browser = site.browser()
    await sign_in(browser, login)
    await browser.post("/api/auth/logout")
    ended = site.clock.now()
    site.clock.advance(60)
    await create(site, login, password=NEW_PASSWORD)
    async with site.sessions() as db:
        user = select(User.id).where(User.login == login).scalar_subquery()
        assert await db.scalar(select(Session.revoked_at).where(Session.user_id == user)) == ended
