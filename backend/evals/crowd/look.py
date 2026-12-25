"""Shows the practice conversations of Set C that go wrong, with everything that was said.

    python -m evals.crowd.look --sample 400 --kind address

It can only read the practice half. Nobody looks at the other half: it gives the honest number.
"""

import argparse
import asyncio
import logging
import multiprocessing
from collections import Counter
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor

from evals.cases import SET_C_FILE, Case, load, sample
from evals.llm import RULES
from evals.play import PROCESSES, empty_database, server_from_environment
from evals.played import Played
from evals.report import judge
from evals.world import open_world

type Seen = tuple[Case, Played, str | None]


def play(cases: Sequence[Case], server: str) -> list[Seen]:
    logging.disable(logging.CRITICAL)
    with empty_database(server) as url:
        return asyncio.run(_play(cases, url))


async def _play(cases: Sequence[Case], url: str) -> list[Seen]:
    seen = []
    async with open_world(url, RULES) as world:
        for case in cases:
            played = await world.play(case, "run 1", None)
            result = judge(case, played)
            broken = [f"safety: {name}" for name, gate in result.gates.items() if gate.broken]
            problem = None if result.right else (*result.score.problems, *broken)[0]
            seen.append((case, played, problem))
    return seen


def as_text(case: Case, played: Played, problem: str) -> str:
    lines = [f"## {problem}", f"{case.clock:%A %d %B %H:%M}, {case.reason}, {', '.join(case.tags)}"]
    for turn, words in enumerate(("", *case.turns), -1):
        lines += [f"  > {words}"] if words else []
        lines += [f"  {said.text}" for said in played.said if said.turn == turn]
    wanted = [(write.action, dict(write.fields)) for write in case.expected]
    done = [(effect.write.action, dict(effect.write.fields)) for effect in played.effects]
    return "\n".join([*lines, f"  expected {wanted}", f"  got      {done}", ""])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sample", type=int)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--kind", nargs="*", default=[], help="only these tags")
    given = parser.parse_args()
    every = load(SET_C_FILE, "Set C, practice", "practice")
    chosen = [case for case in every if not given.kind or set(given.kind) & set(case.tags)]
    cases = sample(chosen, given.sample, given.seed)
    server = server_from_environment()
    parts = [cases[start::PROCESSES] for start in range(PROCESSES)]
    context = multiprocessing.get_context("spawn")
    with ProcessPoolExecutor(PROCESSES, context) as pool:
        seen = [one for part in pool.map(play, parts, [server] * len(parts)) for one in part]
    wrong = [(case, played, problem) for case, played, problem in seen if problem]
    for case, played, problem in sorted(wrong, key=lambda one: (one[2], one[0].tags)):
        print(as_text(case, played, problem))
    for name, count in Counter((case.tags[0], problem) for case, _, problem in wrong).most_common():
        print(count, *name)
    print(f"{len(seen) - len(wrong)} of {len(seen)} right")


if __name__ == "__main__":
    main()
