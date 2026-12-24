"""Turn the sound of one turn into text, with Sarvam's speech recognition.

    POST https://api.sarvam.ai/speech-to-text     https://docs.sarvam.ai/api-reference-docs/
        speech-to-text/transcribe, read 24 Dec 2026
    header  api-subscription-key
    form    file, model=saaras:v4, language_code, mode
    answer  {"request_id": ..., "transcript": "...", "language_code": ...}

The caller always gets a result. Whatever goes wrong here (slow, down, no credit, nonsense) is an
outcome without text, and the customer is asked to say it again.
"""

import asyncio
import logging
from dataclasses import dataclass, field
from decimal import ROUND_CEILING, Decimal
from enum import StrEnum
from time import monotonic
from typing import Protocol

import httpx
from pydantic import BaseModel, ConfigDict, SecretStr

from secondknock.config import Settings
from secondknock.contracts import Language
from secondknock.db.models import SpeechOutcome
from secondknock.voice import audio

URL = "https://api.sarvam.ai/speech-to-text"
MODEL = "saaras:v4"
PROVIDER = "sarvam"
# https://docs.sarvam.ai/api-reference-docs/getting-started/pricing, read 24 Dec 2026. Each second
# that has begun counts, and one second at least. Without GST.
INR_PER_MINUTE = Decimal("0.49")
# With the engine's 60 seconds this stays below the 90 of the proxy.
ANSWER_SECONDS = 10.0

# The language of the conversation is known, so the service does not have to guess it from one
# short word. Hinglish is Hindi in Latin letters, and "translit" writes it like that.
_SPEECH = {
    Language.EN: ("en-IN", "transcribe"),
    Language.HI: ("hi-IN", "transcribe"),
    Language.HINGLISH: ("hi-IN", "translit"),
    Language.TA: ("ta-IN", "transcribe"),
}
# It refused the request before it did any work, so there is nothing to pay.
_REFUSED = frozenset({400, 401, 402, 403, 422, 429})
_SMALLEST_COST = Decimal("0.000001")

_log = logging.getLogger(__name__)


class SpeechEvent(StrEnum):
    CALL = "speech_call"


@dataclass(frozen=True, slots=True)
class Heard:
    outcome: SpeechOutcome
    audio_ms: int
    duration_ms: int
    cost_inr: Decimal = Decimal(0)
    # What the customer said, so it stays out of the repr and of logs.
    text: str = field(default="", repr=False)


class Recogniser(Protocol):
    async def hear(self, pcm: bytes, language: Language) -> Heard:
        """Never raises for a problem of the service."""


class _Transcript(BaseModel):
    """The service adds fields over time. Only the one we read must be right."""

    model_config = ConfigDict(extra="ignore", strict=True, hide_input_in_errors=True)

    transcript: str


class SarvamRecogniser:
    def __init__(
        self, key: SecretStr, client: httpx.AsyncClient, seconds: float = ANSWER_SECONDS
    ) -> None:
        self._key = key
        self._client = client
        self._seconds = seconds

    async def hear(self, pcm: bytes, language: Language) -> Heard:
        started = monotonic()
        outcome, text, status = await self._ask(pcm, language)
        duration_ms = round((monotonic() - started) * 1000)
        cost = Decimal(0) if status in _REFUSED else price(audio.milliseconds(pcm))
        extra = {
            "provider": PROVIDER,
            "outcome": outcome,
            "status_code": status,
            "duration_ms": duration_ms,
        }
        _log.info(SpeechEvent.CALL, extra=extra)
        return Heard(outcome, audio.milliseconds(pcm), duration_ms, cost, text)

    async def _ask(self, pcm: bytes, language: Language) -> tuple[SpeechOutcome, str, int | None]:
        code, mode = _SPEECH[language]
        try:
            # httpx limits each step. This limits the whole call, even a slow trickle.
            async with asyncio.timeout(self._seconds):
                response = await self._client.post(
                    URL,
                    headers={"api-subscription-key": self._key.get_secret_value()},
                    data={"model": MODEL, "language_code": code, "mode": mode},
                    files={"file": ("turn.wav", audio.as_wav(pcm), "audio/wav")},
                    timeout=self._seconds,
                    follow_redirects=False,
                )
        except (TimeoutError, httpx.TimeoutException):
            return SpeechOutcome.TIMEOUT, "", None
        except Exception:
            # The error is dropped, not logged: its text can hold the key.
            return SpeechOutcome.ERROR, "", None
        if response.status_code != 200:
            return SpeechOutcome.ERROR, "", response.status_code
        try:
            text = _Transcript.model_validate_json(response.content).transcript.strip()
        except ValueError:
            return SpeechOutcome.INVALID, "", 200
        # Some recognisers write a lone full stop for a breath.
        has_words = any(letter.isalnum() for letter in text)
        if not has_words:
            return SpeechOutcome.EMPTY, "", 200
        return SpeechOutcome.OK, text, 200


def price(audio_ms: int) -> Decimal:
    """What we pay for a turn of this length."""
    seconds = max(Decimal(1), (Decimal(audio_ms) / 1000).to_integral_value(ROUND_CEILING))
    return (seconds * INR_PER_MINUTE / 60).quantize(_SMALLEST_COST)


def make_recogniser(settings: Settings, client: httpx.AsyncClient) -> Recogniser | None:
    """None without a key. Then there are no calls, and the site does not mention them."""
    if not has_key(settings):
        return None
    return SarvamRecogniser(settings.sarvam_api_key, client)


def has_key(settings: Settings) -> bool:
    return bool(settings.sarvam_api_key.get_secret_value().strip())
