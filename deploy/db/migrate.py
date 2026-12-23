"""The migration step of a release: newest tables, then the app role's permissions.

Runs once, as the owner role, before the new API starts. Running it again changes nothing.
"""

import asyncio
import os
from pathlib import Path
from typing import Any

from alembic import command
from alembic.config import Config

from secondknock.db.engine import create_engine
from secondknock.safety.logging import configure_logging


async def _grant() -> None:
    engine = create_engine(os.environ["DATABASE_URL"])
    async with engine.connect() as connection:
        driver: Any = (await connection.get_raw_connection()).driver_connection
        # The driver runs a whole file at once, as one transaction.
        await driver.execute(Path(__file__).with_name("grants.sql").read_text())
    await engine.dispose()


if __name__ == "__main__":
    # A failed migration can quote a customer's row. The safe log shows only where it failed.
    configure_logging()
    command.upgrade(Config("alembic.ini"), "head")
    asyncio.run(_grant())
