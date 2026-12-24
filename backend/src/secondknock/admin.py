"""Set up users and the demo from the command line.

    python -m secondknock.admin ensure-demo
    python -m secondknock.admin create-user --tenant demo --login agent --role agent

The password comes from standard input. An argument would stay in the shell's history and in
the list of running programs. Both commands can be repeated.
"""

import argparse
import asyncio
import getpass
import sys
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
from secondknock.contracts import BrandPolicy
from secondknock.db.engine import create_engine, session_factory
from secondknock.db.models import Brand, OptOutScope, Role, Session, Tenant, TenantKind, User
from secondknock.safety.logging import configure_logging

DEMO = "demo"
_DEMO_BRAND = "Demo Store"
_MIN_PASSWORD = 12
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
        if not await db.scalar(select(Brand.id).where(Brand.tenant_id == tenant.id).limit(1)):
            policy = BrandPolicy()
            db.add(
                Brand(
                    tenant_id=tenant.id,
                    name=_DEMO_BRAND,
                    tone=policy.tone,
                    allowed_ops=sorted(policy.allowed_ops),
                    languages=sorted(policy.languages),
                    max_reschedules=policy.max_reschedules,
                    max_pincode_failures=policy.max_pincode_failures,
                )
            )
        if not await db.scalar(select(User.id).where(User.login == GUEST_LOGIN)):
            db.add(
                User(
                    tenant_id=tenant.id,
                    login=GUEST_LOGIN,
                    password_hash=_NO_PASSWORD,
                    role=Role.VIEWER,
                )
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
        tenants = (
            await db.scalars(
                select(Tenant).where(
                    Tenant.name == tenant_name, Tenant.kind != TenantKind.EVALUATION
                )
            )
        ).all()
        if len(tenants) != 1:
            raise AdminError(f"{len(tenants)} tenants have this name. It must be exactly one.")
        tenant = tenants[0]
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


def _read_password() -> str:
    if sys.stdin.isatty():
        return getpass.getpass()
    return sys.stdin.readline().rstrip("\r\n")


def _arguments(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="python -m secondknock.admin")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("ensure-demo", help="make the demo tenant, its brand and its guest")
    user = commands.add_parser("create-user", help="the password is read from standard input")
    user.add_argument("--tenant", required=True)
    user.add_argument("--login", required=True)
    user.add_argument("--role", required=True, type=Role, choices=list(Role))
    return parser.parse_args(argv)


async def _run(arguments: argparse.Namespace, settings: Settings) -> str:
    engine = create_engine(settings.database_url.get_secret_value())
    try:
        sessions = session_factory(engine)
        if arguments.command == "ensure-demo":
            await ensure_demo(sessions)
            return "The demo is ready."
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
