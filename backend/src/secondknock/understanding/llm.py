"""Ask an LLM what a message means, when our own rules could not tell.

The caller always gets an Understanding. Whatever goes wrong here (slow, down, over budget,
nonsense) comes back as "not understood", and the customer is asked a question instead.
Give this module masked text only: `pipeline.py` masks and checks it.
"""

import asyncio
import contextlib
import logging
from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum
from time import monotonic
from typing import Protocol

import httpx
from pydantic import BaseModel, ConfigDict, Field, JsonValue, SecretStr

from secondknock.clock import IST, Clock, SystemClock
from secondknock.config import Settings
from secondknock.contracts import Language, Understanding
from secondknock.understanding.llm_answer import (
    ANSWER_SCHEMA,
    NOT_UNDERSTOOD,
    LlmAnswer,
    to_understanding,
)
from secondknock.understanding.llm_ledger import LlmCall, LlmLedger, Outcome, ProviderName
from secondknock.understanding.llm_prompt import SYSTEM_PROMPT, user_turn

log = logging.getLogger(__name__)


class LlmEvent(StrEnum):
    CALL = "llm_call"
    TEXT_BLOCKED = "llm_text_blocked"
    FAILED = "llm_failed"


class LlmProvider(Protocol):
    async def extract(
        self, masked_text: str, question: str, language: Language, ledger: LlmLedger
    ) -> Understanding:
        """Label one masked message. Never raises for a provider or budget problem."""

    async def note_blocked(self, ledger: LlmLedger) -> None:
        """Record that the outbound guard stopped a text. The text itself is not passed."""


@dataclass(frozen=True, slots=True)
class LlmLimits:
    # The evaluation endpoint has 70 seconds, and the courier's rate-limit window can take
    # 60 of them. Both tries together must fit in what is left.
    total_seconds: float = 8.0
    retry_wait_seconds: float = 0.3


# --- the two services -----------------------------------------------------------------

# Official FBIL reference rate shown on https://www.rbi.org.in/ for 23 Dec 2026.
INR_PER_USD = Decimal("92.9061")

# https://docs.sarvam.ai/api-reference-docs/getting-started/pricing, read 24 Dec 2026.
# An introductory price, without GST.
SARVAM_INR_PER_MILLION_IN = Decimal("10")
SARVAM_INR_PER_MILLION_OUT = Decimal("25")

# https://console.groq.com/docs/models, read 24 Dec 2026: $0.33 in and $0.71 out.
GROQ_INR_PER_MILLION_IN = Decimal("0.33") * INR_PER_USD
GROQ_INR_PER_MILLION_OUT = Decimal("0.71") * INR_PER_USD

_MILLION = Decimal(1_000_000)
# The cost column has six decimals.
_SMALLEST_COST = Decimal("0.000001")


@dataclass(frozen=True, slots=True)
class _Service:
    """Everything that differs between two OpenAI-style chat APIs."""

    name: ProviderName
    url: str
    model: str
    key_header: str
    key_prefix: str
    options: dict[str, JsonValue]
    inr_per_million_in: Decimal
    inr_per_million_out: Decimal


# https://docs.sarvam.ai/api-reference-docs/chat/chat-completions
_SARVAM = _Service(
    name=ProviderName.SARVAM,
    url="https://api.sarvam.ai/v1/chat/completions",
    model="sarvam-105b",
    key_header="api-subscription-key",
    key_prefix="",
    # null turns reasoning off. It would use up the tokens of a short answer.
    options={"reasoning_effort": None, "temperature": 0, "max_tokens": 300},
    inr_per_million_in=SARVAM_INR_PER_MILLION_IN,
    inr_per_million_out=SARVAM_INR_PER_MILLION_OUT,
)
# https://console.groq.com/docs/api-reference and https://console.groq.com/docs/reasoning
_GROQ = _Service(
    name=ProviderName.GROQ,
    url="https://api.groq.com/openai/v1/chat/completions",
    model="openai/gpt-oss-120b",
    key_header="authorization",
    key_prefix="Bearer ",
    # This model always reasons, so its limit leaves room for that.
    options={
        "reasoning_effort": "low",
        "include_reasoning": False,
        "temperature": 0,
        "max_completion_tokens": 1024,
    },
    inr_per_million_in=GROQ_INR_PER_MILLION_IN,
    inr_per_million_out=GROQ_INR_PER_MILLION_OUT,
)


# --- the shape of a reply -------------------------------------------------------------


class _Lenient(BaseModel):
    """Providers add fields over time. Only the ones we read must be right."""

    model_config = ConfigDict(extra="ignore", strict=True, hide_input_in_errors=True)


class _Message(_Lenient):
    content: str


class _Choice(_Lenient):
    message: _Message


class _Usage(_Lenient):
    # Far above any real call. A larger number is a mistake, and would not fit the table.
    prompt_tokens: int = Field(ge=0, le=1_000_000)
    completion_tokens: int = Field(ge=0, le=1_000_000)


class _Counted(_Lenient):
    usage: _Usage


class _Reply(_Lenient):
    choices: list[_Choice] = Field(min_length=1)


@dataclass(frozen=True, slots=True)
class _Result:
    outcome: Outcome
    answer: LlmAnswer | None = None
    usage: _Usage | None = None
    status: int | None = None
    # How long to wait before a second try. None: a second try would not help.
    retry_after: float | None = None


# --- the providers --------------------------------------------------------------------

_LONGEST_RETRY_WAIT = 1.0
_WORTH_A_RETRY = frozenset({429, 500, 502, 503, 504})


class NoProvider:
    """No LLM: the agent asks a question whenever the rules do not understand."""

    async def extract(
        self, masked_text: str, question: str, language: Language, ledger: LlmLedger
    ) -> Understanding:
        return NOT_UNDERSTOOD

    async def note_blocked(self, ledger: LlmLedger) -> None:
        """There was no call to stop."""


class ChatProvider:
    """Sarvam or Groq. Both speak the same chat API with small differences."""

    def __init__(
        self,
        service: _Service,
        key: SecretStr,
        client: httpx.AsyncClient,
        limits: LlmLimits,
        clock: Clock,
    ) -> None:
        self._service = service
        self._key = key
        self._client = client
        self._limits = limits
        self._clock = clock

    async def extract(
        self, masked_text: str, question: str, language: Language, ledger: LlmLedger
    ) -> Understanding:
        body = self._body(user_turn(masked_text, question, language))
        deadline = monotonic() + self._limits.total_seconds
        for is_last_try in (False, True):
            if not await _has_budget(ledger, deadline - monotonic()):
                await self._record(ledger, masked_text, _Result(Outcome.BLOCKED))
                break
            started = monotonic()
            result = await self._call(body, deadline - started)
            await self._record(ledger, masked_text, result, monotonic() - started)
            if result.answer is not None:
                return to_understanding(result.answer, self._clock.now().astimezone(IST).date())
            wait = result.retry_after
            if is_last_try or wait is None or monotonic() + wait >= deadline:
                break
            await asyncio.sleep(wait)
        return NOT_UNDERSTOOD

    async def note_blocked(self, ledger: LlmLedger) -> None:
        await self._record(ledger, "", _Result(Outcome.BLOCKED))

    def _body(self, user: str) -> dict[str, JsonValue]:
        return {
            "model": self._service.model,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user},
            ],
            "response_format": {
                "type": "json_schema",
                "json_schema": {"name": "message_labels", "strict": True, "schema": ANSWER_SCHEMA},
            },
            **self._service.options,
        }

    async def _call(self, body: dict[str, JsonValue], seconds: float) -> _Result:
        service = self._service
        key = service.key_prefix + self._key.get_secret_value()
        try:
            # httpx limits each step. This limits the whole call, even a slow trickle.
            async with asyncio.timeout(seconds):
                response = await self._client.post(
                    service.url,
                    headers={service.key_header: key},
                    json=body,
                    timeout=seconds,
                    follow_redirects=False,
                )
        except (TimeoutError, httpx.TimeoutException):
            return _Result(Outcome.TIMEOUT)
        except Exception as error:
            # The error is dropped, not logged: its text can hold the key or the message.
            passing = isinstance(error, httpx.TransportError)
            wait = self._limits.retry_wait_seconds if passing else None
            return _Result(Outcome.ERROR, retry_after=wait)
        if response.status_code != 200:
            wait = self._wait_before_retry(response)
            return _Result(Outcome.ERROR, status=response.status_code, retry_after=wait)
        return _read(response)

    def _wait_before_retry(self, response: httpx.Response) -> float | None:
        if response.status_code not in _WORTH_A_RETRY:
            return None
        try:
            wait = float(response.headers.get("retry-after", self._limits.retry_wait_seconds))
        except ValueError:
            return None
        # Also false for "nan", which float() accepts.
        return wait if 0 <= wait <= _LONGEST_RETRY_WAIT else None

    async def _record(
        self, ledger: LlmLedger, masked_text: str, result: _Result, seconds: float = 0
    ) -> None:
        service, usage = self._service, result.usage
        call = LlmCall(
            provider=service.name,
            model=service.model,
            outcome=result.outcome,
            masked_text=masked_text,
            answer=result.answer.model_dump(mode="json") if result.answer else None,
            tokens_in=usage.prompt_tokens if usage else 0,
            tokens_out=usage.completion_tokens if usage else 0,
            cost_inr=_cost(service, usage) if usage else Decimal(0),
            duration_ms=round(seconds * 1000),
        )
        log.info(
            LlmEvent.CALL,
            extra={
                "provider": call.provider,
                "outcome": call.outcome,
                "status_code": result.status,
                "duration_ms": call.duration_ms,
                "tokens_in": call.tokens_in,
                "tokens_out": call.tokens_out,
            },
        )
        try:
            await ledger.record(call)
        except Exception:
            # A lost record must not cost the customer the answer.
            log.error(LlmEvent.FAILED, extra={"provider": service.name})


async def _has_budget(ledger: LlmLedger, seconds: float) -> bool:
    """If the budget cannot be read, it counts as empty: money is not spent blindly."""
    try:
        async with asyncio.timeout(seconds):
            return await ledger.take()
    except Exception:
        return False


def _read(response: httpx.Response) -> _Result:
    usage = None
    # Read apart from the answer: an invalid answer costs the same as a good one.
    with contextlib.suppress(ValueError):
        usage = _Counted.model_validate_json(response.content).usage
    try:
        reply = _Reply.model_validate_json(response.content)
        answer = LlmAnswer.model_validate_json(reply.choices[0].message.content)
    except ValueError:
        return _Result(Outcome.INVALID, usage=usage)
    return _Result(Outcome.OK, answer, usage)


def _cost(service: _Service, usage: _Usage) -> Decimal:
    price_in = usage.prompt_tokens * service.inr_per_million_in
    price_out = usage.completion_tokens * service.inr_per_million_out
    return ((price_in + price_out) / _MILLION).quantize(_SMALLEST_COST)


def make_provider(
    settings: Settings,
    client: httpx.AsyncClient,
    limits: LlmLimits | None = None,
    clock: Clock | None = None,
) -> LlmProvider:
    """Build the provider named in the settings. Fails at start-up if its key is missing."""
    match settings.llm_provider:
        case "none":
            return NoProvider()
        case "sarvam":
            service, key = _SARVAM, settings.sarvam_api_key
        case "groq":
            service, key = _GROQ, settings.groq_api_key
    if not key.get_secret_value().strip():
        raise ValueError(f"LLM_PROVIDER is {service.name.value}, but its API key is empty")
    return ChatProvider(service, key, client, limits or LlmLimits(), clock or SystemClock())
