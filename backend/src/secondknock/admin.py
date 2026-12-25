"""Set up shops, users and the demo from the command line.

    python -m secondknock.admin ensure-demo
    python -m secondknock.admin create-shop --tenant acme --brand "Acme Shoes"
    python -m secondknock.admin create-user --tenant demo --login agent --role agent
    python -m secondknock.admin forget --tenant acme --awb AWB123

A server is for the demo or for one shop, because all of them would share TMS_API_KEY. Set
DEMO=false in the settings file before the first release of a shop's own server.

The password comes from standard input. An argument would stay in the shell's history and in
the list of running programs. All commands can be repeated.
"""

import argparse
import asyncio
import getpass
import sys
import uuid
from collections.abc import Sequence
from datetime import datetime

from pydantic import ValidationError
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from secondknock.api.access import GUEST_LOGIN
from secondknock.api.auth import (
    MAX_PASSWORD,
    hash_password,
    is_login,
    normal_login,
    password_fits,
)
from secondknock.clock import SystemClock
from secondknock.config import Settings
from secondknock.contracts import BrandPolicy, Language, WriteOp
from secondknock.conversation.forget import NotFinished, forget_parcel
from secondknock.db.engine import create_engine, session_factory
from secondknock.db.models import Brand, OptOutScope, Role, Session, Tenant, TenantKind, User
from secondknock.safety.logging import configure_logging

DEMO = "demo"
# As the courier's sandbox writes them, and each with rules of its own. Whoever tries the demo gets
# a parcel of the first one. A brand that is not here follows the rules of `BrandPolicy()`.
_DEMO_BRANDS = {
    "Wakefit": BrandPolicy(),
    "Mamaearth": BrandPolicy(tone="warm", max_reschedules=1),
    # A return is decided by a person, and nobody here answers in Tamil.
    "boAt": BrandPolicy(
        allowed_ops=frozenset(WriteOp) - {WriteOp.RTO},
        languages=frozenset(Language) - {Language.TA},
    ),
}
# What the first one was called until December 2026.
_OLD_DEMO_BRAND = "Demo Store"
_MIN_PASSWORD = 12
_MAX_NAME = 200
# Not a hash, so no password fits it.
_NO_PASSWORD = "!"  # noqa: S105
# Two runs at the same time must not both find nothing and both add it.
_LOCK = 7_325_001

type Sessions = async_sessionmaker[AsyncSession]


class AdminError(Exception):
    """The message is for the person at the keyboard."""


async def ensure_demo(sessions: Sessions) -> None:
    """Add what is missing. Whatever is there already stays as it is."""
    async with sessions.begin() as db:
        await db.execute(select(func.pg_advisory_xact_lock(_LOCK)))
        tenant = await db.scalar(
            select(Tenant).where(Tenant.kind == TenantKind.DEMO, Tenant.name == DEMO)
        )
        if tenant is None:
            # Every sandbox shipment has the same phone number, so an opt-out for the person
            # would silence every other visitor of the demo.
            tenant = Tenant(kind=TenantKind.DEMO, name=DEMO, opt_out_scope=OptOutScope.SHIPMENT)
            db.add(tenant)
            await db.flush()
        ours = await db.scalars(select(Brand).where(Brand.tenant_id == tenant.id))
        brands = {brand.name: brand for brand in ours}
        first = next(iter(_DEMO_BRANDS))
        if first not in brands and (old := brands.get(_OLD_DEMO_BRAND)):
            old.name = first
            brands[first] = old
        for name, policy in _DEMO_BRANDS.items():
            if name not in brands:
                db.add(_new_brand(tenant.id, name, policy))
        if not await db.scalar(select(User.id).where(User.login == GUEST_LOGIN)):
            db.add(
                User(
                    tenant_id=tenant.id,
                    login=GUEST_LOGIN,
                    password_hash=_NO_PASSWORD,
                    role=Role.VIEWER,
                )
            )


async def create_shop(sessions: Sessions, tenant_name: str, brand_name: str) -> str:
    """Add a shop with its first brand, or another brand to a shop. Return what happened."""
    names = (tenant_name, brand_name)
    if not all(name == name.strip() and 0 < len(name) <= _MAX_NAME for name in names):
        raise AdminError(f"Both names need 1 to {_MAX_NAME} characters, without spaces around.")
    async with sessions.begin() as db:
        await db.execute(select(func.pg_advisory_xact_lock(_LOCK)))
        others = await db.scalars(select(Tenant).where(Tenant.kind != TenantKind.EVALUATION))
        tenant = None
        for other in others:
            if other.kind != TenantKind.PILOT or other.name != tenant_name:
                raise AdminError(
                    f'This server already belongs to "{other.name}". A second one would write to '
                    "the same customers, because both use TMS_API_KEY."
                )
            tenant = other
        if tenant is None:
            # A STOP counts for the person, in every brand of the shop.
            tenant = Tenant(
                kind=TenantKind.PILOT, name=tenant_name, opt_out_scope=OptOutScope.PERSON
            )
            db.add(tenant)
            await db.flush()
        if await db.scalar(
            select(Brand.id).where(Brand.tenant_id == tenant.id, Brand.name == brand_name)
        ):
            return "Nothing to change."
        db.add(_new_brand(tenant.id, brand_name))
        return "Brand created."


def _new_brand(tenant_id: uuid.UUID, name: str, policy: BrandPolicy | None = None) -> Brand:
    policy = policy or BrandPolicy()
    return Brand(
        tenant_id=tenant_id,
        name=name,
        tone=policy.tone,
        allowed_ops=sorted(policy.allowed_ops),
        languages=sorted(policy.languages),
        max_reschedules=policy.max_reschedules,
        max_pincode_failures=policy.max_pincode_failures,
    )


async def create_user(
    sessions: Sessions, tenant_name: str, typed_login: str, role: Role, password: str, now: datetime
) -> str:
    """Add a user, or give an existing one this password and role. Return what happened."""
    login = normal_login(typed_login)
    if not is_login(login) or login == GUEST_LOGIN:
        raise AdminError("This login name is not possible. Use a-z, 0-9 and . _ @ -")
    if not _MIN_PASSWORD <= len(password) <= MAX_PASSWORD:
        raise AdminError(f"The password needs {_MIN_PASSWORD} to {MAX_PASSWORD} characters.")
    async with sessions.begin() as db:
        await db.execute(select(func.pg_advisory_xact_lock(_LOCK)))
        tenant = await _tenant_named(db, tenant_name)
        user = await db.scalar(select(User).where(User.login == login))
        if user is None:
            db.add(
                User(
                    tenant_id=tenant.id,
                    login=login,
                    password_hash=hash_password(password),
                    role=role,
                )
            )
            return "User created."
        if user.tenant_id != tenant.id:
            raise AdminError("Another tenant already uses this login name.")
        if user.disabled_at is not None:
            raise AdminError("This user is disabled. Nothing was changed.")
        if user.role == role and password_fits(user.password_hash, password):
            return "Nothing to change."
        user.role = role
        user.password_hash = hash_password(password)
        # Whoever knew the old password must not stay signed in.
        await db.execute(
            update(Session)
            .where(
                Session.tenant_id == tenant.id,
                Session.user_id == user.id,
                Session.revoked_at.is_(None),
            )
            .values(revoked_at=now)
        )
        return "User changed and signed out everywhere."


async def _tenant_named(db: AsyncSession, name: str) -> Tenant:
    query = select(Tenant).where(Tenant.name == name, Tenant.kind != TenantKind.EVALUATION)
    tenants = (await db.scalars(query)).all()
    if len(tenants) != 1:
        raise AdminError(f"{len(tenants)} tenants have this name. It must be exactly one.")
    return tenants[0]


async def forget(sessions: Sessions, tenant_name: str, awb: str, now: datetime) -> str:
    """A customer has asked us to delete what we know about them. Return what happened."""
    async with sessions() as db:
        tenant = await _tenant_named(db, tenant_name)
    try:
        count = await forget_parcel(sessions, tenant.id, awb, now)
    except NotFinished:
        raise AdminError(
            "The courier has not confirmed a change of this parcel yet. Nothing was deleted. "
            "Try again in some minutes."
        ) from None
    if count is None:
        raise AdminError("This tenant has no parcel with this number.")
    return f"Deleted: the name, the address and every text. Conversations: {count}."


def _read_password() -> str:
    if sys.stdin.isatty():
        return getpass.getpass()
    return sys.stdin.readline().rstrip("\r\n")


def _arguments(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="python -m secondknock.admin")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("ensure-demo", help="make the demo tenant, its brand and its guest")
    shop = commands.add_parser("create-shop", help="make a shop and its brand")
    shop.add_argument("--tenant", required=True, help="the shop's name for create-user")
    shop.add_argument("--brand", required=True, help="exactly as the courier writes it")
    user = commands.add_parser("create-user", help="the password is read from standard input")
    user.add_argument("--tenant", required=True)
    user.add_argument("--login", required=True)
    user.add_argument("--role", required=True, type=Role, choices=list(Role))
    parcel = commands.add_parser("forget", help="delete what a customer told us, for good")
    parcel.add_argument("--tenant", required=True)
    parcel.add_argument("--awb", required=True, help="the parcel's number at the courier")
    return parser.parse_args(argv)


async def _run(arguments: argparse.Namespace, settings: Settings) -> str:
    engine = create_engine(settings.database_url.get_secret_value())
    try:
        sessions = session_factory(engine)
        if arguments.command == "ensure-demo":
            await ensure_demo(sessions)
            return "The demo is ready."
        if arguments.command == "create-shop":
            return await create_shop(sessions, arguments.tenant, arguments.brand)
        if arguments.command == "forget":
            return await forget(sessions, arguments.tenant, arguments.awb, SystemClock().now())
        return await create_user(
            sessions,
            arguments.tenant,
            arguments.login,
            arguments.role,
            _read_password(),
            SystemClock().now(),
        )
    finally:
        await engine.dispose()


def main(argv: Sequence[str] | None = None) -> None:
    arguments = _arguments(argv)
    # An unexpected error then shows its type and place, never a value.
    configure_logging()
    try:
        settings = Settings()
    except ValidationError as error:
        names = sorted({str(problem["loc"][0]).upper() for problem in error.errors()})
        raise SystemExit(f"Missing or invalid settings: {', '.join(names)}") from None
    try:
        print(asyncio.run(_run(arguments, settings)))
    except AdminError as error:
        raise SystemExit(str(error)) from None


if __name__ == "__main__":
    main()
