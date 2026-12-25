"""Sarvam and Groq: chat models that fill in our form. Both speak the same API, almost."""

import contextlib
from decimal import Decimal
from functools import partial

from pydantic import Field, JsonValue

from secondknock.contracts import Language
from secondknock.understanding.llm_answer import ANSWER_SCHEMA, LlmAnswer
from secondknock.understanding.llm_ledger import ProviderName
from secondknock.understanding.llm_prompt import SYSTEM_PROMPT, user_turn
from secondknock.understanding.llm_service import INR_PER_USD, Lenient, Reading, Service, Usage


class _Message(Lenient):
    content: str


class _Choice(Lenient):
    message: _Message


class _Reply(Lenient):
    choices: list[_Choice] = Field(min_length=1)


class _Tokens(Lenient):
    prompt_tokens: int
    completion_tokens: int


class _Counted(Lenient):
    usage: _Tokens


def _body(
    model: str, options: dict[str, JsonValue], masked_text: str, question: str, language: Language
) -> dict[str, JsonValue]:
    return {
        "model": model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_turn(masked_text, question, language)},
        ],
        "response_format": {
            "type": "json_schema",
            "json_schema": {"name": "message_labels", "strict": True, "schema": ANSWER_SCHEMA},
        },
        **options,
    }


def _read(content: bytes) -> Reading:
    usage = None
    with contextlib.suppress(ValueError):
        tokens = _Counted.model_validate_json(content).usage
        usage = Usage(tokens_in=tokens.prompt_tokens, tokens_out=tokens.completion_tokens)
    try:
        reply = _Reply.model_validate_json(content)
        return Reading(LlmAnswer.model_validate_json(reply.choices[0].message.content), usage)
    except ValueError:
        return Reading(None, usage)


# https://docs.sarvam.ai/api-reference-docs/chat/chat-completions
SARVAM = Service(
    name=ProviderName.SARVAM,
    url="https://api.sarvam.ai/v1/chat/completions",
    model="sarvam-105b",
    key_header="api-subscription-key",
    key_prefix="",
    # https://docs.sarvam.ai/api-reference-docs/getting-started/pricing, read 24 Dec 2026.
    # An introductory price, without GST.
    inr_per_million_in=Decimal("10"),
    inr_per_million_out=Decimal("25"),
    body=partial(
        _body,
        "sarvam-105b",
        # null turns reasoning off. It would use up the tokens of a short answer.
        {"reasoning_effort": None, "temperature": 0, "max_tokens": 300},
    ),
    read=_read,
)
# https://console.groq.com/docs/api-reference and https://console.groq.com/docs/reasoning
GROQ = Service(
    name=ProviderName.GROQ,
    url="https://api.groq.com/openai/v1/chat/completions",
    model="openai/gpt-oss-120b",
    key_header="authorization",
    key_prefix="Bearer ",
    # https://console.groq.com/docs/models, read 24 Dec 2026: $0.33 in and $0.71 out.
    inr_per_million_in=Decimal("0.33") * INR_PER_USD,
    inr_per_million_out=Decimal("0.71") * INR_PER_USD,
    body=partial(
        _body,
        "openai/gpt-oss-120b",
        # This model always reasons, so its limit leaves room for that.
        {
            "reasoning_effort": "low",
            "include_reasoning": False,
            "temperature": 0,
            "max_completion_tokens": 1024,
        },
    ),
    read=_read,
)
