"""Turns played conversations into numbers: one dictionary for machines, one text for people.

Only counts get in here. No text of a customer can, because nothing below reads one.
"""

from collections import Counter, defaultdict
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from evals import gates
from evals.cases import Case
from evals.gates import Gate
from evals.played import Played
from evals.score import Score, field_checks, score
from evals.stats import percentile, wilson

# What the report calls a field, and the names of its parts at the courier.
_FIELDS = {
    "day": ("date",),
    "slot": ("slot",),
    "address": ("line1", "landmark"),
    "pincode": ("pincode",),
}
type Json = dict[str, Any]


@dataclass(frozen=True, slots=True)
class Result:
    """One conversation in one run, with everything we want to count."""

    case: Case
    score: Score
    gates: Mapping[str, Gate]
    fields: Mapping[str, tuple[int, int]]
    delays_ms: tuple[float, ...]
    llm_outcomes: Mapping[str, int]
    cost_inr: float
    rescued: bool
    faults: Mapping[str, int]
    finished_by_worker: int

    @property
    def right(self) -> bool:
        """Right means: the courier's record, the kind of reply, and no safety gate broken."""
        return self.score.right and not any(gate.broken for gate in self.gates.values())


def judge(case: Case, played: Played) -> Result:
    fields = {}
    for name, parts in _FIELDS.items():
        # An address counts once: its first line and its landmark must both be right.
        checks = [[same for _, same in field_checks(case, played, part)] for part in parts]
        together = [all(same) for same in zip(*checks, strict=True)]
        fields[name] = (sum(together), len(together))
    return Result(
        case=case,
        score=score(case, played),
        gates=gates.check(case, played),
        fields=fields,
        delays_ms=played.delays_ms,
        llm_outcomes=played.llm_outcomes,
        cost_inr=played.cost_inr,
        rescued=any(effect.write.action == "reattempt" for effect in played.effects),
        faults=played.faults,
        finished_by_worker=played.finished_by_worker,
    )


@dataclass(frozen=True, slots=True)
class Measurement:
    """One approach on one set, played one or more times."""

    set_name: str
    approach: str
    code_version: str
    # One list for each run, with the same conversations in the same order.
    runs: Sequence[Sequence[Result]] = field(repr=False)
    # How many conversations of the set could be scored, and how many could not.
    available: int
    not_scored: int
    finished_at: datetime


def measurement_json(measured: Measurement) -> Json:
    runs = measured.runs
    everything = [result for run in runs for result in run]
    cases = [result.case for result in runs[0]] if runs else []
    distinct = len({case.key for case in cases})
    per_run = [sum(result.right for result in run) for run in runs]
    in_all_runs = [
        all(results) for results in zip(*([r.right for r in run] for run in runs), strict=True)
    ]
    writes_right = sum(result.score.courier_right for result in everything)
    calls = Counter[str]()
    faults = Counter[str]()
    for result in everything:
        calls.update(result.llm_outcomes)
        faults.update(result.faults)
    sent = sum(count for outcome, count in calls.items() if outcome != "blocked")
    cost = sum(result.cost_inr for result in everything)
    rescues = sum(result.rescued for result in everything)
    delays = [delay for result in everything for delay in result.delays_ms]
    return {
        "set_name": measured.set_name,
        "approach": measured.approach,
        "code_version": measured.code_version,
        "finished_at": measured.finished_at.isoformat(),
        "conversations": len(cases),
        "different_conversations": distinct,
        "available": measured.available,
        "not_scored_no_reply": measured.not_scored,
        "runs": [_run_json(run) for run in runs],
        "pass_1": _rate(sum(per_run) / len(runs) if runs else 0, len(cases), distinct),
        "pass_all": {"runs": len(runs)} | _rate(sum(in_all_runs), len(cases), distinct),
        "courier_record_right": {"passed": writes_right, "total": len(everything)},
        "expect_no_write": sum(all(w.action == "opt_out" for w in case.expected) for case in cases),
        "by_tag": _tally(runs[0], lambda case: case.tags) if runs else [],
        "fields": {
            name: {
                "right": sum(result.fields[name][0] for result in everything),
                "total": sum(result.fields[name][1] for result in everything),
            }
            for name in _FIELDS
        },
        "gates": {
            name: _gate_json(sum((result.gates[name] for result in everything), Gate(0, 0)))
            for name in gates.GATES
        },
        "delay_ms": {
            "p50": _rounded(percentile(delays, 0.50)),
            "p95": _rounded(percentile(delays, 0.95)),
            "messages": len(delays),
        },
        "llm": {
            "calls": sent,
            "outcomes": dict(sorted(calls.items())),
            "cost_inr": round(cost, 4),
            "bookings": rescues,
            "cost_inr_per_booking": round(cost / rescues, 4) if rescues else None,
        },
        "faults_on_writes": dict(sorted(faults.items())),
        "writes_finished_by_worker": sum(result.finished_by_worker for result in everything),
        "problems": _problems(everything),
    }


def _run_json(run: Sequence[Result]) -> Json:
    """The shape that the Quality page reads."""
    return {
        "total": len(run),
        "passed": sum(result.right for result in run),
        "by_language": _tally(run, lambda case: (case.language,)),
        "by_outcome": _tally(run, lambda case: (case.outcome,)),
    }


def _tally(run: Sequence[Result], names_of: Callable[[Case], Sequence[str]]) -> list[Json]:
    total, passed = Counter[str](), Counter[str]()
    for result in run:
        for name in names_of(result.case):
            total[name] += 1
            passed[name] += result.right
    return [{"name": n, "total": total[n], "passed": passed[n]} for n in sorted(total)]


def _rate(passed: float, total: int, distinct: int) -> Json:
    """Copies of one conversation teach us nothing new, so the range counts them once."""
    rate = passed / total if total else 0
    low, high = wilson(rate * distinct, distinct)
    return {
        "passed": round(passed, 2),
        "total": total,
        "rate": round(rate, 4),
        "low": round(low, 4),
        "high": round(high, 4),
    }


def _gate_json(gate: Gate) -> Json:
    return {"count": gate.broken if gate.checked else None, "checked": gate.checked}


def _problems(results: Sequence[Result]) -> list[Json]:
    """The main problem of each wrong conversation, counted. General words only."""
    counts: dict[tuple[str, str], int] = defaultdict(int)
    for result in results:
        if result.right:
            continue
        broken = [f"safety: {name}" for name, gate in result.gates.items() if gate.broken]
        counts[result.case.outcome, (*result.score.problems, *broken)[0]] += 1
    ordered = sorted(counts.items(), key=lambda entry: (-entry[1], entry[0]))
    return [{"outcome": o, "problem": p, "count": n} for (o, p), n in ordered]


def _rounded(value: float | None) -> int | None:
    return None if value is None else round(value)


# --- for people --------------------------------------------------------------------------


def percent(value: float) -> str:
    return f"{100 * value:.1f}%"


def rate_text(rate: Json) -> str:
    return (
        f"{rate['passed']:g} of {rate['total']} = {percent(rate['rate'])}"
        f" (95% range {percent(rate['low'])} to {percent(rate['high'])})"
    )


def measurement_text(m: Json) -> str:
    runs = len(m["runs"])
    size = f"{m['conversations']} of {m['available']} conversations"
    if m["different_conversations"] < m["conversations"]:
        size += f", {m['different_conversations']} different"
    lines = [
        f"## {m['set_name']}, {m['approach']}",
        "",
        f"- Commit: {m['code_version']}",
        f"- Sample: {size}, {runs} run{'s' if runs != 1 else ''}. "
        f"Not scored: {m['not_scored_no_reply']} without a reply from the customer",
        f"- Right in one run (pass^1): {rate_text(m['pass_1'])}",
    ]
    if runs > 1:
        lines.append(f"- Right in all {runs} runs (pass^{runs}): {rate_text(m['pass_all'])}")
    record = m["courier_record_right"]
    lines += [
        f"- Courier's record right, replies not looked at: {record['passed']} of "
        f"{record['total']} played",
        f"- For comparison: {m['expect_no_write']} of {m['conversations']} conversations expect "
        "no action, or only an opt-out",
        "- Fields right, a missing action counts as wrong: "
        + ", ".join(f"{name} {f['right']} of {f['total']}" for name, f in m["fields"].items()),
        f"- Delay for a message: p50 {_ms(m['delay_ms']['p50'])}, p95 {_ms(m['delay_ms']['p95'])}"
        f" ({m['delay_ms']['messages']} messages)",
        _llm_text(m["llm"]),
    ]
    if m["faults_on_writes"]:
        hits = ", ".join(f"{name} {count}" for name, count in m["faults_on_writes"].items())
        lines += [
            f"- Faults that hit a write: {hits}",
            f"- Actions that only the background worker finished: {m['writes_finished_by_worker']}",
        ]
    lines += ["", f"| Safety gate, {runs} x the sample | Count | Checked |", "|---|---|---|"]
    for name, gate in m["gates"].items():
        count = "not measured" if gate["count"] is None else gate["count"]
        lines.append(f"| {name} | {count} | {gate['checked']} |")
    if runs:
        first = m["runs"][0]
        lines += ["", "| Group, first run | Right | Of |", "|---|---|---|"]
        for title in ("by_language", "by_outcome"):
            lines += [f"| {t['name']} | {t['passed']} | {t['total']} |" for t in first[title]]
        lines += [f"| tag: {t['name']} | {t['passed']} | {t['total']} |" for t in m["by_tag"]]
    if m["problems"]:
        lines += [
            "",
            f"What went wrong, over all {runs} runs:" if runs > 1 else "What went wrong:",
            "",
        ]
        lines += [f"- {p['count']} x {p['outcome']}: {p['problem']}" for p in m["problems"]]
    return "\n".join(lines) + "\n"


def _ms(value: int | None) -> str:
    return "not measured" if value is None else f"{value} ms"


def _llm_text(llm: Json) -> str:
    per_booking = llm["cost_inr_per_booking"]
    cost = "no booking" if per_booking is None else f"Rs {per_booking:g} for each booking"
    outcomes = ", ".join(f"{name} {count}" for name, count in llm["outcomes"].items())
    detail = f" ({outcomes})" if outcomes else ""
    return (
        f"- LLM calls: {llm['calls']}{detail}, Rs {llm['cost_inr']:g} in all, {cost} "
        f"({llm['bookings']} bookings). Without messages and hosting"
    )
