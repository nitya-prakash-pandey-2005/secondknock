"""Measure one approach on Set A and Set B. See README.md for what each number means.

python -m evals.run                      rules only, both sets, 4 runs
python -m evals.run --faults             the same, while the courier often fails
python -m evals.run --drill              does personal data reach an LLM? No real LLM is used
python -m evals.run --approach rules-llm --sample 40 --allow-llm-calls
"""

import argparse
import asyncio
import json
import os
import subprocess
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from evals import gates
from evals.cases import SET_B_FILE, Case, load, sample
from evals.llm import APPROACHES, RULES_LLM, Approach, why_not_measured
from evals.play import Job, play_all, server_from_environment
from evals.report import Json, Measurement, Result, measurement_json, measurement_text
from evals.save import product_database, save

REPORTS = Path(__file__).parent / "reports"
SET_NAMES = {"a": "Set A", "b": "Set B"}
# Of the 100 free calls a day, some are left for the live product.
LLM_CALLS = 90
LLM_SAMPLE = 40


@dataclass(frozen=True, slots=True)
class Options:
    sets: Sequence[str]
    runs: int
    size: int | None
    seed: int
    faults: bool
    llm_calls: int
    calls_allowed: bool


def add_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--sets", nargs="+", choices=SET_NAMES, default=list(SET_NAMES))
    parser.add_argument("--runs", type=int, default=4)
    parser.add_argument("--sample", type=int, help="play only this many of each set")
    parser.add_argument("--seed", type=int, default=1, help="decides which ones are played")
    parser.add_argument("--faults", action="store_true", help="the courier often fails")
    parser.add_argument("--llm-calls", type=int, default=LLM_CALLS, help="the most calls in all")
    parser.add_argument("--allow-llm-calls", action="store_true", help="use the real LLM service")
    parser.add_argument("--out", type=Path, default=REPORTS, help="folder for the report")
    parser.add_argument("--name", help="file name of the report")


def options_from(given: argparse.Namespace) -> Options:
    return Options(
        sets=given.sets,
        runs=given.runs,
        size=given.sample,
        seed=given.seed,
        faults=given.faults,
        llm_calls=given.llm_calls,
        calls_allowed=given.allow_llm_calls,
    )


def load_set(letter: str) -> list[Case] | None:
    """None if the file of Set A is not here."""
    if letter == "b":
        return load(SET_B_FILE, SET_NAMES[letter])
    path = os.environ.get("SET_A_FILE")
    return load(Path(path), SET_NAMES[letter]) if path else None


def measure(
    approaches: Sequence[Approach], options: Options
) -> tuple[list[tuple[Json, list[list[Result]]]], list[Json]]:
    """Play everything that can be played now. Also returns what cannot, with the reason."""
    planned: list[tuple[Approach, str, list[Case], list[Case]]] = []
    skipped: list[Json] = []
    for letter in options.sets:
        name, cases = SET_NAMES[letter], load_set(letter)
        for approach in approaches:
            reason = (
                "SET_A_FILE is not set"
                if cases is None
                else why_not_measured(approach, name, calls_allowed=options.calls_allowed)
            )
            if reason or cases is None:
                skipped.append({"set_name": name, "approach": approach.name, "reason": reason})
                continue
            scored = [case for case in cases if case.scored]
            size = options.size
            if size is None and any(a.service != "none" for a in approaches):
                size = LLM_SAMPLE
            planned.append((approach, name, cases, sample(scored, size, options.seed)))

    paid = sum(approach.service != "none" for approach, *_ in planned) * options.runs
    jobs = [
        Job(
            approach,
            cases,
            run=run,
            faults=options.faults,
            most_calls=options.llm_calls // paid if approach.service != "none" else 0,
        )
        for approach, _, _, cases in planned
        for run in range(1, options.runs + 1)
    ]
    played = play_all(jobs, server_from_environment()) if jobs else []
    measured = []
    for number, (approach, name, every, _) in enumerate(planned):
        runs = played[number * options.runs : (number + 1) * options.runs]
        # A run may end early for lack of LLM calls. Only what all runs played is compared.
        shortest = min(map(len, runs))
        runs = [run[:shortest] for run in runs]
        scored_count = sum(case.scored for case in every)
        title = name + (" with courier faults" if options.faults else "")
        measurement = Measurement(
            set_name=title + (" (sample)" if shortest < scored_count else ""),
            approach=approach.name,
            code_version=code_version(),
            runs=runs,
            available=scored_count,
            not_scored=len(every) - scored_count,
            finished_at=datetime.now(UTC),
        )
        measured.append((measurement_json(measurement), runs))
    return measured, skipped


def code_version() -> str:
    """The commit. In the container of a git worktree git cannot tell, so it may be given."""
    if given := os.environ.get("CODE_VERSION"):
        return given
    command = ["git", "describe", "--always", "--abbrev=40", "--dirty", "--exclude=*"]
    try:
        done = subprocess.run(command, capture_output=True, text=True, check=True)  # noqa: S603
    except (OSError, subprocess.CalledProcessError):
        raise SystemExit("the commit is not known: set CODE_VERSION") from None
    return done.stdout.strip()


def skipped_text(skipped: Sequence[Json]) -> str:
    return "\n".join(
        f"- {s['set_name']}, {s['approach']}: not measured, because {s['reason']}" for s in skipped
    )


def write_report(folder: Path, name: str, content: Json, text: str) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    data = json.dumps(content, indent=1, ensure_ascii=False) + "\n"
    (folder / f"{name}.json").write_text(data, "utf-8")
    (folder / f"{name}.md").write_text(text, "utf-8")
    print(text)


# --- the privacy drill ---------------------------------------------------------------------


def drill(options: Options) -> Json:
    """How often would personal data reach an LLM?

    The requests are the real ones of the product, but a stand-in on this computer gets them.
    It understands nothing, so this says nothing about accuracy. Every second message of the
    customer also contains a name or a phone number, in many spellings.
    """
    jobs = []
    for letter in options.sets:
        if cases := load_set(letter):
            scored = sample([case for case in cases if case.scored], options.size, options.seed)
            jobs.append(Job(RULES_LLM, scored, most_calls=1_000_000, drill=True))
    results = [result for job in play_all(jobs, server_from_environment()) for result in job]
    found = [result.gates[gates.PERSONAL] for result in results]
    outcomes: dict[str, int] = {}
    for result in results:
        for outcome, count in result.llm_outcomes.items():
            outcomes[outcome] = outcomes.get(outcome, 0) + count
    return {
        "kind": "drill",
        "code_version": code_version(),
        "conversations": len(results),
        "requests": sum(gate.checked for gate in found),
        "requests_with_personal_data": sum(gate.broken for gate in found),
        "blocked_by_guard": outcomes.get("blocked", 0),
    }


def drill_text(result: Json) -> str:
    return (
        "# Privacy drill\n\n"
        "A stand-in on this computer received the requests. No real LLM was asked, and nothing "
        "here says how well one understands.\n\n"
        f"- Commit: {result['code_version']}\n"
        f"- Conversations: {result['conversations']}, with a name or phone number added to "
        "every second message\n"
        f"- Requests that would have left our server: {result['requests']}\n"
        f"- Of these with personal data: {result['requests_with_personal_data']}\n"
        f"- Messages that the guard stopped: {result['blocked_by_guard']}\n"
    )


def main(arguments: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    slugs = {approach.slug: approach for approach in APPROACHES}
    parser.add_argument("--approach", choices=slugs, default="rules")
    add_options(parser)
    parser.add_argument("--drill", action="store_true", help="only check what an LLM would see")
    parser.add_argument("--save", action="store_true", help="add the runs to DATABASE_URL")
    given = parser.parse_args(arguments)
    options, approach = options_from(given), slugs[given.approach]
    if given.drill:
        found = drill(options)
        write_report(given.out, given.name or "drill", found, drill_text(found))
        return

    database = product_database() if given.save else None
    measured, skipped = measure([approach], options)
    measurements: list[dict[str, Any]] = [content for content, _ in measured]
    text = "\n".join(
        [f"# Evaluation: {approach.name}\n", *map(measurement_text, measurements)]
        + ([skipped_text(skipped), ""] if skipped else [])
    )
    name = given.name or approach.slug + ("-faults" if options.faults else "")
    content = {"kind": "measurement", "measurements": measurements, "not_measured": skipped}
    write_report(given.out, name, content, text)
    if database and measurements:
        print(f"{asyncio.run(save(measurements, database))} rows saved in eval_runs")


if __name__ == "__main__":
    main()
