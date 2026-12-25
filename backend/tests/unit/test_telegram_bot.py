"""The calls to Telegram: what goes out, and what each kind of answer means."""

import json
import traceback
from collections.abc import Callable
from typing import Any

import httpx
import pytest
from pydantic import SecretStr

from secondknock.channels.telegram_bot import (
    LONGEST_TEXT,
    WAIT_SECONDS,
    Bot,
    NoAnswer,
    NotReached,
    Refused,
    make_bot,
)
from secondknock.config import Settings

KEY = "123456:canary-key"


def bot(answer: Callable[[httpx.Request], httpx.Response]) -> Bot:
    return Bot(SecretStr(f" {KEY}\n"), httpx.AsyncClient(transport=httpx.MockTransport(answer)))


def always(response: httpx.Response) -> Bot:
    return bot(lambda request: response)


async def test_a_message_is_plain_text_without_a_preview() -> None:
    seen: list[tuple[str, Any]] = []

    def answer(request: httpx.Request) -> httpx.Response:
        seen.append((str(request.url), json.loads(request.content)))
        return httpx.Response(200, json={"ok": True, "result": {}})

    await bot(answer).send(5, "<b>" + "x" * LONGEST_TEXT)
    ((url, body),) = seen
    assert url == f"https://api.telegram.org/bot{KEY}/sendMessage"
    assert body == {
        "chat_id": 5,
        "text": ("<b>" + "x" * LONGEST_TEXT)[:LONGEST_TEXT],
        "link_preview_options": {"is_disabled": True},
    }


async def test_updates_are_asked_for_after_the_last_one() -> None:
    seen: list[Any] = []

    def answer(request: httpx.Request) -> httpx.Response:
        seen.append(json.loads(request.content))
        new = {"update_id": 9, "message": {"chat": {"id": 2**40, "type": "private"}, "x": 1}}
        return httpx.Response(200, json={"ok": True, "result": [new, {"update_id": 10}]})

    first, second = await bot(answer).updates(8)
    assert seen == [{"offset": 9, "timeout": WAIT_SECONDS, "allowed_updates": ["message"]}]
    assert first.message
    assert (first.message.chat.id, first.message.text) == (2**40, None)
    assert (second.update_id, second.message) == (10, None)


async def test_the_name_is_asked_once() -> None:
    calls = 0

    def answer(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(200, json={"ok": True, "result": {"username": "a_bot"}})

    ours = bot(answer)
    assert [await ours.name(), await ours.name(), calls] == ["a_bot", "a_bot", 1]


@pytest.mark.parametrize(
    ("status", "body", "wait"),
    [
        (429, {"ok": False, "error_code": 429, "parameters": {"retry_after": 12}}, 12),
        (403, {"ok": False, "error_code": 403, "description": "blocked"}, 0),
        (401, {"ok": False}, 0),
        (400, {"ok": False, "parameters": {"retry_after": -5}}, 0),
    ],
)
async def test_a_refusal_says_why_and_how_long(status: int, body: object, wait: int) -> None:
    with pytest.raises(Refused) as caught:
        await always(httpx.Response(status, json=body)).send(1, "x")
    assert (caught.value.status, caught.value.wait) == (status, wait)


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(500, json={"ok": False}),
        httpx.Response(502, text="<html>"),
        httpx.Response(302, headers={"Location": "https://elsewhere.example"}),
        httpx.Response(200, text="not json"),
        httpx.Response(200, json=[]),
    ],
)
async def test_an_answer_without_sense_counts_as_not_reached(response: httpx.Response) -> None:
    with pytest.raises(NotReached):
        await always(response).send(1, "x")


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        (httpx.ReadTimeout, NoAnswer),
        (httpx.ConnectTimeout, NotReached),
        (httpx.ConnectError, NotReached),
        (httpx.WriteTimeout, NotReached),
        (httpx.RemoteProtocolError, NotReached),
    ],
)
async def test_no_error_carries_the_key(
    error: type[httpx.HTTPError], expected: type[Exception]
) -> None:
    def fail(request: httpx.Request) -> httpx.Response:
        raise error(f"trouble with {request.url}")

    with pytest.raises(expected) as caught:
        await bot(fail).send(1, "x")
    assert KEY not in "".join(traceback.format_exception(caught.value))


@pytest.mark.parametrize("result", [None, {}, [{"update_id": "x"}], [1]])
async def test_updates_of_a_wrong_shape_are_refused(result: object) -> None:
    with pytest.raises(NotReached):
        await always(httpx.Response(200, json={"ok": True, "result": result})).updates(0)


@pytest.mark.parametrize(("key", "is_on"), [("", False), ("  \n", False), (KEY, True)])
async def test_a_bot_needs_a_key(key: str, is_on: bool) -> None:
    settings = Settings(
        database_url=SecretStr("postgresql+asyncpg://localhost/x"),
        secret_key=SecretStr("k" * 32),
        tms_base_url="https://tms.example",
        telegram_bot_token=SecretStr(key),
    )
    async with httpx.AsyncClient() as client:
        assert (make_bot(settings, client) is not None) == is_on
