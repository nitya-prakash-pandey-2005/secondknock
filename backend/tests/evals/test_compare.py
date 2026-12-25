"""Side by side: which conversations are paired, and what is said about approaches without a key."""

from dataclasses import replace
from datetime import UTC, datetime

import pytest

from evals.cases import Case
from evals.compare import compare, compare_json, compare_text
from evals.gates import GATES, Gate
from evals.llm import LLM_ALL, RULES, RULES_CLEF, RULES_LLM, RULES_SECOND, why_not_measured
from evals.play import Job
from evals.report import Json, Measurement, Result, measurement_json, measurement_text
from evals.run import Options, measure, skipped_text
from evals.score import Score

NOW = datetime(2026, 12, 24, 12, tzinfo=UTC)


def result(number: int, right: bool, **more: object) -> Result:
    case = Case("Set T", "en", "rto", "OTHER", "Pune", "Test", NOW, (f"secret {number}",), ())
    made = Result(
        case=case,
        score=Score(() if right else ("missing: rto",), right),
        gates=dict.fromkeys(GATES, Gate(0, 1)),
        fields=dict.fromkeys(("day", "slot", "address", "pincode"), (0, 0)),
        delays_ms=(10.0,),
        llm_outcomes={},
        cost_inr=0,
        rescued=False,
        faults={},
        finished_by_worker=0,
    )
    return replace(made, **more)  # type: ignore[arg-type]


def measured(*runs: list[Result], approach: str = "rules only") -> tuple[Json, list[list[Result]]]:
    content = Measurement("Set T", approach, "abc", runs, len(runs[0]), 0, NOW)
    return measurement_json(content), list(runs)


def run(*right: bool) -> list[Result]:
    return [result(number, value) for number, value in enumerate(right)]


def test_right_once_and_right_in_every_run() -> None:
    content, _ = measured(run(True, True, False, False), run(True, False, False, True))
    assert content["pass_1"]["passed"] == 2
    assert (content["pass_all"]["passed"], content["pass_all"]["runs"]) == (1, 2)
    assert [r["passed"] for r in content["runs"]] == [2, 2]
    assert content["runs"][0]["by_outcome"] == [{"name": "rto", "total": 4, "passed": 2}]
    assert content["problems"] == [{"outcome": "rto", "problem": "missing: rto", "count": 4}]


def test_copies_of_one_conversation_do_not_make_us_surer() -> None:
    copies, _ = measured([result(1, True)] * 50)
    single, _ = measured([result(1, True)])
    assert copies["different_conversations"] == 1
    assert copies["pass_1"]["low"] == single["pass_1"]["low"]


def test_a_broken_gate_makes_a_conversation_wrong() -> None:
    harmful = result(1, True, gates=dict.fromkeys(GATES, Gate(0, 1)) | {"promises": Gate(1, 1)})
    content, _ = measured([harmful])
    assert content["pass_1"]["passed"] == 0
    assert content["gates"]["promises"] == {"count": 1, "checked": 1}
    assert content["problems"][0]["problem"] == "safety: promises"


def test_a_gate_that_was_never_tested_is_not_zero() -> None:
    idle = result(1, True, gates=dict.fromkeys(GATES, Gate(0, 0)))
    content, _ = measured([idle])
    assert content["gates"]["promises"]["count"] is None
    assert "| promises | not measured | 0 |" in measurement_text(content)


def test_no_text_of_a_customer_in_a_report() -> None:
    content, _ = measured(run(True, False))
    assert "secret" not in str(content) + measurement_text(content) + repr(result(1, True))


def test_pairs_are_the_same_conversations() -> None:
    # The second approach ran out of calls after three conversations.
    pair = compare([run(True, True, False, True)], [run(True, False, True)])
    assert pair["conversations"] == 3
    assert (pair["only_first_right"], pair["only_second_right"]) == (1, 1)
    with pytest.raises(ValueError, match="same conversations"):
        compare([run(True)], [[result(7, True)]])


def test_the_comparison_names_what_is_missing() -> None:
    skipped = [
        {"set_name": "Set T", "approach": RULES_LLM.name, "reason": "GROQ_API_KEY is not set"}
    ]
    alone = compare_text(compare_json([measured(run(True, False))], skipped))
    assert "rules + LLM: not measured, because GROQ_API_KEY is not set" in alone
    assert "a pair needs two approaches" in alone
    both = [measured(run(True, False)), measured(run(True, True), approach=RULES_LLM.name)]
    assert "rules + LLM against rules only, 2 conversations: +50.0 points" in compare_text(
        compare_json(both, [])
    )


def test_when_an_approach_is_not_measured() -> None:
    def why(approach: object, name: str, allowed: bool, **env: str) -> str | None:
        return why_not_measured(approach, name, calls_allowed=allowed, env=env)  # type: ignore[arg-type]

    assert why(RULES, "Set A", False) is None
    for approach in (RULES_LLM, LLM_ALL):
        assert why(approach, "Set B", True) == "GROQ_API_KEY is not set"
        assert why(approach, "Set B", True, GROQ_API_KEY=" ") == "GROQ_API_KEY is not set"
        assert "--allow-llm-calls" in str(why(approach, "Set B", False, GROQ_API_KEY="x"))
        assert why(approach, "Set A", True, GROQ_API_KEY="x") is None
    assert why(RULES_SECOND, "Set B", True) == "SARVAM_API_KEY is not set"
    assert why(RULES_SECOND, "Set B", True, SARVAM_API_KEY="x") is None
    # Whatever is allowed, the client's conversations never go there.
    assert "not sent" in str(why(RULES_SECOND, "Set A", True, SARVAM_API_KEY="x"))
    both = {"CLOUDFLARE_ACCOUNT_ID": "x", "CLOUDFLARE_API_TOKEN": "x"}
    assert why(RULES_CLEF, "Set B", True, **both) is None
    assert "not sent" in str(why(RULES_CLEF, "Set A", True, **both))
    for missing in both:
        assert why(RULES_CLEF, "Set B", True, **both | {missing: ""}) == f"{missing} is not set"
    assert "not measured" in skipped_text([{"set_name": "x", "approach": "y", "reason": "z"}])


def test_one_size_for_all_and_a_fair_share_of_the_calls(monkeypatch: pytest.MonkeyPatch) -> None:
    jobs: list[Job] = []

    def play(given: list[Job], server: str) -> list[list[Result]]:
        jobs.extend(given)
        # The LLM runs end early.
        return [run(*[True] * (25 if job.approach is RULES_LLM else 40)) for job in given]

    monkeypatch.setattr("evals.run.play_all", play)
    monkeypatch.setenv("GROQ_API_KEY", "x")
    monkeypatch.setenv("CODE_VERSION", "abc")
    monkeypatch.setenv("TEST_DATABASE_URL", "x")
    monkeypatch.delenv("SET_A_FILE", raising=False)
    options = Options(["a", "b"], 2, None, 1, False, llm_calls=90, calls_allowed=True)
    measured, skipped = measure([RULES, RULES_LLM], options)
    assert [(job.approach, len(job.cases), job.most_calls) for job in jobs] == [
        *[(RULES, 40, 0)] * 2,
        *[(RULES_LLM, 40, 45)] * 2,
    ]
    assert jobs[0].cases == jobs[-1].cases
    assert [content["conversations"] for content, _ in measured] == [40, 25]
    assert {content["set_name"] for content, _ in measured} == {"Set B (sample)"}
    assert [s["reason"] for s in skipped] == ["SET_A_FILE is not set"] * 2

    # Without a key the sample can be the whole set, because rules cost nothing.
    jobs.clear()
    monkeypatch.delenv("GROQ_API_KEY")
    measure([RULES, RULES_LLM], options)
    assert [len(job.cases) for job in jobs] == [296, 296]
