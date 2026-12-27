"""Writes api-schema.json: what the server really sends, accepts and records.

The web app checks its types, its labels and the mock server of its tests against that file.
Make it again after every change of the API, in the container and from the backend folder:

    uv run python ../frontend/scripts/api-schema.py           # all parts
    uv run python ../frontend/scripts/api-schema.py --check   # changes nothing, fails if it is old

A part whose code is not on this branch keeps what the file already says.
"""

import difflib
import inspect
import json
import re
import sys
from collections.abc import Callable
from importlib import import_module
from pathlib import Path
from types import ModuleType
from typing import Any

from pydantic.json_schema import models_json_schema

FILE = Path(__file__).parent.parent / "api-schema.json"
API = "secondknock.api"

# As they are written in the code: ApiError(409, "changed", ...) and note(session, row, who, "...").
_ERROR = re.compile(r'(?:ApiError|_answer)\(\s*(\d+),\s*"(\w+)"')
_NOTE = re.compile(r'\bnote\(\s*session,\s*\w+,\s*[^"()]+,\s*"(\w+)"')


def _models(answers: list[Any], requests: list[Any]) -> dict[str, Any]:
    wanted = [(m, "serialization") for m in answers] + [(m, "validation") for m in requests]
    return models_json_schema(wanted, ref_template="{model}")[1]["$defs"]


def _errors(*modules: ModuleType) -> dict[str, int]:
    found = {code: int(s) for m in modules for s, code in _ERROR.findall(inspect.getsource(m))}
    return dict(sorted(found.items()))


def desk() -> dict[str, Any]:
    names = ("access", "auth", "console", "desk_models", "errors", "events")
    access, auth, console, models, errors, events = (import_module(f"{API}.{n}") for n in names)
    actions, story = (import_module(f"{API}.{name}") for name in ("desk_actions", "desk_story"))
    metrics = import_module("secondknock.metrics.queries").Metrics
    answers = [auth.Me, models.ConversationPage, models.Detail, models.Overview, metrics]
    answers += [models.Quality, models.BrandList]
    requests = [auth.Credentials, console.Seen, console.PersonMessage, console.BrandSettings]
    return {
        "models": _models(
            [*answers, actions.Choices, actions.PhoneNumber, story.Story],
            [*requests, actions.PersonAction],
        ),
        "errors": _errors(access, auth, console, actions, errors, events),
    }


def chat() -> dict[str, Any]:
    names = ("chat", "calls", "telegram", "whatsapp")
    routes, calls, telegram, whatsapp = (import_module(f"{API}.{n}") for n in names)
    requests = [routes.NewChat, routes.NewMessage, calls.AnswerCall, calls.EndCall]
    return {
        "models": _models(
            [routes.Chat, calls.CallStep, telegram.TelegramDoor, whatsapp.WhatsAppDoor], requests
        ),
        "errors": _errors(routes, calls, telegram, whatsapp),
    }


def words() -> dict[str, Any]:
    """Lists that travel as plain text. The screens need words for each of them."""
    names = ("engine", "store", "calls", "number")
    modules = [import_module(f"secondknock.conversation.{name}") for name in names]
    modules.append(import_module("secondknock.channels.telegram_links"))
    outbox = import_module("secondknock.outbox.store")
    reasons = import_module("secondknock.decisions.state").HandoverReason
    rejects = import_module("secondknock.tms.errors").RejectCode
    outcomes = import_module("secondknock.db.models").CallOutcome
    kinds = {kind for module in modules for kind in _NOTE.findall(inspect.getsource(module))}
    return {
        "timeline_kinds": sorted(kinds | {kind.value for kind in outbox.OutboxEvent}),
        "handover_reasons": sorted(reason.value for reason in reasons),
        "call_outcomes": sorted(outcome.value for outcome in outcomes),
        "write_problems": sorted({c.value for c in rejects} | {t.value for t in outbox.Trouble}),
    }


PARTS: dict[str, Callable[[], dict[str, Any]]] = {"desk": desk, "chat": chat, "words": words}


def main(arguments: list[str]) -> int:
    old = FILE.read_text(encoding="utf-8") if FILE.exists() else "{}"
    parts = json.loads(old)
    for name in [a for a in arguments if a != "--check"] or PARTS:
        try:
            parts[name] = PARTS[name]()
        except ModuleNotFoundError as error:
            print(f"{name}: kept, because {error.name} is not on this branch")
    new = json.dumps({name: parts.get(name, {}) for name in PARTS}, indent=2) + "\n"
    if "--check" in arguments:
        print("up to date" if new == old else "api-schema.json is old. Make it again.")
        print(*difflib.unified_diff(old.splitlines(), new.splitlines(), lineterm=""), sep="\n")
        return int(new != old)
    FILE.write_text(new, encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
