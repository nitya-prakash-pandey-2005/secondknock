"""Who is calling, and may they do this?

A route says who may use it with `Depends(require(Role.AGENT))`. The answer comes from the
database on every request, so a disabled user or a revoked session stops working at once.
"""

import hashlib
import hmac
import secrets
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Annotated

from fastapi import Depends, FastAPI, Request
from fastapi.dependencies.models import Dependant
from fastapi.routing import iter_route_contexts
from pydantic import SecretStr
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from secondknock.api.errors import ApiError
from secondknock.clock import Clock, SystemClock
from secondknock.db.models import Role, Session, User

# The browser accepts a cookie with this prefix only from this exact site, over HTTPS.
COOKIE = "__Host-secondknock"
CSRF_HEADER = "X-CSRF-Token"
SESSION_LIFE = timedelta(hours=12)
IDLE_LIFE = timedelta(hours=2)
# Saving every use would write to the database on every request.
_SAVE_USE_EVERY = timedelta(minutes=1)

# Everyone who presses "look around" shares this user. It never gets more than viewer.
GUEST_LOGIN = "guest"

_LOWEST_FIRST = (Role.VIEWER, Role.AGENT, Role.ADMIN)
_READING = frozenset({"GET", "HEAD", "OPTIONS"})


@dataclass(frozen=True, slots=True)
class SignedIn:
    user_id: uuid.UUID
    tenant_id: uuid.UUID
    role: Role
    guest: bool


def system_clock() -> Clock:
    """The clock of every route. Tests replace it with `app.dependency_overrides`."""
    return SystemClock()


type RouteClock = Annotated[Clock, Depends(system_clock)]


@dataclass(frozen=True, slots=True)
class _Require:
    role: Role

    async def __call__(
        self, request: Request, clock: Annotated[Clock, Depends(system_clock)]
    ) -> SignedIn:
        token = request.cookies.get(COOKIE, "")
        signed_in = await find_session(request.app.state.sessions, token, clock.now())
        if signed_in is None:
            raise ApiError(401, "not_signed_in", "Please sign in.")
        if request.method not in _READING:
            _check_csrf(request, token)
        if _LOWEST_FIRST.index(signed_in.role) < _LOWEST_FIRST.index(self.role):
            raise ApiError(403, "not_allowed", "Your role does not allow this.")
        return signed_in


def require(role: Role) -> _Require:
    """A dependency that lets this role and every higher one in, and returns `SignedIn`."""
    return _Require(role)


def route_roles(app: FastAPI) -> dict[tuple[str, str], Role | None]:
    """The role that each (method, path) asks for. None means that anyone may call it.

    Tests use it to look at every route of the app, also those added later.
    """
    roles: dict[tuple[str, str], Role | None] = {}
    for route in iter_route_contexts(app.routes):
        role = _role_in(getattr(route, "dependant", None))
        for method in route.methods or {"ANY"}:
            # With two routes on one path, the first one answers.
            roles.setdefault((method, route.path or ""), role)
    return roles


def _role_in(dependant: Dependant | None) -> Role | None:
    if dependant is None:
        return None
    found = [dependant.call.role] if isinstance(dependant.call, _Require) else []
    found += [role for part in dependant.dependencies if (role := _role_in(part))]
    return max(found, key=_LOWEST_FIRST.index, default=None)


def csrf_token(secret: SecretStr, token: str) -> str:
    """Proof that a page could read our answers. Another site can send the cookie, not this."""
    key = secret.get_secret_value().encode()
    # The label keeps this apart from everything else made with the same secret.
    return hmac.new(key, b"csrf:" + token.encode(), hashlib.sha256).hexdigest()


def _check_csrf(request: Request, token: str) -> None:
    sent = request.headers.get(CSRF_HEADER, "")
    # Bytes, because comparing text with other letters than ASCII raises an error.
    right = csrf_token(request.app.state.settings.secret_key, token)
    if not hmac.compare_digest(sent.encode(), right.encode()):
        raise ApiError(403, "csrf", "Please reload the page and try again.")


def same_site_only(request: Request) -> None:
    """For signing in, where there is no session yet and so no CSRF token.

    Without it, another site could sign a visitor in to an account the attacker chose.
    Browsers set this header themselves and a page cannot change it.
    """
    if request.headers.get("Sec-Fetch-Site", "same-origin") not in {"same-origin", "none"}:
        raise ApiError(403, "csrf", "Please sign in from our own page.")


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def new_session(db: AsyncSession, user: User, now: datetime) -> str:
    """Add a session to this transaction and return the token for the cookie."""
    token = secrets.token_urlsafe(32)
    db.add(
        Session(
            tenant_id=user.tenant_id,
            user_id=user.id,
            token_hash=token_hash(token),
            last_seen_at=now,
            expires_at=now + SESSION_LIFE,
        )
    )
    return token


async def find_session(
    sessions: async_sessionmaker[AsyncSession], token: str, now: datetime
) -> SignedIn | None:
    """Return who is signed in. An answer that stays open for long must ask again."""
    if not token:
        return None
    async with sessions.begin() as db:
        found = await db.execute(
            select(Session, User)
            .join(User, and_(User.tenant_id == Session.tenant_id, User.id == Session.user_id))
            .where(
                Session.token_hash == token_hash(token),
                Session.revoked_at.is_(None),
                Session.expires_at > now,
                Session.last_seen_at > now - IDLE_LIFE,
                User.disabled_at.is_(None),
            )
        )
        row = found.one_or_none()
        if row is None:
            return None
        session, user = row
        if session.last_seen_at <= now - _SAVE_USE_EVERY:
            session.last_seen_at = now
        guest = user.login == GUEST_LOGIN
        role = Role.VIEWER if guest else Role(user.role)
        return SignedIn(user.id, user.tenant_id, role, guest)
