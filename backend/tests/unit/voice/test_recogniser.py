"""What we send to the speech service, and what we make of its answers."""

import asyncio
import json
import logging
from decimal import Decimal

import httpx
import pytest
from pydantic import SecretStr
from speech_support import KEY, Answer, FakeSarvam, refusal, tone, transcript

from secondknock.config import Settings
from secondknock.contracts import Language
from secondknock.db.models import SpeechOutcome
from secondknock.safety.logging import configure_logging
from secondknock.voice.recogniser import make_recogniser, price

SECRET_WORDS = "my name is Example Person"


@pytest.mark.parametrize(
    ("language", "code", "mode"),
    [
        (Language.EN, "en-IN", "transcribe"),
        (Language.HI, "hi-IN", "transcribe"),
        (Language.HINGLISH, "hi-IN", "translit"),
        (Language.TA, "ta-IN", "transcribe"),
    ],
)
async def test_the_request_has_the_documented_form(
    language: Language, code: str, mode: str
) -> None:
    sarvam, pcm = FakeSarvam("haan"), tone(1.2)
    heard = await sarvam.recogniser().hear(pcm, language)
    assert (heard.outcome, heard.text) == (SpeechOutcome.OK, "haan")
    assert sarvam.forms == [{"model": "saaras:v4", "language_code": code, "mode": mode}]
    assert sarvam.sounds == [pcm]


async def slowly() -> httpx.Response:
    await asyncio.sleep(5)
    return transcript("too late")


@pytest.mark.parametrize(
    ("answer", "outcome", "is_paid"),
    [
        (transcript("  yes  ", language_probability=0.9), SpeechOutcome.OK, True),
        (transcript("", language_code=None), SpeechOutcome.EMPTY, True),
        (transcript(" . "), SpeechOutcome.EMPTY, True),
        (httpx.Response(200, json={"text": "yes"}), SpeechOutcome.INVALID, True),
        (httpx.Response(200, text="<html>"), SpeechOutcome.INVALID, True),
        (httpx.Response(302, headers={"Location": "https://x.test"}), SpeechOutcome.ERROR, True),
        (refusal(500, "internal_server_error"), SpeechOutcome.ERROR, True),
        (refusal(503, "service_unavailable"), SpeechOutcome.ERROR, True),
        (httpx.ConnectError("no route"), SpeechOutcome.ERROR, True),
        (httpx.ReadTimeout("slow"), SpeechOutcome.TIMEOUT, True),
        (slowly, SpeechOutcome.TIMEOUT, True),
        # Refused before any work was done.
        (refusal(402, "insufficient_quota_error"), SpeechOutcome.ERROR, False),
        (refusal(403, "invalid_api_key_error"), SpeechOutcome.ERROR, False),
        (refusal(429, "rate_limit_exceeded_error"), SpeechOutcome.ERROR, False),
    ],
)
async def test_every_answer_is_an_outcome(
    answer: Answer, outcome: SpeechOutcome, is_paid: bool
) -> None:
    sarvam = FakeSarvam(answer)
    heard = await sarvam.recogniser(seconds=0.2).hear(tone(1), Language.HI)
    assert heard.outcome is outcome
    assert bool(heard.text) is (outcome is SpeechOutcome.OK)
    # What may have been worked on counts as paid, so the daily limit is never too kind.
    assert heard.cost_inr == (price(1000) if is_paid else 0)
    assert len(sarvam.forms) == 1


@pytest.mark.parametrize(
    ("audio_ms", "rupees"),
    [
        (250, "0.008167"),
        (1000, "0.008167"),
        (1001, "0.016333"),
        (15_000, "0.1225"),
        (60_000, "0.49"),
    ],
)
def test_the_price_counts_every_second_that_has_begun(audio_ms: int, rupees: str) -> None:
    assert price(audio_ms) == Decimal(rupees)


async def test_no_words_and_no_key_get_into_the_log(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging()
    for answer in (SECRET_WORDS, httpx.ConnectError(KEY), refusal(500, "x")):
        heard = await FakeSarvam(answer).recogniser().hear(tone(1), Language.EN)
        logging.getLogger("test").info(repr(heard))
        assert SECRET_WORDS not in repr(heard)
    lines = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert [line["outcome"] for line in lines if line["event"] == "speech_call"] == [
        "ok",
        "error",
        "error",
    ]
    assert SECRET_WORDS not in json.dumps(lines)
    assert KEY not in json.dumps(lines)


@pytest.mark.parametrize("key", ["", "   "])
async def test_without_a_key_there_is_no_recogniser(key: str) -> None:
    settings = Settings(
        database_url=SecretStr("postgresql+asyncpg://unused"),
        secret_key=SecretStr("k" * 32),
        tms_base_url="http://tms.test",
        sarvam_api_key=SecretStr(key),
    )
    async with httpx.AsyncClient() as client:
        assert make_recogniser(settings, client) is None
        with_key = settings.model_copy(update={"sarvam_api_key": SecretStr(KEY)})
        assert make_recogniser(with_key, client) is not None
