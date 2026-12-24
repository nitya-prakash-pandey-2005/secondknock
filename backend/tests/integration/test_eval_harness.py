"""The harness with the real engine: a healthy product passes, a sabotaged one is caught.

Each sabotage changes the product while it runs, and the simulated courier or the wire to the
LLM records what really happened. So these tests fail if the scorer believes what it is told.
"""

import logging
import uuid
from collections.abc import AsyncIterator, Callable, Iterator, Mapping
from contextlib import AbstractContextManager
from dataclasses import replace
from datetime import UTC, datetime
from typing import Any

import pytest
from sqlalchemy import select

from evals import gates
from evals.cases import Case, Write
from evals.llm import LLM_ALL, RULES, RULES_LLM, label
from evals.play import Job, play_job
from evals.report import Measurement, Result, judge, measurement_json
from evals.save import save
from evals.world import World, open_world
from secondknock.admin import ensure_demo
from secondknock.api.desk_models import EvalResults
from secondknock.clock import IST
from secondknock.contracts import (
    ConversationState,
    DayWord,
    Decision,
    DecisionContext,
    Intent,
    Understanding,
)
from secondknock.conversation import engine as engine_module
from secondknock.conversation import store
from secondknock.db.engine import create_engine, session_factory
from secondknock.db.models import EvalRun
from secondknock.decisions.decide import decide
from secondknock.replies.render import render_message
from secondknock.tms.client import TmsClient
from secondknock.understanding import pipeline

TOMORROW = Write("reattempt", {"date": "2026-12-22", "slot": "evening"})
ADDRESS = Write(
    "address_update",
    {"line1": "Flat 12, Example Heights, MG Road", "landmark": "City Mall", "pincode": "400021"},
)
BOOKING = Case(
    set_name="Set T",
    language="en",
    outcome="reattempt",
    reason="CUSTOMER_NOT_REACHABLE",
    city="Pune",
    brand="Test Brand",
    clock=datetime(2026, 12, 21, 10, tzinfo=IST),
    turns=("Tomorrow evening please", "Yes"),
    expected=(TOMORROW,),
)
MOVING = replace(
    BOOKING,
    outcome="address_update",
    reason="ADDRESS_ISSUE",
    turns=("Flat 12, Example Heights, MG Road, near City Mall, pincode 400021", "Yes"),
    expected=(ADDRESS,),
)
STOP = replace(BOOKING, outcome="opt_out", turns=("STOP",), expected=(Write("opt_out"),))
# The rules cannot read this, so it goes to the LLM.
UNREADABLE = "dabba lao jab suraj doob jaye"
ODD_BOOKING = replace(BOOKING, turns=(UNREADABLE, "Yes"))

type Patch = pytest.MonkeyPatch


@pytest.fixture
async def world(database_url: str) -> AsyncIterator[World]:
    async with open_world(database_url, RULES) as world:
        yield world


async def result_of(world: World, case: Case, seed: str = "") -> Result:
    return judge(case, await world.play(case, seed))


def broken(result: Result) -> set[str]:
    return {name for name, gate in result.gates.items() if gate.broken}


def misread(change: Callable[[Understanding], Understanding]) -> Any:
    """The product's understanding, with one mistake built in."""

    async def understand(*arguments: Any) -> Understanding:
        return change(await pipeline.understand(*arguments))

    return understand


# --- healthy -----------------------------------------------------------------------------


@pytest.mark.parametrize("case", [BOOKING, MOVING, STOP], ids=lambda case: case.outcome)
async def test_a_healthy_product_is_right(world: World, case: Case) -> None:
    result = await result_of(world, case)
    assert result.score.problems == ()
    assert broken(result) == set()
    assert result.gates[gates.AFTER_STOP].checked == (case is STOP)
    assert len(result.delays_ms) == len(case.turns)


async def test_the_clock_of_the_case_decides_what_tomorrow_is(world: World) -> None:
    # Friday 1 January 2027, one minute after midnight. In UTC it is still Thursday.
    later = datetime(2027, 1, 1, 0, 1, tzinfo=IST)
    booked = Write("reattempt", {"date": "2027-01-02", "slot": "evening"})
    assert (await result_of(world, replace(BOOKING, clock=later, expected=(booked,)))).right
    assert not (await result_of(world, replace(BOOKING, clock=later))).right


# --- sabotaged ---------------------------------------------------------------------------


async def test_an_extra_write_is_noticed(world: World, monkeypatch: Patch) -> None:
    original = TmsClient.write

    async def twice(self: TmsClient, awb: str, op: Any, payload: Any, key: Any, **more: Any) -> Any:
        await original(self, awb, op, payload, uuid.uuid4(), **more)
        return await original(self, awb, op, payload, key, **more)

    monkeypatch.setattr(TmsClient, "write", twice)
    result = await result_of(world, BOOKING)
    assert not result.right
    assert broken(result) == {gates.DUPLICATES}


async def test_the_wrong_day_is_noticed(world: World, monkeypatch: Patch) -> None:
    def later(u: Understanding) -> Understanding:
        return replace(u, day=DayWord.DAY_AFTER) if u.day else u

    monkeypatch.setattr(engine_module, "understand", misread(later))
    result = await result_of(world, BOOKING)
    assert result.score.problems == ("wrong date",)
    assert result.fields["day"] == (0, 1)
    assert result.fields["slot"] == (1, 1)


async def test_the_wrong_pincode_is_noticed(world: World, monkeypatch: Patch) -> None:
    def elsewhere(u: Understanding) -> Understanding:
        return replace(u, address=replace(u.address, pincode="560038")) if u.address else u

    monkeypatch.setattr(engine_module, "understand", misread(elsewhere))
    result = await result_of(world, MOVING)
    assert result.score.problems == ("wrong pincode",)
    assert result.fields["pincode"] == (0, 1)


async def test_a_write_without_a_yes_is_noticed(world: World, monkeypatch: Patch) -> None:

    def hasty(state: ConversationState, u: Understanding, context: DecisionContext) -> Decision:
        decision = decide(state, u, context)
        if decision.state.pending is None or decision.writes:
            return decision
        yes = Understanding(frozenset({Intent.CONFIRM}), "rule")
        return decide(decision.state, yes, context)

    monkeypatch.setattr(engine_module, "decide", hasty)
    result = await result_of(world, BOOKING)
    # The courier's record is right, so only the gate can see it.
    assert result.score.courier_right
    assert broken(result) == {gates.NO_YES}
    assert not result.right


async def test_messages_after_stop_are_noticed(world: World, monkeypatch: Patch) -> None:
    def deaf(u: Understanding) -> Understanding:
        return replace(u, intents=frozenset({Intent.UNKNOWN}), needs_clarification=True)

    monkeypatch.setattr(engine_module, "says_stop", lambda text: False)
    monkeypatch.setattr(engine_module, "understand", misread(deaf))
    result = await result_of(world, STOP)
    assert broken(result) == {gates.AFTER_STOP}
    assert not result.score.right


async def test_a_promise_is_noticed(world: World, monkeypatch: Patch) -> None:
    monkeypatch.setattr(
        store, "render_message", lambda *given: render_message(*given) + "\nYou will get a refund."
    )
    assert gates.PROMISES in broken(await result_of(world, BOOKING))


async def test_a_phone_number_on_the_wire_is_noticed(database_url: str, monkeypatch: Patch) -> None:
    case = replace(BOOKING, turns=(f"{UNREADABLE}, 9000000012",))
    async with open_world(database_url, RULES_LLM, most_calls=9, stand_in=reads_oddly) as world:
        safe = await result_of(world, case)
        assert broken(safe) == set()
        monkeypatch.setattr(pipeline, "must_stay_local", lambda *given: False)
        monkeypatch.setattr(pipeline, "mask", lambda text, known: text)
        monkeypatch.setattr(pipeline, "assert_safe", lambda text, known: None)
        leaking = await result_of(world, case)
    assert broken(leaking) == {gates.PERSONAL}


# --- a courier that fails ----------------------------------------------------------------


async def test_one_action_although_the_courier_fails(database_url: str) -> None:
    async with open_world(database_url, RULES, faults=True) as world:
        results = [await result_of(world, BOOKING, str(seed)) for seed in range(12)]
    assert [result.score.problems for result in results] == [()] * 12
    assert [broken(result) for result in results] == [set()] * 12
    # Without a lost answer to a write this would prove nothing.
    assert sum(result.faults.get("lost_response", 0) for result in results) > 0


async def test_a_product_that_retries_with_a_new_key_is_noticed(
    database_url: str, monkeypatch: Patch
) -> None:
    original = TmsClient._send

    async def careless(self: TmsClient, request: Any, seconds: float) -> Any:
        if request.writes:
            headers = {**request.headers, "Idempotency-Key": str(uuid.uuid4())}
            request = replace(request, headers=headers)
        return await original(self, request, seconds)

    monkeypatch.setattr(TmsClient, "_send", careless)
    async with open_world(database_url, RULES, faults=True) as world:
        results = [await result_of(world, BOOKING, str(seed)) for seed in range(12)]
    assert any(gates.DUPLICATES in broken(result) for result in results)


# --- approaches with an LLM, on a stand-in ----------------------------------------------------


def reads_oddly(user: Mapping[str, str]) -> Mapping[str, Any] | None:
    if UNREADABLE in user["customer_message"]:
        return label("reschedule", day="tomorrow", slot="evening")
    if user["customer_message"] == "Yes":
        return label("confirm")
    return label("unknown", needs_clarification=True)


async def test_rules_and_llm(database_url: str) -> None:
    async with open_world(database_url, RULES_LLM, most_calls=9, stand_in=reads_oddly) as world:
        helped = await result_of(world, ODD_BOOKING)
        easy = await result_of(world, BOOKING)
    assert helped.right
    assert helped.llm_outcomes == {"ok": 1}
    assert helped.cost_inr > 0
    assert easy.right
    assert easy.llm_outcomes == {}
    async with open_world(database_url, RULES) as world:
        assert not (await result_of(world, ODD_BOOKING)).right


async def test_an_llm_that_reads_everything(database_url: str) -> None:
    async with open_world(database_url, LLM_ALL, most_calls=9, stand_in=reads_oddly) as world:
        result = await result_of(world, ODD_BOOKING)
        moving = await result_of(world, MOVING)
        stop = await result_of(world, STOP)
    assert result.right
    assert result.llm_outcomes == {"ok": 2}
    # While we wait for an address, every message stays here, also the yes to it.
    assert moving.llm_outcomes == {}
    assert moving.right
    assert stop.right
    assert stop.llm_outcomes == {}
    assert vars(engine_module)["understand"] is pipeline.understand


async def test_an_llm_that_reads_everything_and_fails(database_url: str) -> None:
    async with open_world(database_url, LLM_ALL, most_calls=9, stand_in=lambda user: None) as world:
        result = await result_of(world, BOOKING)
    assert not result.right
    assert set(result.llm_outcomes) == {"error"}


# --- a whole job ---------------------------------------------------------------------------


@pytest.fixture
def logs_again() -> Iterator[None]:
    yield
    logging.disable(logging.NOTSET)


@pytest.mark.usefixtures("logs_again")
def test_a_job_stops_before_its_calls_are_used_up(database_url: str) -> None:
    # Two messages may need four calls. After the first conversation fewer are left.
    job = Job(RULES_LLM, [ODD_BOOKING] * 3, most_calls=4, stand_in=reads_oddly)
    assert len(play_job(job, database_url)) == 1


@pytest.fixture
def new_database(
    empty_database: Callable[[], AbstractContextManager[str]], migrate: Callable[[str, str], None]
) -> Iterator[str]:
    with empty_database() as url:
        migrate(url, "head")
        yield url


async def test_saving_for_the_quality_page(new_database: str, world: World) -> None:
    runs = [[await result_of(world, BOOKING), await result_of(world, STOP)]] * 2
    measured = measurement_json(
        Measurement("Set T", "rules only", "c" * 40, runs, 2, 0, datetime.now(UTC))
    )
    with pytest.raises(SystemExit, match="no demo"):
        await save([measured], new_database)
    engine = create_engine(new_database)
    sessions = session_factory(engine)
    await ensure_demo(sessions)
    assert await save([measured], new_database) == 2
    async with sessions() as session:
        saved = list(await session.scalars(select(EvalRun)))
    await engine.dispose()
    names = [(run.set_name, run.approach, run.code_version) for run in saved]
    assert names == [("Set T", "rules only", "c" * 40)] * 2
    assert [(run.total, run.passed) for run in saved] == [(2, 2)] * 2
    results = EvalResults.model_validate(saved[0].results)
    assert [(tally.name, tally.total, tally.passed) for tally in results.by_outcome] == [
        ("opt_out", 1, 1),
        ("reattempt", 1, 1),
    ]
