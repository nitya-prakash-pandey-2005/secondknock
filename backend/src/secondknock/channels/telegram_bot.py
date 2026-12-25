"""The few calls of Telegram's Bot API that we need.

    https://core.telegram.org/bots/api, read 26 Dec 2026

We ask for new messages instead of giving Telegram a webhook. So there is no public address to
which somebody could send forged messages, and it works on a laptop too.

The bot's key is a part of every address. No error from here carries the address on, and the log
drops all text anyway.
"""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import httpx
from pydantic import BaseModel, ConfigDict, SecretStr, ValidationError

from secondknock.config import Settings

URL = "https://api.telegram.org"
# Telegram answers as soon as there is a message, or after this. Shorter than the time that the
# worker gets to stop.
WAIT_SECONDS = 15
SEND_SECONDS = 10.0
CONNECT_SECONDS = 5.0
LONGEST_TEXT = 4096


class Refused(Exception):
    """Telegram said no, so nothing was sent."""

    def __init__(self, status: int, wait: int = 0) -> None:
        super().__init__()
        self.status = status
        # Only with 429: so many seconds later it may work.
        self.wait = wait


class NotReached(Exception):
    """Most likely nothing was sent, so trying again is right."""


class NoAnswer(Exception):
    """Telegram had the whole request, and its answer is missing."""


class _Lenient(BaseModel):
    """Telegram adds fields over time. Only the ones we read must be right."""

    model_config = ConfigDict(extra="ignore", hide_input_in_errors=True)


class ChatRef(_Lenient):
    id: int
    # "private" is one person. The others are groups and channels.
    type: str


class BotMessage(_Lenient):
    chat: ChatRef
    text: str | None = None
    # The words below a picture.
    caption: str | None = None


class Update(_Lenient):
    update_id: int
    message: BotMessage | None = None


class _More(_Lenient):
    retry_after: int = 0


class _Answer(_Lenient):
    ok: bool
    result: Any = None
    error_code: int | None = None
    parameters: _More = _More()


class _Self(_Lenient):
    username: str


class Bot:
    def __init__(self, key: SecretStr, client: httpx.AsyncClient) -> None:
        self._key = key.get_secret_value().strip()
        self._client = client
        self._name: str | None = None

    async def name(self) -> str:
        """For the link that opens it. Asked once, because it never changes for a key."""
        if self._name is None:
            answer = await self._call("getMe", {}, SEND_SECONDS)
            self._name = _read(_Self, answer).username
        return self._name

    async def updates(self, after: int) -> list[Update]:
        """Waits until somebody writes. Telegram forgets everything up to `after`."""
        body = {"offset": after + 1, "timeout": WAIT_SECONDS, "allowed_updates": ["message"]}
        answer = await self._call("getUpdates", body, WAIT_SECONDS + SEND_SECONDS)
        if not isinstance(answer, list):
            raise NotReached
        return [_read(Update, one) for one in answer]

    async def send(self, chat_id: int, text: str) -> None:
        """Telegram knows no key that would make a repeated message harmless. So the caller must
        tell apart `NotReached` and `NoAnswer`."""
        body = {
            "chat_id": chat_id,
            "text": text[:LONGEST_TEXT],
            "link_preview_options": {"is_disabled": True},
        }
        await self._call("sendMessage", body, SEND_SECONDS)

    async def _call(self, method: str, body: dict[str, Any], seconds: float) -> Any:
        try:
            # httpx limits each step. This limits the whole call.
            async with asyncio.timeout(seconds + CONNECT_SECONDS):
                response = await self._client.post(
                    f"{URL}/bot{self._key}/{method}",
                    json=body,
                    timeout=httpx.Timeout(seconds, connect=CONNECT_SECONDS),
                    follow_redirects=False,
                )
        except (TimeoutError, httpx.ReadTimeout):
            raise NoAnswer from None
        except httpx.HTTPError:
            raise NotReached from None
        if response.status_code >= 500:
            raise NotReached
        try:
            answer = _Answer.model_validate_json(response.content)
        except ValidationError:
            raise NotReached from None
        if not answer.ok:
            status = answer.error_code or response.status_code
            raise Refused(status, max(answer.parameters.retry_after, 0))
        return answer.result


def _read[T: BaseModel](kind: type[T], value: Any) -> T:
    try:
        return kind.model_validate(value)
    except ValidationError:
        raise NotReached from None


def make_bot(settings: Settings, client: httpx.AsyncClient) -> Bot | None:
    """None without a key. Then nobody is offered Telegram."""
    key = settings.telegram_bot_token
    return Bot(key, client) if key.get_secret_value().strip() else None


@asynccontextmanager
async def open_bot(settings: Settings) -> AsyncIterator[Bot | None]:
    # Without the proxy settings of the environment: they could send the text elsewhere.
    async with httpx.AsyncClient(trust_env=False) as client:
        yield make_bot(settings, client)
