"""Every route of the real app asks for a role, or somebody decided here that it is public."""

from typing import Annotated, Any

import pytest
from fastapi import APIRouter, Depends, FastAPI, WebSocket
from pydantic import SecretStr
from starlette.responses import Response
from starlette.staticfiles import StaticFiles

from secondknock.api.access import SignedIn, require, route_roles
from secondknock.api.app import create_app
from secondknock.config import Settings
from secondknock.db.models import Role

# Think twice before adding a line. Anyone on the internet can call these.
PUBLIC = {
    ("GET", "/healthz"),
    ("GET", "/readyz"),
    ("POST", "/api/auth/login"),
    ("POST", "/api/auth/guest"),
    # The customer's chat has no login. Starting one is limited for each address, and reading
    # or writing needs the random ID of that one conversation.
    ("POST", "/api/chat"),
    ("GET", "/api/chat/{conversation_id}"),
    ("POST", "/api/chat/{conversation_id}/messages"),
    # The voice call in the same page, with the same ID. Each turn is short, and the visitor, the
    # day and the money are limited.
    ("POST", "/api/chat/{conversation_id}/call"),
    ("POST", "/api/chat/{conversation_id}/call/answer"),
    ("POST", "/api/chat/{conversation_id}/call/turns"),
    ("POST", "/api/chat/{conversation_id}/call/end"),
    ("POST", "/api/chat/{conversation_id}/telegram"),
    # The courier has no login either. We only take a shipment number from it and always answer
    # the same.
    ("POST", "/api/webhooks/tms"),
}
# Only with EVAL_ENABLED. Without it, these addresses do not exist.
PUBLIC_FOR_EVALUATORS = {
    ("POST", "/api/eval/conversations"),
    ("POST", "/api/eval/conversations/{conversation_id}/messages"),
    # What the desk would show a guest, for one conversation of the two above. It only reads.
    ("GET", "/api/eval/conversations/{conversation_id}"),
}

# Only with an account at Twilio. The first needs the ID of the conversation, the second Twilio's
# signature.
PUBLIC_FOR_WHATSAPP = {
    ("POST", "/api/chat/{conversation_id}/whatsapp"),
    ("POST", "/api/webhooks/whatsapp"),
}


def app_with(*, eval_enabled: bool = False, **more: Any) -> FastAPI:
    return create_app(
        Settings(
            database_url=SecretStr("postgresql+asyncpg://unused"),
            secret_key=SecretStr("k" * 32),
            tms_base_url="http://tms.test",
            eval_enabled=eval_enabled,
            **more,
        )
    )


@pytest.fixture
def app() -> FastAPI:
    return app_with()


def without_a_role(app: FastAPI) -> set[tuple[str, str]]:
    return {route for route, role in route_roles(app).items() if role is None}


def test_every_route_has_a_role_or_is_on_the_public_list(app: FastAPI) -> None:
    assert without_a_role(app) == PUBLIC


def test_the_switch_for_evaluators_opens_these_routes_and_no_more(app: FastAPI) -> None:
    evaluated = app_with(eval_enabled=True)
    assert without_a_role(evaluated) == PUBLIC | PUBLIC_FOR_EVALUATORS
    assert set(route_roles(evaluated)) - set(route_roles(app)) == PUBLIC_FOR_EVALUATORS


def test_an_account_at_twilio_opens_two_routes_and_no_more(app: FastAPI) -> None:
    connected = app_with(
        twilio_account_sid="AC" + "0" * 32,
        twilio_auth_token=SecretStr("x"),
        twilio_whatsapp_number="+1 555 010 0000",
        twilio_join_words="two-words",
        site_address="shop.test",
    )
    assert without_a_role(connected) == PUBLIC | PUBLIC_FOR_WHATSAPP
    assert set(route_roles(connected)) - set(route_roles(app)) == PUBLIC_FOR_WHATSAPP


def test_the_roles_of_the_login_routes(app: FastAPI) -> None:
    roles = route_roles(app)
    assert roles["GET", "/api/auth/me"] is Role.VIEWER
    assert roles["POST", "/api/auth/logout"] is Role.VIEWER


async def nothing() -> None:
    return None


async def nested(who: Annotated[SignedIn, Depends(require(Role.AGENT))]) -> SignedIn:
    return who


def test_a_new_route_without_a_role_is_found(app: FastAPI) -> None:
    """The proof that the first test can fail, for each way to add a route."""

    async def socket(websocket: WebSocket) -> None:
        await websocket.close()

    router = APIRouter(prefix="/bad")
    router.add_api_route("/included", nothing, methods=["GET", "DELETE"])
    router.add_api_websocket_route("/socket", socket)
    outer = APIRouter(prefix="/outer")
    outer.include_router(router)
    app.include_router(outer)
    app.add_api_route("/bad/direct", nothing)
    app.add_route("/bad/plain", lambda request: Response(), methods=["POST"])
    app.mount("/bad/files", StaticFiles(directory="/"))
    assert without_a_role(app) - PUBLIC == {
        ("GET", "/outer/bad/included"),
        ("DELETE", "/outer/bad/included"),
        ("ANY", "/outer/bad/socket"),
        ("GET", "/bad/direct"),
        ("POST", "/bad/plain"),
        ("ANY", "/bad/files"),
    }


def test_a_role_counts_wherever_it_is_asked_for(app: FastAPI) -> None:
    router = APIRouter(prefix="/good", dependencies=[Depends(require(Role.VIEWER))])
    router.add_api_route("/router", nothing)
    router.add_api_route("/route", nothing, dependencies=[Depends(require(Role.ADMIN))])
    router.add_api_route("/nested", nothing, dependencies=[Depends(nested)])
    app.include_router(router)
    plain = APIRouter()
    plain.add_api_route("/include", nothing)
    app.include_router(plain, prefix="/good", dependencies=[Depends(require(Role.AGENT))])
    roles = route_roles(app)
    assert roles["GET", "/good/router"] is Role.VIEWER
    # A caller must pass every one of them, so the highest counts.
    assert roles["GET", "/good/route"] is Role.ADMIN
    assert roles["GET", "/good/nested"] is Role.AGENT
    assert roles["GET", "/good/include"] is Role.AGENT


def test_the_first_of_two_routes_on_one_path_counts(app: FastAPI) -> None:
    app.add_api_route("/twice", nothing)
    app.add_api_route("/twice", nothing, dependencies=[Depends(require(Role.ADMIN))])
    assert route_roles(app)["GET", "/twice"] is None
