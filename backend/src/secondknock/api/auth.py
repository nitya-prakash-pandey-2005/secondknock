"""Sign in, look around as a guest, sign out.

A wrong login name and a wrong password look the same from outside: same answer, same work.
"""

import asyncio
import logging
import re
import secrets
from collections.abc import AsyncIterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from datetime import datetime
from enum import StrEnum
from typing import Annotated

from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from fastapi import APIRouter, Depends, FastAPI, Request, Response
from pydantic import BaseModel, ConfigDict, Field, SecretStr
from sqlalchemy import select, update

from secondknock.api.access import (
    COOKIE,
    GUEST_LOGIN,
    SESSION_LIFE,
    RouteClock,
    SignedIn,
    csrf_token,
    new_session,
    require,
    same_site_only,
    token_hash,
)
from secondknock.api.errors import ApiError
from secondknock.db.models import Role, Session, Tenant, TenantKind, User
from secondknock.safety.throttle import Throttle, visitor_key

MAX_PASSWORD = 128
# Only these letters, so that Python and Postgres always agree on what lower case is.
_LOGIN = re.compile(r"[a-z0-9._@-]{1,64}")

# The second choice of RFC 9106: 64 MB for each check. Two at once fit in the 512 MB of the
# API's container. The others wait in line.
_HASHER = PasswordHasher(
    time_cost=3, memory_cost=65536, parallelism=4, hash_len=32, salt_len=16, type=Type.ID
)
_CHECKS_AT_ONCE = 2

_log = logging.getLogger(__name__)


class AuthEvent(StrEnum):
    SIGNED_IN = "signed_in"
    GUEST_SIGNED_IN = "guest_signed_in"
    SIGNED_OUT = "signed_out"
    WRONG_LOGIN = "wrong_login"
    THROTTLED = "sign_in_throttled"


class Credentials(BaseModel):
    model_config = ConfigDict(extra="forbid")

    login: str = Field(max_length=100)
    password: SecretStr = Field(max_length=MAX_PASSWORD)


class Me(BaseModel):
    login: str
    role: Role
    guest: bool
    csrf_token: str


class _Door:
    """What signing in needs for as long as the app runs."""

    def __init__(self, pool: ThreadPoolExecutor) -> None:
        self._pool = pool
        self._by_address = Throttle(20, 15 * 60)
        # Not per login alone: then anybody could lock everyone out of the public demo login.
        self._by_login_there = Throttle(5, 15 * 60)
        # Against guessing one password from many addresses.
        self._by_login = Throttle(200, 15 * 60)
        self.guests = Throttle(30, 60 * 60)
        # Checked when there is no such user, so that the answer takes as long as a real one.
        self._nobody = hash_password(secrets.token_urlsafe(32))

    def take_try(self, address: str, login: str, now: datetime) -> int:
        """Count a try before checking it, or many at the same moment would all get through."""
        taken: list[tuple[Throttle, str]] = []
        for throttle, key in self._counts(address, login):
            wait = throttle.take(key, now)
            if wait:
                for earlier, its_key in taken:
                    earlier.give_back(its_key, now)
                return wait
            taken.append((throttle, key))
        return 0

    def give_back_try(self, address: str, login: str, taken_at: datetime) -> None:
        """Only failures count."""
        for throttle, key in self._counts(address, login):
            throttle.give_back(key, taken_at)

    def _counts(self, address: str, login: str) -> tuple[tuple[Throttle, str], ...]:
        # No address contains a space, so two different pairs never share a key.
        return (
            (self._by_address, address),
            (self._by_login_there, f"{address} {login}"),
            (self._by_login, login),
        )

    async def fits(self, user: User | None, password: str) -> bool:
        """Check a password in a thread: it takes long on purpose and would block every request."""
        stored = user.password_hash if user else self._nobody
        loop = asyncio.get_running_loop()
        right = await loop.run_in_executor(self._pool, password_fits, stored, password)
        return right and user is not None


@asynccontextmanager
async def _open_door(app: FastAPI) -> AsyncIterator[None]:
    with ThreadPoolExecutor(_CHECKS_AT_ONCE, thread_name_prefix="password") as pool:
        app.state.door = _Door(pool)
        yield


router = APIRouter(prefix="/api/auth", lifespan=_open_door)


@router.post("/login", dependencies=[Depends(same_site_only)])
async def login(body: Credentials, request: Request, response: Response, clock: RouteClock) -> Me:
    door: _Door = request.app.state.door
    now = clock.now()
    address, name = _visitor(request), normal_login(body.login)
    _refuse_if_too_many(door.take_try(address, name, now))
    try:
        user = await _find_user(request, name)
        fits = await door.fits(user, body.password.get_secret_value())
    except Exception:
        # Our own failure, not the visitor's.
        door.give_back_try(address, name, now)
        raise
    if user is None or not fits:
        _log.info(AuthEvent.WRONG_LOGIN)
        raise _wrong_login()
    door.give_back_try(address, name, now)
    return await _sign_in(request, response, user, now, AuthEvent.SIGNED_IN)


@router.post("/guest", dependencies=[Depends(same_site_only)])
async def guest(request: Request, response: Response, clock: RouteClock) -> Me:
    door: _Door = request.app.state.door
    now = clock.now()
    _refuse_if_too_many(door.guests.take(_visitor(request), now))
    async with request.app.state.sessions() as db:
        user = await db.scalar(
            select(User)
            .join(Tenant, Tenant.id == User.tenant_id)
            .where(
                User.login == GUEST_LOGIN,
                User.disabled_at.is_(None),
                Tenant.kind == TenantKind.DEMO,
            )
        )
    if user is None:
        raise ApiError(503, "guest_unavailable", "The guest view is not available now.")
    return await _sign_in(request, response, user, now, AuthEvent.GUEST_SIGNED_IN)


@router.get("/me")
async def me(request: Request, who: Annotated[SignedIn, Depends(require(Role.VIEWER))]) -> Me:
    async with request.app.state.sessions() as db:
        name = await db.scalar(
            select(User.login).where(User.tenant_id == who.tenant_id, User.id == who.user_id)
        )
    return _me(request, name, who.role, request.cookies[COOKIE])


@router.post("/logout", status_code=204)
async def logout(
    request: Request,
    response: Response,
    clock: RouteClock,
    who: Annotated[SignedIn, Depends(require(Role.VIEWER))],
) -> None:
    async with request.app.state.sessions.begin() as db:
        await db.execute(
            update(Session)
            .where(
                Session.tenant_id == who.tenant_id,
                Session.token_hash == token_hash(request.cookies[COOKIE]),
            )
            .values(revoked_at=clock.now())
        )
    response.delete_cookie(COOKIE, path="/", secure=True, httponly=True, samesite="lax")
    _log.info(AuthEvent.SIGNED_OUT, extra={"tenant_id": who.tenant_id, "user_id": who.user_id})


def normal_login(typed: str) -> str:
    return typed.strip().lower()


def is_login(name: str) -> bool:
    return _LOGIN.fullmatch(name) is not None


def hash_password(password: str) -> str:
    return _HASHER.hash(password)


def password_fits(stored: str, password: str) -> bool:
    try:
        return _HASHER.verify(stored, password)
    except (VerifyMismatchError, InvalidHashError, UnicodeEncodeError):
        # JSON can hold half a letter, which has no bytes and so fits no password.
        return False


def _visitor(request: Request) -> str:
    return visitor_key(request.client.host if request.client else None)


def _refuse_if_too_many(wait: int) -> None:
    if wait:
        _log.info(AuthEvent.THROTTLED)
        headers = {"Retry-After": str(wait)}
        raise ApiError(429, "slow_down", "Too many tries. Please wait.", headers=headers)


async def _find_user(request: Request, name: str) -> User | None:
    """The user who may sign in with a password. The guest never may."""
    if not is_login(name) or name == GUEST_LOGIN:
        return None
    async with request.app.state.sessions() as db:
        user: User | None = await db.scalar(
            select(User).where(User.login == name, User.disabled_at.is_(None))
        )
    return user


def _wrong_login() -> ApiError:
    return ApiError(401, "wrong_login", "The login or the password is wrong.")


async def _sign_in(
    request: Request, response: Response, user: User, now: datetime, event: AuthEvent
) -> Me:
    async with request.app.state.sessions.begin() as db:
        # A check may wait in line. If the password was changed meanwhile, everybody was signed
        # out, and the old one must not open a new session. The lock makes the two take turns.
        same = select(User.id).where(
            User.tenant_id == user.tenant_id,
            User.id == user.id,
            User.password_hash == user.password_hash,
            User.disabled_at.is_(None),
        )
        if await db.scalar(same.with_for_update(read=True)) is None:
            raise _wrong_login()
        token = new_session(db, user, now)
    response.set_cookie(
        COOKIE,
        token,
        max_age=int(SESSION_LIFE.total_seconds()),
        path="/",
        secure=True,
        httponly=True,
        samesite="lax",
    )
    _log.info(event, extra={"tenant_id": user.tenant_id, "user_id": user.id})
    role = Role.VIEWER if event is AuthEvent.GUEST_SIGNED_IN else Role(user.role)
    return _me(request, user.login, role, token)


def _me(request: Request, name: str, role: Role, token: str) -> Me:
    proof = csrf_token(request.app.state.settings.secret_key, token)
    return Me(login=name, role=role, guest=name == GUEST_LOGIN, csrf_token=proof)
