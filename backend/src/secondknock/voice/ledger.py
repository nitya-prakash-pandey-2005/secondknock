"""What the speech service has cost today, and the limit for it."""

import logging
import uuid
from datetime import datetime, timedelta
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from secondknock.db.models import SpeechCall
from secondknock.voice.recogniser import MODEL, PROVIDER, Heard

# About 20 minutes of speech. An account starts with 100 rupees of credit, so even the worst
# visitor leaves nine more days.
INR_PER_DAY = Decimal("10")
# Kept back for the calls that are going on, so no call begins that has to stop at once.
INR_KEPT_FOR_OPEN_CALLS = Decimal("1")

_log = logging.getLogger(__name__)


class LedgerEvent(StrEnum):
    FAILED = "speech_ledger_failed"


class SpeechLedger:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def may_start(self, now: datetime) -> bool:
        return await self._spent(now) < INR_PER_DAY - INR_KEPT_FOR_OPEN_CALLS

    async def may_go_on(self, now: datetime) -> bool:
        return await self._spent(now) < INR_PER_DAY

    async def _spent(self, now: datetime) -> Decimal:
        """In the last 24 hours. If it cannot be read, everything counts as spent."""
        spent = select(func.coalesce(func.sum(SpeechCall.cost_inr), 0)).where(
            SpeechCall.created_at > now - timedelta(days=1)
        )
        try:
            async with self._sessions() as session:
                return Decimal(await session.scalar(spent) or 0)
        except Exception:
            _log.error(LedgerEvent.FAILED)
            return INR_PER_DAY

    async def record(
        self, tenant_id: uuid.UUID, call_id: uuid.UUID, heard: Heard, now: datetime
    ) -> None:
        async with self._sessions.begin() as session:
            session.add(
                SpeechCall(
                    tenant_id=tenant_id,
                    call_id=call_id,
                    provider=PROVIDER,
                    model=MODEL,
                    outcome=heard.outcome.value,
                    audio_ms=heard.audio_ms,
                    cost_inr=heard.cost_inr,
                    duration_ms=heard.duration_ms,
                    created_at=now,
                )
            )
