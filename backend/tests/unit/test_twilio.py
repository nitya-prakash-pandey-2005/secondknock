"""Twilio's signature, what goes out to Twilio, and what each kind of answer means."""

import base64
from collections.abc import Callable
from typing import Any
from urllib.parse import parse_qs

import httpx
import pytest
from pydantic import SecretStr

from secondknock.channels.telegram_bot import NoAnswer, NotReached, Refused
from secondknock.channels.twilio import LONGEST_TEXT, Twilio, make_twilio
from secondknock.config import Settings

ACCOUNT = "AC" + "0123456789abcdef" * 2
SETTINGS: dict[str, Any] = {
    "twilio_account_sid": ACCOUNT,
    "twilio_auth_token": SecretStr("canary-token"),
    "twilio_whatsapp_number": "whatsapp:+1 555-010-0000",
    "twilio_join_words": " Join  Two-Words ",
    "site_address": "shop.test",
}


def twilio(**changes: Any) -> Twilio | None:
    return make_twilio(
        Settings(
            database_url=SecretStr("postgresql+asyncpg://unused"),
            secret_key=SecretStr("k" * 32),
            tms_base_url="http://tms.test",
            **(SETTINGS | changes),
        )
    )


def ours() -> Twilio:
    made = twilio()
    assert made
    return made


def answering(answer: Callable[[httpx.Request], httpx.Response]) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.MockTransport(answer))


def test_the_signature_of_twilios_own_example() -> None:
    """The example of Twilio's documentation and libraries, so not computed by us."""
    example = Twilio(
        ACCOUNT,
        SecretStr("12345"),
        "15550100000",
        "x",
        "https://mycompany.com/myapp.php?foo=1&bar=2",
    )
    fields = [
        ("CallSid", "CA1234567890ABCDE"),
        ("Digits", "1234"),
        ("From", "+14158675309"),
        ("To", "+18005551212"),
        ("Caller", "+14158675309"),
    ]
    assert example.has_signed(fields, "RSOYDt4T1cUTdK1PDd93/VVr8B8=")
    assert not example.has_signed(fields[1:], "RSOYDt4T1cUTdK1PDd93/VVr8B8=")
    assert not example.has_signed(fields, "RSOYDt4T1cUTdK1PDd93/VVr8B9=")
    assert not example.has_signed(fields, "")
    assert not example.has_signed(fields, "ü")


def test_the_settings_may_be_written_in_several_ways() -> None:
    assert (ours().number, ours().join) == ("15550100000", "join two-words")


@pytest.mark.parametrize("name", list(SETTINGS))
def test_one_missing_setting_switches_it_off(name: str) -> None:
    assert twilio(**{name: SecretStr(" ") if name == "twilio_auth_token" else ""}) is None


def test_an_account_that_cannot_be_right_switches_it_off() -> None:
    assert twilio(twilio_account_sid="../Other") is None
    assert twilio(twilio_whatsapp_number="soon") is None


async def test_a_message_goes_to_one_number_as_a_form() -> None:
    seen: list[httpx.Request] = []

    def answer(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(201, json={"sid": "SM1", "status": "queued"})

    await ours().send(answering(answer), 919000000001, "ü" * (LONGEST_TEXT + 1))
    (request,) = seen
    url = f"https://api.twilio.com/2010-04-01/Accounts/{ACCOUNT}/Messages.json"
    assert (request.method, str(request.url)) == ("POST", url)
    login = base64.b64encode(f"{ACCOUNT}:canary-token".encode()).decode()
    assert request.headers["Authorization"] == f"Basic {login}"
    assert parse_qs(request.content.decode()) == {
        "From": ["whatsapp:+15550100000"],
        "To": ["whatsapp:+919000000001"],
        "Body": ["ü" * LONGEST_TEXT],
    }


def fails(error: type[Exception]) -> Callable[[httpx.Request], httpx.Response]:
    def fail(request: httpx.Request) -> httpx.Response:
        raise error("canary")

    return fail


@pytest.mark.parametrize(
    ("answer", "kind"),
    [
        (lambda request: httpx.Response(400, json={"code": 63015}), Refused),
        (lambda request: httpx.Response(429, json={"code": 20429}), Refused),
        (lambda request: httpx.Response(302, headers={"Location": "https://x.test"}), Refused),
        (lambda request: httpx.Response(503), NotReached),
        (fails(httpx.ConnectError), NotReached),
        (fails(httpx.ReadTimeout), NoAnswer),
    ],
)
async def test_an_error_holds_neither_the_number_nor_the_text(
    answer: Callable[[httpx.Request], httpx.Response], kind: type[Exception]
) -> None:
    with pytest.raises(kind) as caught:
        await ours().send(answering(answer), 919000000001, "canary words")
    error = caught.value
    assert not error.args
    # The error of httpx holds the request, so it must not be shown behind ours.
    assert error.__cause__ is None
    assert error.__context__ is None or error.__suppress_context__
