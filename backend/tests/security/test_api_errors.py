"""An error answer has one shape, and never repeats what was sent: that can be a TMS key."""

from collections.abc import AsyncIterator

import httpx
import pytest
from fastapi import FastAPI
from pydantic import BaseModel, ConfigDict, Field

from secondknock.api.errors import ApiError, install_errors

CANARY = "canary-tms-key"


class Start(BaseModel):
    model_config = ConfigDict(extra="forbid")

    awb: str = Field(max_length=20)
    tms_api_key: str = Field(max_length=10)


@pytest.fixture
async def browser() -> AsyncIterator[httpx.AsyncClient]:
    app = FastAPI()
    install_errors(app)

    @app.post("/start")
    async def start(body: Start) -> None:
        if body.awb == "unknown":
            raise ApiError(404, "unknown_shipment", "There is no such shipment.")
        if body.awb == "busy":
            raise ApiError(429, "slow_down", "Too many tries.", headers={"Retry-After": "30"})
        raise RuntimeError(CANARY)

    # As in production, where the error is logged and the visitor gets a plain answer.
    transport = httpx.ASGITransport(app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://api.test") as client:
        yield client


@pytest.mark.parametrize(
    ("content", "fields"),
    [
        (f'{{"awb": "A1", "tms_api_key": "{CANARY}"}}', ["tms_api_key"]),
        (f'{{"awb": "A1", "tms_api_key": ["{CANARY}"]}}', ["tms_api_key"]),
        (f'{{"tms_api_key": "{CANARY}"}}', ["awb", "tms_api_key"]),
        # The caller chose this field's name, so the name is not repeated either.
        (f'{{"awb": "A1", "tms_api_key": "k", "{CANARY}": 1}}', []),
        (f'{{"awb": "{CANARY}', []),
        (f'"{CANARY}"', []),
        ("", []),
    ],
)
async def test_a_bad_request_names_our_fields_and_no_values(
    browser: httpx.AsyncClient, content: str, fields: list[str]
) -> None:
    answer = await browser.post(
        "/start", content=content, headers={"Content-Type": "application/json"}
    )
    assert answer.status_code == 422
    assert CANARY not in answer.text
    error = answer.json()["error"]
    assert error["code"] == "invalid_request"
    assert error["fields"] == fields


async def test_our_own_error_keeps_its_status_code_and_headers(browser: httpx.AsyncClient) -> None:
    answer = await browser.post("/start", json={"awb": "unknown", "tms_api_key": "k"})
    assert answer.status_code == 404
    assert answer.json() == {
        "error": {"code": "unknown_shipment", "message": "There is no such shipment."}
    }
    answer = await browser.post("/start", json={"awb": "busy", "tms_api_key": "k"})
    assert (answer.status_code, answer.headers["Retry-After"]) == (429, "30")


async def test_an_unexpected_error_says_nothing(browser: httpx.AsyncClient) -> None:
    answer = await browser.post("/start", json={"awb": "A1", "tms_api_key": "k"})
    assert answer.status_code == 500
    assert answer.json() == {
        "error": {"code": "internal_error", "message": "Something went wrong on our side."}
    }


@pytest.mark.parametrize(
    ("method", "path", "status", "code"),
    [("GET", f"/{CANARY}", 404, "not_found"), ("GET", "/start", 405, "method_not_allowed")],
)
async def test_framework_errors_have_the_same_shape(
    browser: httpx.AsyncClient, method: str, path: str, status: int, code: str
) -> None:
    answer = await browser.request(method, path)
    assert answer.status_code == status
    assert answer.json()["error"]["code"] == code
    assert CANARY not in answer.text
