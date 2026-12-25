"""The LLM budget and call records in Postgres.

A slow database must not delay a reply. So nothing here is waited for longer than a moment:
the work goes on in the background, and the customer gets the answer of the rules.
"""

import asyncio
import uuid
from collections.abc import Coroutine
from datetime import timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from secondknock.db.models import DELETED_TEXT, LlmOutcome, Message, Tenant, TenantKind
from secondknock.db.models import LlmCall as LlmCallRow
from secondknock.understanding.llm_ledger import LlmCall

LONGEST_WAIT_SECONDS = 0.5
# Groq's free plan allows 100 calls a day on one of its pages, and more on another.
CALLS_PER_DAY = 100
RESERVED_FOR_EVALUATION = 60

# asyncio keeps only weak references to tasks, so an unwatched one could vanish half done.
_running: set[asyncio.Task[Any]] = set()


class DatabaseLedger:
    """For one message of one conversation."""

    def __init__(
        self,
        sessions: async_sessionmaker[AsyncSession],
        tenant_id: uuid.UUID,
        conversation_id: str,
        message_id: uuid.UUID,
    ) -> None:
        self._sessions = sessions
        self._tenant_id = tenant_id
        self._conversation_id = conversation_id
        self._message_id = message_id

    async def take(self) -> bool:
        """Raises TimeoutError if the database is slow. The caller then makes no call."""
        return await _briefly(self._has_budget())

    async def record(self, call: LlmCall) -> None:
        await _briefly(self._save(call))

    async def _has_budget(self) -> bool:
        """Two messages at the same moment may both get the last call. That is acceptable."""
        by_evaluators = Tenant.kind == TenantKind.EVALUATION
        used = (
            select(
                func.count(),
                func.count().filter(~by_evaluators),
                select(Tenant.kind).where(Tenant.id == self._tenant_id).scalar_subquery(),
            )
            .select_from(LlmCallRow)
            .join(Tenant, Tenant.id == LlmCallRow.tenant_id)
            .where(
                LlmCallRow.created_at > func.now() - timedelta(days=1),
                LlmCallRow.outcome != LlmOutcome.BLOCKED,
            )
        )
        async with self._sessions() as session:
            total, others, kind = (await session.execute(used)).one()
        if total >= CALLS_PER_DAY:
            return False
        is_evaluation = kind == TenantKind.EVALUATION
        return bool(is_evaluation or others < CALLS_PER_DAY - RESERVED_FOR_EVALUATION)

    async def _save(self, call: LlmCall) -> None:
        async with self._sessions.begin() as session:
            # The answer may come after the customer's words were deleted. The lock makes a
            # deletion that has just begun wait, and it then finds this row too.
            words = await session.scalar(
                select(Message.text)
                .where(Message.id == self._message_id)
                .with_for_update(read=True)
            )
            is_deleted = words is None or words == DELETED_TEXT
            answer = None if is_deleted or call.answer is None else dict(call.answer)
            session.add(
                LlmCallRow(
                    tenant_id=self._tenant_id,
                    conversation_id=self._conversation_id,
                    message_id=self._message_id,
                    provider=call.provider.value,
                    model=call.model,
                    masked_text=DELETED_TEXT if is_deleted else call.masked_text,
                    answer=answer,
                    outcome=call.outcome.value,
                    tokens_in=call.tokens_in,
                    tokens_out=call.tokens_out,
                    cost_inr=call.cost_inr,
                    duration_ms=call.duration_ms,
                )
            )


async def _briefly[T](work: Coroutine[Any, Any, T]) -> T:
    """Wait a moment for the result. The work is not cancelled: ending a database call can
    itself take long, and a late record is better than none."""
    task = asyncio.create_task(work)
    _running.add(task)
    task.add_done_callback(_finished)
    done, _ = await asyncio.wait({task}, timeout=LONGEST_WAIT_SECONDS)
    if not done:
        raise TimeoutError
    return task.result()


def _finished(task: asyncio.Task[Any]) -> None:
    _running.discard(task)
    if not task.cancelled():
        # Look at the error, or asyncio logs it as forgotten. The caller has moved on.
        task.exception()
