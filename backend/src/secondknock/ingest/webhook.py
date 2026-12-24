"""The courier's webhook. It only tells us where to look.

Neither its body nor its signature is documented, so anybody can send us one. We take nothing
from it but a shipment number, and then ask the courier. The worst a forged one can do is to
make us look at a shipment of ours a little earlier. Whatever is refused or lost here is found
by polling.
"""

import json
import logging
import re
from collections import deque
from datetime import datetime
from enum import StrEnum
from typing import Any

from sqlalchemy.ext.asyncio import AsyncEngine

from secondknock.conversation.engine import Engine
from secondknock.db.models import NdrSource
from secondknock.ingest.background import own_tenants
from secondknock.ingest.intake import Intake
from secondknock.safety.throttle import Throttle
from secondknock.tms.errors import TmsError

LONGEST_BODY = 16 * 1024
# So many shipments we look up in a minute for everybody together. Each costs one call, or
# two if there is a conversation to start.
LOOKUPS_PER_MINUTE = 3
# The same shipment again so soon is a repeat.
SAME_SHIPMENT_SECONDS = 600
# Short, because a hint is not worth many tries.
LOOKUP_SECONDS = 10.0
_MOST_VALUES = 500
_AWB = re.compile(r"[A-Za-z0-9_-]{1,64}")

_log = logging.getLogger(__name__)


class HintEvent(StrEnum):
    FAILED = "hint_failed"


def find_awb(body: bytes) -> str | None:
    """The first field called "awb", however deep it is. None if the body makes no sense."""
    if len(body) > LONGEST_BODY:
        return None
    try:
        waiting: deque[Any] = deque([json.loads(body)])
    except (ValueError, RecursionError):
        return None
    for _ in range(_MOST_VALUES):
        if not waiting:
            break
        value = waiting.popleft()
        if isinstance(value, dict):
            awb = value.get("awb")
            if isinstance(awb, str) and _AWB.fullmatch(awb):
                return awb
            waiting.extend(value.values())
        elif isinstance(value, list):
            waiting.extend(value)
    return None


class HintLimit:
    """Decides which hints are worth a courier call."""

    def __init__(self) -> None:
        self._everyone = Throttle(LOOKUPS_PER_MINUTE, 60)
        self._shipment = Throttle(1, SAME_SHIPMENT_SECONDS)

    def allows(self, awb: str, now: datetime) -> bool:
        if self._shipment.take(awb, now):
            return False
        if self._everyone.take("", now):
            # Not looked up, so the next hint about it is no repeat.
            self._shipment.give_back(awb, now)
            return False
        return True


async def follow_hint(db: AsyncEngine, engine: Engine, intake: Intake, awb: str) -> None:
    """Ask the courier about this shipment. Never raises: nobody waits for the result."""
    try:
        for tenant_id in await own_tenants(db):
            client = await engine.background_client(tenant_id)
            if client is None:
                continue
            deadline = engine.couriers.times.timer() + LOOKUP_SECONDS
            try:
                event = await client.get_ndr(awb, deadline=deadline)
            except TmsError:
                continue
            await intake.take(tenant_id, [event], NdrSource.WEBHOOK)
    except Exception:
        _log.exception(HintEvent.FAILED)
