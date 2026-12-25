"""The approaches we compare, and the wire to the LLM, where every request can be seen.

The services are the product's own. Only the HTTP transport can be exchanged, so a stand-in
model gets exactly the request that a real one would get.
"""

import json
import os
from collections.abc import AsyncIterator, Callable, Mapping
from contextlib import asynccontextmanager
from dataclasses import dataclass, field, replace
from typing import Any, Literal

import httpx

from evals.played import LlmRequest
from secondknock.config import Settings
from secondknock.contracts import Intent, Understanding
from secondknock.safety.guard import UnsafeOutbound
from secondknock.understanding import pipeline
from secondknock.understanding.address import must_stay_local
from secondknock.understanding.llm import LlmProvider, make_provider
from secondknock.understanding.llm_answer import NOT_UNDERSTOOD
from secondknock.understanding.llm_ledger import LlmCall, LlmLedger
from secondknock.understanding.pipeline import MessageContext
from secondknock.understanding.rules import understand_by_rules

type Service = Literal["none", "groq", "sarvam", "clef"]
# Gets the user part of a request and returns the label form, or None for an HTTP error.
type StandIn = Callable[[Mapping[str, str]], Mapping[str, Any] | None]

_KEYS: Mapping[Service, tuple[str, ...]] = {
    "none": (),
    "groq": ("GROQ_API_KEY",),
    "sarvam": ("SARVAM_API_KEY",),
    "clef": ("CLOUDFLARE_ACCOUNT_ID", "CLOUDFLARE_API_TOKEN"),
}
# Data retention is not confirmed for our accounts there, so they get only our own texts.
_ONLY_OUR_TEXTS: frozenset[Service] = frozenset({"sarvam", "clef"})


@dataclass(frozen=True, slots=True)
class Approach:
    slug: str
    name: str
    service: Service = "none"
    # The rules are left out, except for STOP and for messages that may hold an address: these
    # never leave our server, whatever the approach.
    llm_reads_everything: bool = False


RULES = Approach("rules", "rules only")
RULES_LLM = Approach("rules-llm", "rules + LLM", "groq")
LLM_ALL = Approach("llm-all", "LLM understands everything, code decides", "groq", True)
RULES_SECOND = Approach("rules-second-llm", "rules + second LLM", "sarvam")
RULES_CLEF = Approach("rules-clef", "rules + decision model", "clef")
APPROACHES = (RULES, RULES_LLM, LLM_ALL, RULES_SECOND, RULES_CLEF)


def why_not_measured(
    approach: Approach, set_name: str, *, calls_allowed: bool, env: Mapping[str, str] = os.environ
) -> str | None:
    """None if it can be measured now. Otherwise the reason, for the report."""
    if approach.service == "none":
        return None
    if approach.service in _ONLY_OUR_TEXTS and set_name.startswith("Set A"):
        return "the client's conversations are not sent to this service"
    for key in _KEYS[approach.service]:
        if not env.get(key, "").strip():
            return f"{key} is not set"
    if not calls_allowed:
        return "calls to outside services need --allow-llm-calls"
    return None


class CallsUsedUp(Exception):
    """The number of calls that this run may make is reached."""


@dataclass
class Wire(httpx.AsyncBaseTransport):
    """Counts and remembers every request to the LLM, and stops at a fixed number."""

    inner: httpx.AsyncBaseTransport
    most_calls: int
    calls: int = 0
    seen: list[LlmRequest] = field(default_factory=list)

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        if self.calls >= self.most_calls:
            raise CallsUsedUp
        self.calls += 1
        self.seen.append(LlmRequest(" \n ".join(_data_in(request).values())))
        return await self.inner.handle_async_request(request)

    async def aclose(self) -> None:
        await self.inner.aclose()


def _data_in(request: httpx.Request) -> Mapping[str, str]:
    """The customer's part of a request: the rest is the same every time."""
    body = json.loads(request.content)
    found: Mapping[str, str] = (
        body["state"] if "state" in body else json.loads(body["messages"][-1]["content"])
    )
    return found


def answering(stand_in: StandIn) -> httpx.MockTransport:
    """A chat model on this computer. For tests and for the privacy drill, never for accuracy."""

    def handle(request: httpx.Request) -> httpx.Response:
        form = stand_in(_data_in(request))
        if form is None:
            return httpx.Response(400)
        usage = {"prompt_tokens": 800, "completion_tokens": 50}
        message = {"role": "assistant", "content": json.dumps(form)}
        return httpx.Response(200, json={"choices": [{"message": message}], "usage": usage})

    return httpx.MockTransport(handle)


def understands_nothing(user: Mapping[str, str]) -> Mapping[str, Any]:
    return label("unknown", needs_clarification=True)


def calls_all_off_topic(user: Mapping[str, str]) -> Mapping[str, Any]:
    """Keeps a conversation going. After three messages that nobody understands, a person takes
    over, and the rest would never be sent."""
    return label("off_topic")


def label(*intents: str, **more: Any) -> dict[str, Any]:
    """A complete label form, as a model must return it."""
    return {
        "intents": list(intents),
        "day": None,
        "slot": None,
        "only_about_the_past": False,
        "needs_clarification": False,
        "date": None,
        "asks": None,
    } | more


@asynccontextmanager
async def open_llm(
    approach: Approach, settings: Settings, most_calls: int, stand_in: StandIn | None
) -> AsyncIterator[tuple[LlmProvider, Wire]]:
    inner = answering(stand_in) if stand_in else httpx.AsyncHTTPTransport()
    wire = Wire(inner, most_calls)
    chosen = settings.model_dump() | {"llm_provider": approach.service}
    for key in _KEYS[approach.service]:
        chosen[key.lower()] = "stand-in" if stand_in else os.environ.get(key, "")
    async with httpx.AsyncClient(transport=wire, trust_env=False) as client:
        yield make_provider(Settings.model_validate(chosen), client), wire


# --- the approach in which the LLM reads everything ------------------------------------------


@dataclass
class _Listening:
    """Passes everything on to the real ledger, and keeps the last form the LLM filled in."""

    ledger: LlmLedger
    form: Mapping[str, Any] | None = None

    async def take(self) -> bool:
        return await self.ledger.take()

    async def record(self, call: LlmCall) -> None:
        self.form = call.answer
        await self.ledger.record(call)


async def llm_reads_everything(
    text: str, context: MessageContext, provider: LlmProvider, ledger: LlmLedger
) -> Understanding:
    """Takes the place of `understand` in the engine.

    The product never lets an LLM say yes for a customer. Without that power this approach could
    not book anything, so here, and only here, a yes that the LLM read counts.
    """
    rules = understand_by_rules(text, context.expecting_address, context.today)
    if Intent.OPT_OUT in rules.intents or must_stay_local(text, context.expecting_address):
        return rules
    listening = _Listening(ledger)
    try:
        # The product's own way to mask, check and ask. It is not repeated here, because a copy
        # could be less careful than the original.
        answer = await pipeline._ask_llm(text, context, provider, listening)
    except UnsafeOutbound:
        await provider.note_blocked(ledger)
        answer = NOT_UNDERSTOOD
    except Exception:
        answer = NOT_UNDERSTOOD
    form = listening.form
    if form and Intent.CONFIRM in form["intents"]:
        only_yes = set(form["intents"]) == {Intent.CONFIRM}
        answer = replace(
            answer,
            intents=(answer.intents - ({Intent.UNKNOWN} if only_yes else set())) | {Intent.CONFIRM},
            needs_clarification=form["needs_clarification"]
            if only_yes
            else answer.needs_clarification,
        )
    return replace(answer, language=rules.language)
