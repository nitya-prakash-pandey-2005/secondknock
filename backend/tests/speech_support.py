"""A speech service that answers in the shape of Sarvam's documentation, and sounds to send it.

https://docs.sarvam.ai/api-reference-docs/speech-to-text/transcribe, read 24 Dec 2026.
"""

import io
import math
import wave
from array import array
from collections.abc import Awaitable, Callable
from email.message import Message
from email.parser import BytesParser

import httpx
from pydantic import SecretStr

from secondknock.voice.recogniser import SarvamRecogniser

KEY = "test-speech-key"
type Answer = str | httpx.Response | Exception | Callable[[], Awaitable[httpx.Response]]


def transcript(text: str, **more: object) -> httpx.Response:
    body = {"request_id": "r-1", "transcript": text, "language_code": "hi-IN", **more}
    return httpx.Response(200, json=body)


def refusal(status: int, code: str) -> httpx.Response:
    error = {"request_id": "r-1", "message": "for the developer", "code": code}
    return httpx.Response(status, json={"error": error})


class FakeSarvam:
    """Answers with the next of `answers`, and the last one for ever."""

    def __init__(self, *answers: Answer) -> None:
        self.answers = list(answers)
        self.forms: list[dict[str, str]] = []
        self.sounds: list[bytes] = []

    def recogniser(self, seconds: float = 5) -> SarvamRecogniser:
        client = httpx.AsyncClient(transport=httpx.MockTransport(self._handle))
        return SarvamRecogniser(SecretStr(KEY), client, seconds)

    async def _handle(self, request: httpx.Request) -> httpx.Response:
        assert (request.method, str(request.url)) == (
            "POST",
            "https://api.sarvam.ai/speech-to-text",
        )
        if request.headers["api-subscription-key"] != KEY:
            return refusal(403, "invalid_api_key_error")
        form, sound = read_form(request)
        self.forms.append(form)
        with wave.open(io.BytesIO(sound)) as file:
            shape = (file.getnchannels(), file.getsampwidth(), file.getframerate())
            assert shape == (1, 2, 16_000)
            self.sounds.append(file.readframes(file.getnframes()))
        answer = self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]
        if isinstance(answer, Exception):
            raise answer
        if isinstance(answer, httpx.Response):
            return answer
        return transcript(answer) if isinstance(answer, str) else await answer()


def read_form(request: httpx.Request) -> tuple[dict[str, str], bytes]:
    head = b"Content-Type: " + request.headers["content-type"].encode() + b"\r\n\r\n"
    parts = BytesParser().parsebytes(head + request.content).get_payload()
    assert isinstance(parts, list)
    form, sound = {}, b""
    for part in parts:
        assert isinstance(part, Message)
        name = part.get_param("name", header="content-disposition")
        content = part.get_payload(decode=True)
        assert isinstance(content, bytes)
        if name == "file":
            sound = content
        else:
            form[str(name)] = content.decode()
    return form, sound


def tone(seconds: float = 1.0, level: float = 0.3, pitch: float = 220) -> bytes:
    samples = (
        round(32767 * level * math.sin(2 * math.pi * pitch * n / 16_000))
        for n in range(round(seconds * 16_000))
    )
    return array("h", samples).tobytes()
