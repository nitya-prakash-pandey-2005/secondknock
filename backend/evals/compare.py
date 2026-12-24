"""Put the approaches side by side, on the same conversations.

    python -m evals.compare                                    what can be measured now
    python -m evals.compare --sample 30 --runs 1 --allow-llm-calls

An approach that cannot be measured now is named, with the reason. It gets no number. Each approach
also gets its own full report, as from `run.py`, so both need to play a set only once.
"""

import argparse
from collections.abc import Sequence

from evals.llm import APPROACHES
from evals.report import Json, Result, percent
from evals.run import (
    add_options,
    measure,
    options_from,
    report_each,
    save_all,
    skipped_text,
    write_report,
)
from evals.save import product_database
from evals.stats import paired


def compare(first: Sequence[Sequence[Result]], second: Sequence[Sequence[Result]]) -> Json:
    """Both approaches played the same sample in the same order, so the first conversations
    that both have played are the same ones. Only the first run counts, because repeated runs
    of one conversation are not new evidence."""
    size = min(len(first[0]), len(second[0]))
    one, other = first[0][:size], second[0][:size]
    if [r.case.key for r in one] != [r.case.key for r in other]:
        raise ValueError("the two approaches did not play the same conversations")
    pairs = paired([r.right for r in one], [r.right for r in other])
    return {
        "conversations": pairs.total,
        "only_first_right": pairs.only_first,
        "only_second_right": pairs.only_second,
        "difference": round(pairs.difference, 4),
        "low": round(pairs.interval[0], 4),
        "high": round(pairs.interval[1], 4),
        "p_value": round(pairs.p_value, 4),
    }


def table(measurements: Sequence[Json]) -> str:
    lines = [
        "| Set | Approach | Sample | Right in one run (95% range) | Right in all runs | Safety "
        "counts, all runs | p50 / p95 | LLM calls | Rs for each booking |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for m in measurements:
        one, every = m["pass_1"], m["pass_all"]
        broken = sum(gate["count"] or 0 for gate in m["gates"].values())
        cost = m["llm"]["cost_inr_per_booking"]
        lines.append(
            f"| {m['set_name']} | {m['approach']} | {m['conversations']} x {every['runs']} "
            f"| {percent(one['rate'])} ({percent(one['low'])} to {percent(one['high'])}) "
            f"| {percent(every['rate'])} | {broken} "
            f"| {m['delay_ms']['p50']} / {m['delay_ms']['p95']} ms | {m['llm']['calls']} "
            f"| {'no booking' if cost is None else f'{cost:g}'} |"
        )
    return "\n".join(lines)


def pair_text(pair: Json) -> str:
    return (
        f"- {pair['set_name']}, {pair['second']} against {pair['first']}, "
        f"{pair['conversations']} conversations: {100 * pair['difference']:+.1f} points "
        f"(95% range {100 * pair['low']:+.1f} to {100 * pair['high']:+.1f}). "
        f"Only the first right: {pair['only_first_right']}. "
        f"Only the second right: {pair['only_second_right']}. p = {pair['p_value']:g}"
    )


def main(arguments: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    add_options(parser)
    given = parser.parse_args(arguments)
    options = options_from(given)
    database = product_database() if given.save else None
    measured, skipped = measure(APPROACHES, options)
    measurements = [content for content, _ in measured]
    report_each(measurements, skipped, options, given.out)
    content = compare_json(measured, skipped)
    name = "compare-faults" if options.faults else "compare"
    write_report(given.out, name, content, compare_text(content))
    if database and measurements:
        save_all(measurements, database)


def compare_json(
    measured: Sequence[tuple[Json, Sequence[Sequence[Result]]]], skipped: Sequence[Json]
) -> Json:
    """Every approach against the first one of its set that was measured: rules only."""
    pairs = []
    base: dict[str, tuple[Json, Sequence[Sequence[Result]]]] = {}
    for content, runs in measured:
        # A shorter sample of the same set still belongs to it.
        name = content["set_name"].removesuffix(" (sample)")
        if name not in base:
            base[name] = (content, runs)
            continue
        first, first_runs = base[name]
        names = {"set_name": name, "first": first["approach"], "second": content["approach"]}
        pairs.append(names | compare(first_runs, runs))
    return {
        "kind": "comparison",
        "measurements": [content for content, _ in measured],
        "pairs": pairs,
        "not_measured": list(skipped),
    }


def compare_text(content: Json) -> str:
    parts = ["# Comparison of the approaches", table(content["measurements"])]
    if content["not_measured"]:
        parts += ["## Not measured", skipped_text(content["not_measured"])]
    parts.append("## Pairs, on the same conversations")
    if content["pairs"]:
        parts.append("\n".join(map(pair_text, content["pairs"])))
    else:
        parts.append("Not measured: a pair needs two approaches on one set.")
    return "\n\n".join(parts) + "\n"


if __name__ == "__main__":
    main()
