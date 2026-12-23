"""Structured logs that cannot carry customer data.

Trying to recognise personal text in a log line would fail one day, so nothing is
recognised here. A line holds only what is on a short list: an event name, IDs of a known
shape, enum values, small numbers. All other text is dropped, whoever logged it.

Write a line like this, with the event as an enum member, never as a string:

    log.info(OutboxEvent.WRITE_SETTLED, extra={"awb": awb, "op": op, "duration_ms": 120})
"""

import json
import logging
import math
import re
import sys
import threading
import traceback
from datetime import datetime
from enum import Enum
from pathlib import PurePath
from uuid import UUID

from secondknock.clock import IST

_UUID = re.compile(r"[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}")
_RANDOM_TOKEN = re.compile(r"[0-9a-f]{64}|[A-Za-z0-9_-]{43}")
# Seen from the TMS: DLVS plus eight hex characters, or letters followed by digits. Nine
# digits at most, so that no phone number fits.
_AWB = re.compile(r"DLVS[0-9A-F]{8}|[A-Z]{3,12}[0-9]{4,9}")

_ID_FIELDS = frozenset(
    {"conversation_id", "message_id", "outbox_id", "tenant_id", "brand_id", "user_id"}
    | {"request_id", "run_id"}
)
# Enum values, yes/no, counts and durations. Add a name here when a module needs it.
_VALUE_FIELDS = frozenset(
    {"op", "intent", "lifecycle", "reason", "language", "slot", "source", "provider", "outcome"}
    | {"error_code", "rule", "pincode_status", "priority", "replayed", "enabled"}
    | {"attempt", "count", "total", "page", "status_code", "duration_ms", "delay_ms"}
    | {"tokens_in", "tokens_out", "queue_size"}
)
_STANDARD_FIELDS = frozenset(vars(logging.makeLogRecord({}))) | {"message", "asctime", "taskName"}
# Below every pincode and phone number, above any count or millisecond value we expect.
_NUMBER_LIMIT = 100_000
_QUIET_LOGGERS = ("httpx", "httpcore")

type _Json = str | int | float | bool | list[_Json] | dict[str, _Json] | None


def configure_logging() -> None:
    """Send every logger in the process through one formatter on stdout.

    Call it after uvicorn has set up its own logging, for example when creating the app, or
    start uvicorn with `log_config=None`. Calling it again is harmless.
    """
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(_SafeFormatter())
    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(logging.INFO)
    for logger in list(root.manager.loggerDict.values()):
        if isinstance(logger, logging.Logger):
            logger.handlers.clear()
            logger.propagate = True
    for name in _QUIET_LOGGERS:
        logging.getLogger(name).setLevel(logging.WARNING)

    # Python prints these to stderr in full, so they would bypass the formatter.
    logging.raiseExceptions = False
    logging.captureWarnings(True)
    sys.excepthook = lambda kind, error, trace: _log_uncaught(error)
    threading.excepthook = lambda args: _log_uncaught(args.exc_value)
    sys.unraisablehook = lambda args: _log_uncaught(args.exc_value)


def _log_uncaught(error: BaseException | None) -> None:
    logging.getLogger("secondknock.uncaught").critical("uncaught", exc_info=error)


class _SafeFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        try:
            return json.dumps(_safe_line(record))
        except Exception:
            return json.dumps({"level": "ERROR", "event": "log_line_failed"})


def _safe_line(record: logging.LogRecord) -> dict[str, _Json]:
    line: dict[str, _Json] = {
        "time": datetime.fromtimestamp(record.created, IST).isoformat(timespec="milliseconds"),
        "level": record.levelname,
        "logger": record.name,
    }
    if isinstance(record.msg, Enum):
        line["event"] = str(record.msg.value)
    else:
        # Free text may hold anything. The place in the code is enough to find the line.
        line["event"] = "text_removed"
        line["at"] = f"{record.module}:{record.lineno}"

    dropped = 0
    for name, value in vars(record).items():
        if name in _STANDARD_FIELDS:
            continue
        safe = _safe_id(name, value) if name in _ID_FIELDS | {"awb"} else _safe_value(name, value)
        if safe is None:
            dropped += 1
        else:
            line[name] = safe
    if dropped:
        line["dropped_fields"] = dropped
    if record.exc_info and record.exc_info[1]:
        line["errors"] = _describe(record.exc_info[1])
    return line


def _safe_id(name: str, value: object) -> _Json:
    if isinstance(value, UUID):
        return str(value)
    if not isinstance(value, str):
        return None
    if name == "awb":
        return value if _AWB.fullmatch(value) else None
    if _UUID.fullmatch(value):
        return value
    # Whoever has a random conversation token can post to that conversation. Twelve
    # characters are enough to find the row and useless as a key.
    return value[:12] if _RANDOM_TOKEN.fullmatch(value) else None


def _safe_value(name: str, value: object) -> _Json:
    if name not in _VALUE_FIELDS:
        return None
    if isinstance(value, Enum):
        value = value.value
        return value if isinstance(value, str | int) else None
    if isinstance(value, bool):
        return value
    if isinstance(value, int | float) and math.isfinite(value) and abs(value) < _NUMBER_LIMIT:
        return round(value, 3)
    return None


def _describe(error: BaseException) -> list[_Json]:
    """List exception types and code positions. Messages, notes and source lines stay out."""
    described: list[_Json] = []
    seen: set[int] = set()
    current: BaseException | None = error
    while current is not None and id(current) not in seen and len(described) < 10:
        seen.add(id(current))
        frames = traceback.extract_tb(current.__traceback__)[-20:]
        places: list[_Json] = [f"{PurePath(f.filename).name}:{f.lineno} {f.name}" for f in frames]
        described.append({"type": type(current).__name__, "at": places})
        current = current.__cause__ or current.__context__
    return described
