"""The borders between the modules, so that one part can be replaced without the others."""

import ast
from collections import defaultdict
from pathlib import Path

import pytest

import secondknock

ROOT = Path(secondknock.__file__).parent
type Imports = dict[str, set[str]]


def _imports(path: Path) -> set[str]:
    found: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.ImportFrom) and node.module:
            assert node.level == 0, f"{path}: write the whole name"
            found |= {node.module} | {f"{node.module}.{name.name}" for name in node.names}
        elif isinstance(node, ast.Import):
            found |= {name.name for name in node.names}
    return found


@pytest.fixture(scope="module")
def files() -> Imports:
    """Every file, such as "outbox/writer.py", and the names it imports."""
    found = {path.relative_to(ROOT).as_posix(): _imports(path) for path in ROOT.rglob("*.py")}
    assert len(found) > 60
    return found


@pytest.fixture(scope="module")
def modules(files: Imports) -> Imports:
    """Every top-level module, and the other modules it needs."""
    needs: Imports = defaultdict(set)
    for file, names in files.items():
        module = file.split("/")[0].removesuffix(".py")
        used = {name.split(".")[1] for name in names if name.startswith("secondknock.")}
        needs[module] |= used - {module}
    return needs


def test_no_modules_need_each_other(modules: Imports) -> None:
    left = {module: set(needs) & set(modules) for module, needs in modules.items()}
    while free := {module for module, needs in left.items() if not needs}:
        left = {module: needs - free for module, needs in left.items() if module not in free}
    assert not left, "each of these needs another one of them"


def test_only_one_place_knows_the_courier(files: Imports) -> None:
    """`open_http` is the shared connection pool, not the courier."""
    knows = {file for file, names in files.items() if "secondknock.tms.client.TmsClient" in names}
    assert knows == {"conversation/couriers.py"}


@pytest.mark.parametrize(
    ("module", "allowed"),
    [
        # What to do is plain code: no network, no database, no web framework.
        ("decisions", {"clock", "contracts", "understanding"}),
        ("replies", {"contracts"}),
        ("contracts", set()),
        ("clock", set()),
        ("safety", {"clock"}),
        ("understanding", {"clock", "config", "contracts", "replies", "safety"}),
    ],
)
def test_the_core_stays_independent(modules: Imports, module: str, allowed: set[str]) -> None:
    assert modules[module] <= allowed


def test_decisions_touch_nothing_outside(files: Imports) -> None:
    outside = {"httpx", "sqlalchemy", "fastapi", "asyncpg", "asyncio", "random", "os"}
    for file, names in files.items():
        if file.startswith("decisions/"):
            assert outside.isdisjoint(name.split(".")[0] for name in names), file
