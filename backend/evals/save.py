"""Puts finished measurements in `eval_runs`, where the Quality page finds them.

    DATABASE_URL=... python -m evals.save evals/reports/rules.json

`run.py --save` does the same at once. The tenant is the demo, because that is the one the
Quality page shows to visitors.
"""

import argparse
import asyncio
import json
import os
import uuid
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path
from typing import Any

from sqlalchemy import select

from secondknock.admin import DEMO
from secondknock.db.engine import create_engine, session_factory
from secondknock.db.models import EvalRun, Tenant, TenantKind


def rows(measurements: Sequence[dict[str, Any]], tenant_id: uuid.UUID) -> list[EvalRun]:
    """One row for each run of each set."""
    return [
        EvalRun(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            set_name=measured["set_name"],
            approach=measured["approach"],
            code_version=measured["code_version"],
            total=run["total"],
            passed=run["passed"],
            results={name: run[name] for name in ("by_language", "by_outcome")},
            finished_at=datetime.fromisoformat(measured["finished_at"]),
        )
        for measured in measurements
        for run in measured["runs"]
    ]


async def save(measurements: Sequence[dict[str, Any]], url: str) -> int:
    engine = create_engine(url)
    try:
        async with session_factory(engine).begin() as session:
            demo = select(Tenant.id).where(Tenant.kind == TenantKind.DEMO, Tenant.name == DEMO)
            tenant_id = await session.scalar(demo)
            if tenant_id is None:
                raise SystemExit("no demo in this database: run secondknock.admin ensure-demo")
            new = rows(measurements, tenant_id)
            session.add_all(new)
            return len(new)
    finally:
        await engine.dispose()


def product_database() -> str:
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise SystemExit("DATABASE_URL is not set: there is no database to save in")
    return url


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    report = json.loads(parser.parse_args().report.read_text("utf-8"))
    if report["kind"] != "measurement":
        raise SystemExit("a privacy drill is not a measurement of quality")
    count = asyncio.run(save(report["measurements"], product_database()))
    print(f"{count} rows saved")


if __name__ == "__main__":
    main()
