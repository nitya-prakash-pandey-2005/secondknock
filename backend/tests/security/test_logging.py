"""Nothing personal and no key may reach a log line, whichever way it gets there."""

import io
import json
import logging
import logging.config
import sys
import threading
import uuid
import warnings
from collections.abc import Iterator
from enum import StrEnum
from typing import Any

import pytest

from secondknock.contracts import Intent, WriteOp
from secondknock.safety.logging import configure_logging

PHONE = "9000000012"
NAME = "Zyxkumar Canarywala"
ADDRESS = "CANARY-LANE-7"
API_KEY = "canary-key-a1b2c3"
CANARIES = [PHONE, NAME, ADDRESS, API_KEY]
ALL_CANARIES = " | ".join(CANARIES)
FIELDS = ["phone", "conversation_id", "awb", "op", "attempt", "error_code"]


class Event(StrEnum):
    WRITE_SETTLED = "write_settled"


@pytest.fixture(autouse=True)
def restore_logging() -> Iterator[None]:
    root = logging.getLogger()
    handlers, level = root.handlers[:], root.level
    hooks = sys.excepthook, threading.excepthook, sys.unraisablehook
    raise_exceptions = logging.raiseExceptions
    yield
    logging.captureWarnings(False)
    root.handlers[:] = handlers
    root.setLevel(level)
    sys.excepthook, threading.excepthook, sys.unraisablehook = hooks
    logging.raiseExceptions = raise_exceptions


def safe_logger() -> logging.Logger:
    """Called inside each test: pytest replaces sys.stdout between fixtures and test."""
    configure_logging()
    return logging.getLogger("secondknock.test")


def lines(capsys: pytest.CaptureFixture[str]) -> list[dict[str, Any]]:
    """Every line must be JSON on stdout, with no canary and nothing on stderr."""
    out, err = capsys.readouterr()
    assert err == ""
    for canary in CANARIES:
        assert canary not in out
        assert json.dumps(canary)[1:-1] not in out
    return [json.loads(line) for line in out.splitlines()]


def test_allowed_fields_are_written(capsys: pytest.CaptureFixture[str]) -> None:
    log = safe_logger()
    conversation = uuid.uuid4()
    log.info(
        Event.WRITE_SETTLED,
        extra={
            "conversation_id": conversation,
            "awb": "DLVTEST000123",
            "op": WriteOp.REATTEMPT,
            "attempt": 2,
            "duration_ms": 12.3456,
        },
    )
    [line] = lines(capsys)
    assert line.pop("time").endswith("+05:30")
    assert line == {
        "level": "INFO",
        "logger": "secondknock.test",
        "event": "write_settled",
        "conversation_id": str(conversation),
        "awb": "DLVTEST000123",
        "op": "reattempt",
        "attempt": 2,
        "duration_ms": 12.346,
    }


def test_random_token_id_is_shortened_because_it_opens_the_conversation(
    capsys: pytest.CaptureFixture[str],
) -> None:
    log = safe_logger()
    token = "ab12" * 16
    log.info(Event.WRITE_SETTLED, extra={"conversation_id": token})
    [line] = lines(capsys)
    assert line["conversation_id"] == token[:12]


@pytest.mark.parametrize("awb", ["DLVS12AB34CD", "DLVS00000012", "DLVSFFAACCEE", "DLVTEST000123"])
def test_shipment_number_is_written(awb: str, capsys: pytest.CaptureFixture[str]) -> None:
    log = safe_logger()
    log.info(Event.WRITE_SETTLED, extra={"awb": awb})
    [line] = lines(capsys)
    assert line["awb"] == awb


@pytest.mark.parametrize(
    "value",
    [
        PHONE,
        f"DLVS{PHONE}",
        "ZYXKUMAR",
        "DLVSZYXKUMAR",
        "DLVSCANARYWALA",
        "DLVS12AB34CD Zyxkumar",
        "Zyxkumar DLVS12AB34CD",
        "DLVS12AB34C",
        "dlvs12ab34cd",
        "please deliver tomorrow",
        "560001",
    ],
)
def test_other_text_in_the_awb_field_is_dropped(
    value: str, capsys: pytest.CaptureFixture[str]
) -> None:
    log = safe_logger()
    log.info(Event.WRITE_SETTLED, extra={"awb": value})
    [line] = lines(capsys)
    assert "awb" not in line
    assert line["dropped_fields"] == 1


@pytest.mark.parametrize("canary", CANARIES)
def test_canary_as_message_or_argument(canary: str, capsys: pytest.CaptureFixture[str]) -> None:
    log = safe_logger()
    log.info(canary)
    log.info(f"customer said {canary}")
    log.warning("customer said %s", canary)
    log.warning("customer said %(text)s", {"text": canary})
    log.error("wrong number of arguments %s %s", canary)
    written = lines(capsys)
    assert len(written) == 5
    assert {line["event"] for line in written} == {"text_removed"}
    assert all(line["at"].startswith("test_logging:") for line in written)


@pytest.mark.parametrize("canary", CANARIES)
@pytest.mark.parametrize("field", FIELDS)
def test_canary_as_extra_field(canary: str, field: str, capsys: pytest.CaptureFixture[str]) -> None:
    log = safe_logger()
    log.info(Event.WRITE_SETTLED, extra={field: canary})
    [line] = lines(capsys)
    assert line["dropped_fields"] == 1
    assert field not in line


@pytest.mark.parametrize("value", [int(PHONE), 560001, float(PHONE), float("nan"), [1], {"a": 1}])
def test_numbers_that_could_be_personal_are_dropped(
    value: object, capsys: pytest.CaptureFixture[str]
) -> None:
    log = safe_logger()
    log.info(Event.WRITE_SETTLED, extra={"count": value})
    [line] = lines(capsys)
    assert "count" not in line


def test_name_of_an_unknown_field_is_not_written(capsys: pytest.CaptureFixture[str]) -> None:
    log = safe_logger()
    log.info(Event.WRITE_SETTLED, extra={PHONE: 1, NAME: Intent.CONFIRM})
    [line] = lines(capsys)
    assert line["dropped_fields"] == 2


def test_exception_shows_types_and_places_only(capsys: pytest.CaptureFixture[str]) -> None:
    log = safe_logger()

    def call_the_tms(api_key: str) -> None:
        try:
            raise KeyError(ALL_CANARIES)
        except KeyError as error:
            error.add_note(ALL_CANARIES)
            raise ValueError(f"bad response for {api_key} {ALL_CANARIES}") from error

    try:
        call_the_tms(API_KEY)
    except ValueError:
        log.exception(ALL_CANARIES, stack_info=True)
    [line] = lines(capsys)
    assert [error["type"] for error in line["errors"]] == ["ValueError", "KeyError"]
    assert any("call_the_tms" in place for place in line["errors"][0]["at"])


def test_endless_exception_chain_does_not_hang(capsys: pytest.CaptureFixture[str]) -> None:
    log = safe_logger()
    first, second = ValueError(PHONE), KeyError(PHONE)
    first.__context__, second.__context__ = second, first
    log.error(Event.WRITE_SETTLED, exc_info=first)
    [line] = lines(capsys)
    assert len(line["errors"]) == 2


def test_uncaught_exceptions_use_the_same_path(capsys: pytest.CaptureFixture[str]) -> None:
    safe_logger()
    error = RuntimeError(ALL_CANARIES)
    sys.excepthook(RuntimeError, error, None)

    def fail() -> None:
        raise error

    thread = threading.Thread(target=fail, name=NAME)
    thread.start()
    thread.join()
    warnings.warn(ALL_CANARIES, stacklevel=1)
    written = lines(capsys)
    assert len(written) == 3
    assert written[0]["errors"][0]["type"] == "RuntimeError"
    assert written[1]["errors"][0]["type"] == "RuntimeError"


def test_a_value_that_breaks_the_formatter_does_not_leak(
    capsys: pytest.CaptureFixture[str],
) -> None:
    log = safe_logger()

    class Hostile:
        def __getattribute__(self, name: str) -> object:
            raise RuntimeError(ALL_CANARIES)

        def __str__(self) -> str:
            raise RuntimeError(ALL_CANARIES)

        __repr__ = __str__

    log.info(Hostile(), extra={"count": Hostile()})
    assert len(lines(capsys)) == 1


def test_a_broken_output_stream_does_not_print_the_record(
    capsys: pytest.CaptureFixture[str],
) -> None:
    log = safe_logger()
    closed = io.StringIO()
    closed.close()
    [handler] = logging.getLogger().handlers
    assert isinstance(handler, logging.StreamHandler)
    handler.setStream(closed)
    log.info("customer said %s", ALL_CANARIES)
    assert lines(capsys) == []


def test_third_party_loggers_use_the_same_path(capsys: pytest.CaptureFixture[str]) -> None:
    # The shape of uvicorn's own configuration: private handlers that skip the root logger.
    logging.config.dictConfig(
        {
            "version": 1,
            "disable_existing_loggers": False,
            "handlers": {"own": {"class": "logging.StreamHandler", "stream": "ext://sys.stderr"}},
            "loggers": {
                "uvicorn": {"handlers": ["own"], "level": "INFO", "propagate": False},
                "uvicorn.access": {"handlers": ["own"], "level": "INFO", "propagate": False},
            },
        }
    )
    configure_logging()
    logging.getLogger("uvicorn.error").error("Exception in %s", ALL_CANARIES)
    logging.getLogger("uvicorn.access").info(
        '%s - "%s %s HTTP/%s" %d', NAME, "GET", f"/x?phone={PHONE}", "1.1", 200
    )
    httpx = logging.getLogger("httpx")
    httpx.info('HTTP Request: %s %s "%s"', "GET", f"https://tms.example/{PHONE}", "200 OK")
    httpx.warning("retry %s", f"https://tms.example/?key={API_KEY}")
    written = lines(capsys)
    assert [line["logger"] for line in written] == ["uvicorn.error", "uvicorn.access", "httpx"]


def test_configuring_twice_writes_each_line_once(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging()
    configure_logging()
    logging.getLogger("secondknock").info(Event.WRITE_SETTLED)
    assert len(lines(capsys)) == 1
