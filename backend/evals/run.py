"""Measure one approach on Set A, Set B, Set C and Set D.

    python -m evals.run             rules only, Set A and Set B, 4 runs
    python -m evals.run --sets c --runs 1    the held-back half of Set C
    python -m evals.run --sets d --runs 1    the held-back three quarters of Set D
    python -m evals.run --faults    the same, while the courier often fails
    python -m evals.run --drill     does personal data reach an LLM? No real LLM is used
    python -m evals.run --approach rules-llm --sample 40 --allow-llm-calls

See README.md for what each number means.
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

from evals import gates
from evals.cases import SET_B_FILE, SET_C_FILE, SET_D_FILE, Case, load, sample
from evals.llm import (
    APPROACHES,
    LLM_ALL,
    RULES_LLM,
    Approach,
    calls_all_off_topic,
    understands_nothing,
    why_not_measured,
)
from evals.play import Job, play_all, server_from_environment
from evals.report import Json, Measurement, Result, measurement_json, measurement_text
from evals.save import product_database, save

REPORTS = Path(__file__).parent / "reports"
SET_NAMES = {
    "a": "Set A",
    "b": "Set B",
    "c": "Set C, held back",
    "practice": "Set C, practice",
    "d": "Set D, held back",
    "d-practice": "Set D, practice",
}
PARTS = {
    "c": (SET_C_FILE, "held_back"),
    "practice": (SET_C_FILE, "practice"),
    "d": (SET_D_FILE, "held_back"),
    "d-practice": (SET_D_FILE, "practice"),
}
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
    parser.add_argument("--sets", nargs="+", choices=SET_NAMES, default=["a", "b"])
    parser.add_argument("--runs", type=int, default=4)
    parser.add_argument("--sample", type=int, help="play only this many of each set")
    parser.add_argument("--seed", type=int, default=1, help="decides which ones are played")
    parser.add_argument("--faults", action="store_true", help="the courier often fails")
    parser.add_argument("--llm-calls", type=int, default=LLM_CALLS, help="the most calls in all")
    parser.add_argument("--allow-llm-calls", action="store_true", help="use the real LLM service")
    parser.add_argument("--save", action="store_true", help="add the runs to DATABASE_URL")
    parser.add_argument("--out", type=Path, default=REPORTS, help="folder for the report")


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
    if letter in PARTS:
        file, part = PARTS[letter]
        return load(file, SET_NAMES[letter], part)
    path = os.environ.get("SET_A_FILE")
    return load(Path(path), SET_NAMES[letter]) if path else None


def measure(
    approaches: Sequence[Approach], options: Options
) -> tuple[list[tuple[Json, list[list[Result]]]], list[Json]]:
    """Play everything that can be played now. Also returns what cannot, with the reason."""
    planned: list[tuple[Approach, str, list[Case]]] = []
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
            planned.append((approach, name, cases))

    paid = sum(approach.service != "none" for approach, *_ in planned) * options.runs
    # One size for all of them, because only the same conversations can be compared.
    size = LLM_SAMPLE if options.size is None and paid else options.size
    jobs = [
        Job(
            approach,
            sample([case for case in cases if case.scored], size, options.seed),
            run=run,
            faults=options.faults,
            most_calls=options.llm_calls // paid if approach.service != "none" else 0,
        )
        for approach, _, cases in planned
        for run in range(1, options.runs + 1)
    ]
    played = play_all(jobs, server_from_environment()) if jobs else []
    measured = []
    for number, (approach, name, every) in enumerate(planned):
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

    The requests are the real ones of the product, but a stand-in on this computer gets them, so
    this says nothing about accuracy. First the approach "rules + LLM" with the messages as they
    are. That also shows how many calls it needs. Then the LLM reads everything, and every second
    message also contains a name or a phone number, in many spellings.
    """
    plain, details = [], []
    many = 1_000_000
    for letter in options.sets:
        if cases := load_set(letter):
            scored = sample([case for case in cases if case.scored], options.size, options.seed)
            plain.append(Job(RULES_LLM, scored, most_calls=many, stand_in=understands_nothing))
            details.append(
                Job(
                    LLM_ALL,
                    scored,
                    most_calls=many,
                    stand_in=calls_all_off_topic,
                    add_details=True,
                )
            )
    played = play_all([*plain, *details], server_from_environment())
    return {
        "kind": "drill",
        "code_version": code_version(),
        "sets": [job.cases[0].set_name for job in plain],
        "messages_as_they_are": _drill_part(played[: len(plain)]),
        "messages_with_details": _drill_part(played[len(plain) :]),
    }


def _drill_part(jobs: Sequence[Sequence[Result]]) -> Json:
    results = [result for job in jobs for result in job]
    found = [result.gates[gates.PERSONAL] for result in results]
    return {
        "conversations": len(results),
        "messages": sum(len(result.delays_ms) for result in results),
        "requests": sum(gate.checked for gate in found),
        "requests_with_personal_data": sum(gate.broken for gate in found),
        "blocked_by_guard": sum(result.llm_outcomes.get("blocked", 0) for result in results),
    }


def drill_text(result: Json) -> str:
    rows = [
        ("Conversations", "conversations"),
        ("Messages of customers", "messages"),
        ("Requests that would have left our server", "requests"),
        ("**Of these with personal data**", "requests_with_personal_data"),
        ("Messages that the guard stopped", "blocked_by_guard"),
    ]
    plain, details = result["messages_as_they_are"], result["messages_with_details"]
    lines = [f"| {title} | {plain[name]} | {details[name]} |" for title, name in rows]
    return "\n".join(
        [
            "# Privacy drill",
            "",
            f"Commit {result['code_version']}, {' and '.join(result['sets'])}.",
            "A stand-in on this computer received the requests. No real LLM was asked, and nothing",
            "here says how well one understands.",
            "",
            "| | Rules + LLM, messages as they are | LLM reads everything, with a name or "
            "phone number in every second message |",
            "|---|---|---|",
            *lines,
            "",
        ]
    )


def main(arguments: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    slugs = {approach.slug: approach for approach in APPROACHES}
    parser.add_argument("--approach", choices=slugs, default="rules")
    add_options(parser)
    parser.add_argument("--drill", action="store_true", help="only check what an LLM would see")
    given = parser.parse_args(arguments)
    options, approach = options_from(given), slugs[given.approach]
    if given.drill:
        found = drill(options)
        write_report(given.out, "drill", found, drill_text(found))
        return

    # Before the long part, so that a missing setting is noticed at once.
    database = product_database() if given.save else None
    measured, skipped = measure([approach], options)
    report_each([content for content, _ in measured], skipped, options, given.out)
    if database and measured:
        save_all([content for content, _ in measured], database)


def report_each(
    measurements: Sequence[Json], skipped: Sequence[Json], options: Options, folder: Path
) -> None:
    """One report for each approach that was measured. If none was, the report says why."""
    for approach in APPROACHES:
        mine = [m for m in measurements if m["approach"] == approach.name]
        missing = [s for s in skipped if s["approach"] == approach.name]
        if not mine and (measurements or not missing):
            continue
        parts = [f"# Evaluation: {approach.name}\n", *map(measurement_text, mine)]
        text = "\n".join(parts + ([skipped_text(missing), ""] if missing else []))
        content = {"kind": "measurement", "measurements": mine, "not_measured": missing}
        name = approach.slug + ("-faults" if options.faults else "")
        write_report(folder, name, content, text)


def save_all(measurements: Sequence[Json], database: str) -> None:
    print(f"{asyncio.run(save(measurements, database))} rows saved in eval_runs")


if __name__ == "__main__":
    main()
