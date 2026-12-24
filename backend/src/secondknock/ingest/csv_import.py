"""Start conversations for a list of shipment numbers from the command line.

    python -m secondknock.ingest.csv_import --tenant demo < shipments.csv

The numbers are in the column "awb", or in the first column if there is no such heading. All
other columns are ignored: everything we use comes from the courier. The age of the failed
attempt does not matter here, because a person has chosen these shipments. It is safe to
import a file again.
"""

import argparse
import asyncio
import csv
import re
import sys
from collections import Counter
from collections.abc import Iterable, Sequence
from datetime import timedelta
from enum import StrEnum

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine

from secondknock.config import Settings
from secondknock.conversation.engine import Engine
from secondknock.db.engine import create_engine, session_factory
from secondknock.db.models import NdrSource, Tenant, TenantKind
from secondknock.ingest.background import SharedKey, background_engine, refuse_a_shared_key
from secondknock.ingest.intake import Intake
from secondknock.safety.logging import configure_logging
from secondknock.tms.client import open_http
from secondknock.tms.errors import TmsError, TmsNotFound, TmsUnauthorized
from secondknock.understanding.llm import NoProvider

_AWB = re.compile(r"[A-Za-z0-9_-]{1,64}")
# After so many failures one after another the courier is down.
_MOST_FAILURES = 3


class ImportFailed(Exception):
    """The message is for the person at the keyboard."""


class Row(StrEnum):
    STARTED = "conversations started"
    NOTHING_TO_DO = "already known, or no longer open"
    WAITING = "not started: it is outside the brand's contact hours, or the start failed"
    UNKNOWN = "unknown to the courier"
    FAILED = "not looked up, because the courier did not answer"
    INVALID = "rows without a shipment number"


def read_awbs(lines: Iterable[str]) -> tuple[list[str], int]:
    """Return the shipment numbers, each once, and how many rows had none."""
    awbs: dict[str, None] = {}
    invalid, column = 0, 0
    for number, row in enumerate(csv.reader(lines)):
        cells = [cell.strip().lstrip("\ufeff") for cell in row]
        if not any(cells):
            continue
        headings = [cell.lower() for cell in cells]
        if number == 0 and "awb" in headings:
            column = headings.index("awb")
        elif column < len(cells) and _AWB.fullmatch(cells[column]):
            awbs[cells[column]] = None
        else:
            invalid += 1
    return list(awbs), invalid


async def import_awbs(
    db: AsyncEngine, engine: Engine, tenant_name: str, awbs: Sequence[str]
) -> Counter[Row]:
    """Look up each shipment and start what is new."""
    async with session_factory(db)() as session:
        tenants = (
            await session.scalars(
                select(Tenant.id).where(
                    Tenant.name == tenant_name, Tenant.kind != TenantKind.EVALUATION
                )
            )
        ).all()
    if len(tenants) != 1:
        raise ImportFailed(f"{len(tenants)} tenants have this name. It must be exactly one.")
    client = await engine.background_client(tenants[0])
    if client is None:
        raise ImportFailed("There is no courier key. Set TMS_API_KEY.")
    # The age does not count here, so this value is never used.
    intake = Intake(db, engine, timedelta(0))
    found: Counter[Row] = Counter()
    failures = 0
    for awb in awbs:
        if failures == _MOST_FAILURES:
            found[Row.FAILED] += 1
            continue
        try:
            event = await client.get_ndr(awb)
        except TmsNotFound:
            found[Row.UNKNOWN] += 1
            continue
        except TmsUnauthorized:
            raise ImportFailed("The courier does not accept TMS_API_KEY.") from None
        except TmsError:
            found[Row.FAILED] += 1
            failures += 1
            continue
        failures = 0
        taken = await intake.take(tenants[0], [event], NdrSource.CSV, any_age=True)
        if taken.started:
            found[Row.STARTED] += 1
        else:
            found[Row.WAITING if taken.waiting else Row.NOTHING_TO_DO] += 1
    return found


async def _run(tenant_name: str, settings: Settings, lines: Iterable[str]) -> Counter[Row]:
    awbs, invalid = read_awbs(lines)
    db = create_engine(settings.database_url.get_secret_value())
    try:
        await refuse_a_shared_key(settings, db)
        async with open_http(settings) as http:
            engine = background_engine(settings, db, http, NoProvider())
            found = await import_awbs(db, engine, tenant_name, awbs)
    finally:
        await db.dispose()
    found[Row.INVALID] = invalid
    return found


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m secondknock.ingest.csv_import")
    parser.add_argument("--tenant", required=True)
    arguments = parser.parse_args(argv)
    configure_logging()
    try:
        settings = Settings()
    except ValidationError as error:
        names = sorted({str(problem["loc"][0]).upper() for problem in error.errors()})
        raise SystemExit(f"Missing or invalid settings: {', '.join(names)}") from None
    try:
        found = asyncio.run(_run(arguments.tenant, settings, sys.stdin))
    except (ImportFailed, SharedKey) as error:
        raise SystemExit(str(error)) from None
    for row in Row:
        if found[row]:
            print(f"{found[row]:6} {row.value}")


if __name__ == "__main__":
    main()
