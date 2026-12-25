"""Clef gives a probability for every label. What we believe, and what becomes a question.

The replies here are written by hand from Cloudflare's schema: no network and no keys. They show
that our side reads them right, and nothing about how well the model understands customers.
"""

import asyncio
import json
from collections.abc import Mapping
from decimal import Decimal
from typing import Any

import httpx
import pytest

from secondknock.config import Settings
from secondknock.contracts import DayWord, Intent, Language, Question, Slot, Understanding
from secondknock.understanding.llm import LlmLimits, make_provider
from secondknock.understanding.llm_answer import NOT_UNDERSTOOD
from secondknock.understanding.llm_clef import LEANS, QUESTIONS, SURE
from secondknock.understanding.llm_ledger import CallBudget, LlmCall, MemoryLedger, Outcome

ACCOUNT = "0123456789abcdef" * 2
TOKEN = "canary-token-4471"
TEXT = "dabba phata hua tha, [NAME] ko pata hai"
ASKED = "Which day should we come?"
NAMED = [intent for intent in Intent if intent is not Intent.UNKNOWN]


def settings(account: str = ACCOUNT, token: str = TOKEN) -> Settings:
    return Settings.model_validate(
        {
            "database_url": "postgresql+asyncpg://localhost/x",
            "secret_key": "k" * 32,
            "tms_base_url": "https://tms.example",
            "llm_provider": "clef",
            "cloudflare_account_id": account,
            "cloudflare_api_token": token,
        }
    )


def picked(option: str, sure: float = 0.95) -> dict[str, Any]:
    return {
        "type": "choice",
        "choice": option,
        "probabilities": {option: sure, "rest": 1 - sure},
        "confidence": sure,
    }


def answers(
    likely: Mapping[Intent, float] | None = None,
    *,
    day: Any = None,
    slot: Any = None,
    asks: Any = None,
    past: float = 0.02,
    unclear: float = 0.05,
) -> dict[str, Any]:
    yes = {intent: 0.01 for intent in NAMED} | dict(likely or {})
    return {
        **{f"intent.{i.value}": {"type": "noul", "noul": p} for i, p in yes.items()},
        "day": day or picked("none"),
        "slot": slot or picked("none"),
        "asks": asks or picked("none"),
        "past": {"type": "noul", "noul": past},
        "unclear": {"type": "noul", "noul": unclear},
    }


def reply(given: Mapping[str, Any], **more: Any) -> dict[str, Any]:
    usage = {"input_tokens": 1500, "output_tokens": 20}
    return {"model": "clef", "answers": given, "usage": usage} | more


def ask(content: Any, status: int = 200) -> tuple[Understanding, LlmCall, httpx.Request]:
    requests: list[httpx.Request] = []
    ledger = MemoryLedger(CallBudget(1))

    def handle(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        body = content if isinstance(content, bytes) else json.dumps(content).encode()
        return httpx.Response(status, content=body)

    async def go() -> Understanding:
        async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
            model = make_provider(settings(), client, LlmLimits(5, 0))
            return await model.extract(TEXT, ASKED, Language.HINGLISH, ledger)

    answer = asyncio.run(go())
    return answer, ledger.calls[0], requests[0]


# --- the request ----------------------------------------------------------------------


def test_the_request() -> None:
    _, _, request = ask(reply(answers()))
    assert (request.method, str(request.url)) == (
        "POST",
        f"https://api.cloudflare.com/client/v4/accounts/{ACCOUNT}/ai/run/@cf/cloudflare/clef",
    )
    assert request.headers["authorization"] == f"Bearer {TOKEN}"
    body = json.loads(request.content)
    assert set(body) == {"model", "state", "questions"}
    assert body["model"] == "clef"
    # The customer's words are data beside the questions, never a part of one.
    assert body["state"] == {
        "question": ASKED,
        "conversation_language": "hinglish",
        "customer_message": TEXT,
    }
    assert TEXT not in json.dumps(body["questions"])


def test_every_label_of_our_form_can_be_answered() -> None:
    def options(name: str) -> set[str]:
        question: Any = QUESTIONS[name]
        return set(question["criteria"])

    assert len(QUESTIONS) <= 64  # Cloudflare's limit
    assert {name for name in QUESTIONS if name.startswith("intent.")} == {
        f"intent.{intent.value}" for intent in NAMED
    }
    assert options("day") == {day.value for day in DayWord} | {"another_day", "none"}
    assert options("slot") == {slot.value for slot in Slot} | {"none"}
    assert options("asks") == {question.value for question in Question} | {"none"}


# --- from probabilities to a meaning --------------------------------------------------


def test_a_clear_wish_for_a_delivery() -> None:
    given = answers({Intent.RESCHEDULE: 0.97}, day=picked("tomorrow"), slot=picked("evening"))
    answer, call, _ = ask(reply(given))
    assert answer == Understanding(
        intents=frozenset({Intent.RESCHEDULE}),
        source="llm",
        day=DayWord.TOMORROW,
        slot=Slot.EVENING,
    )
    assert (call.provider, call.model, call.outcome) == ("clef", "@cf/cloudflare/clef", Outcome.OK)
    # 1,500 tokens x $0.24 for a million x 92.9061 rupees. The answer costs nothing.
    assert (call.tokens_in, call.tokens_out, call.cost_inr) == (1500, 20, Decimal("0.033446"))


def test_the_reply_may_be_wrapped_as_in_other_calls_to_cloudflare() -> None:
    bare = reply(answers({Intent.CANCEL: 0.9}))
    wrapped = {"result": bare, "success": True, "errors": [], "messages": []}
    assert ask(wrapped)[0] == ask(bare)[0]
    assert ask(wrapped)[1].tokens_in == 1500


@pytest.mark.parametrize(
    ("probability", "believed", "asks_again"),
    [
        (0.0, False, False),
        (LEANS - 0.01, False, False),
        (LEANS, False, True),
        (SURE - 0.01, False, True),
        (SURE, True, False),
        (1.0, True, False),
    ],
)
def test_only_a_sure_label_counts_and_a_doubt_asks_again(
    probability: float, believed: bool, asks_again: bool
) -> None:
    given = answers({Intent.OFF_TOPIC: 0.9, Intent.PREPAID: probability})
    answer, _, _ = ask(reply(given))
    assert (Intent.PREPAID in answer.intents) is believed
    assert answer.needs_clarification is asks_again


@pytest.mark.parametrize("probability", [LEANS, SURE, 1.0])
def test_a_likely_stop_goes_to_a_person(probability: float) -> None:
    answer, _, _ = ask(reply(answers({Intent.OPT_OUT: probability})))
    assert Intent.HUMAN in answer.intents
    assert Intent.OPT_OUT not in answer.intents


@pytest.mark.parametrize("probability", [0.5, 0.7, 1.0])
def test_it_can_never_say_yes_for_a_customer(probability: float) -> None:
    answer, _, _ = ask(reply(answers({Intent.CONFIRM: probability})))
    assert Intent.CONFIRM not in answer.intents


def test_it_can_support_a_yes_that_our_rules_find_likely() -> None:
    assert ask(reply(answers({Intent.CONFIRM: 0.9})))[0].llm_calls_it_a_yes
    assert not ask(reply(answers({Intent.CONFIRM: 0.6})))[0].llm_calls_it_a_yes
    assert not ask(reply(answers({Intent.CONFIRM: 0.9, Intent.DENY: 0.6})))[0].llm_calls_it_a_yes


@pytest.mark.parametrize("day", [picked("tomorrow", 0.6), picked("another_day")])
def test_a_day_that_is_not_sure_is_asked_again(day: dict[str, Any]) -> None:
    answer, _, _ = ask(reply(answers({Intent.RESCHEDULE: 0.9}, day=day)))
    assert (answer.day, answer.on_date, answer.needs_clarification) == (None, None, True)


def test_a_day_that_is_over_is_no_wish() -> None:
    given = answers({Intent.ATTEMPT_DISPUTED: 0.9}, day=picked("tomorrow"), past=0.8)
    answer, _, _ = ask(reply(given))
    assert answer.intents == {Intent.ATTEMPT_DISPUTED}
    assert answer.day is None


def test_a_question_of_the_customer() -> None:
    answer, _, _ = ask(reply(answers(asks=picked("amount"))))
    assert (answer.question, answer.needs_clarification) == (Question.AMOUNT, False)
    # If it is not sure which question it is, we know nothing, and ask.
    assert ask(reply(answers(asks=picked("amount", 0.6))))[0].needs_clarification


def test_nothing_that_fits_is_not_understood() -> None:
    assert ask(reply(answers()))[0] == NOT_UNDERSTOOD


# --- replies that we cannot use -------------------------------------------------------


def without(name: str) -> dict[str, Any]:
    given = answers()
    del given[name]
    return given


@pytest.mark.parametrize(
    "given",
    [
        {},
        without("intent.opt_out"),
        without("day"),
        without("unclear"),
        answers({Intent.CANCEL: 1.5}),
        answers({Intent.CANCEL: -0.1}),
        answers(day=picked("someday")),
        answers(slot=picked("midnight")),
        answers(asks=picked("why")),
        answers(day={"type": "choice", "choice": "monday", "probabilities": {}}),
        answers(day={"type": "noul", "noul": 1}),
        answers() | {"past": {"type": "noul", "noul": "yes"}},
    ],
)
def test_an_answer_that_breaks_the_form_is_not_understood(given: dict[str, Any]) -> None:
    answer, call, _ = ask(reply(given))
    assert answer == NOT_UNDERSTOOD
    # It costs the same.
    assert (call.outcome, call.answer, call.tokens_in) == (Outcome.INVALID, None, 1500)


@pytest.mark.parametrize(
    "content",
    [
        b"",
        b"\xff\xfe",
        b"<html>down</html>",
        [],
        {"result": None, "success": False},
        {"answers": 1},
    ],
)
def test_a_reply_without_an_answer_is_not_understood(content: Any) -> None:
    answer, call, _ = ask(content)
    assert (answer, call.outcome, call.cost_inr) == (NOT_UNDERSTOOD, Outcome.INVALID, Decimal(0))


@pytest.mark.parametrize("usage", [None, {}, "many", {"input_tokens": -1, "output_tokens": 0}])
def test_strange_token_counts_do_not_spoil_a_good_answer(usage: Any) -> None:
    answer, call, _ = ask(reply(answers({Intent.CANCEL: 0.9}), usage=usage))
    assert answer.intents == {Intent.CANCEL}
    assert (call.tokens_in, call.cost_inr) == (0, Decimal(0))


# --- settings -------------------------------------------------------------------------


@pytest.mark.parametrize("account", ["", "abc", ACCOUNT.upper(), f"{ACCOUNT}/..", f"{ACCOUNT}\n"])
def test_a_wrong_account_id_is_found_at_start_up_and_not_shown(account: str) -> None:
    with pytest.raises(ValueError, match="CLOUDFLARE_ACCOUNT_ID must be") as error:
        make_provider(settings(account), httpx.AsyncClient())
    assert not account or account not in str(error.value)


def test_a_missing_token_is_found_at_start_up() -> None:
    with pytest.raises(ValueError, match="clef, but its API key is empty"):
        make_provider(settings(token=" "), httpx.AsyncClient())
