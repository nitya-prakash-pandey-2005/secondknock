"""The LLM budget, and one record for each call. The database version comes later."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from decimal import Decimal
from enum import StrEnum
from typing import Protocol

from pydantic import JsonValue


class ProviderName(StrEnum):
    SARVAM = "sarvam"
    GROQ = "groq"
    CLEF = "clef"


class Outcome(StrEnum):
    """The values of the `outcome` column in `llm_calls`."""

    OK = "ok"
    TIMEOUT = "timeout"
    # Too many requests, any other HTTP failure, or no connection.
    ERROR = "error"
    # The answer broke the form.
    INVALID = "invalid"
    # Our own guard or an empty budget: nothing was sent.
    BLOCKED = "blocked"


@dataclass(frozen=True, slots=True)
class LlmCall:
    """One request to a provider, or one we stopped. The fields match `llm_calls`."""

    provider: ProviderName
    model: str
    outcome: Outcome
    # Masked, but still the customer's words, so it stays out of the repr and of logs.
    # Empty if the guard stopped the text.
    masked_text: str = field(repr=False)
    # What the model said, before the safety rule. Only labels from the form can be here.
    answer: Mapping[str, JsonValue] | None = None
    # Zero if the provider did not tell us.
    tokens_in: int = 0
    tokens_out: int = 0
    cost_inr: Decimal = Decimal(0)
    duration_ms: int = 0


class LlmLedger(Protocol):
    """What the caller supplies for one conversation."""

    async def take(self) -> bool:
        """Take one call from the budget. False means it is empty: make no call."""

    async def record(self, call: LlmCall) -> None:
        """Keep the record of a call that is over, or that we stopped."""


@dataclass(slots=True)
class CallBudget:
    """A number of calls. Evaluation conversations have a part that no one else can use."""

    calls: int
    reserved_for_evaluation: int = 0
    _used: int = 0
    _used_by_others: int = 0

    def take(self, *, evaluation: bool) -> bool:
        others_full = self._used_by_others >= self.calls - self.reserved_for_evaluation
        if self._used >= self.calls or (others_full and not evaluation):
            return False
        self._used += 1
        self._used_by_others += not evaluation
        return True


@dataclass(slots=True)
class MemoryLedger:
    """A ledger in memory, for tests and for the time before the database version."""

    budget: CallBudget
    evaluation: bool = False
    calls: list[LlmCall] = field(default_factory=list)

    async def take(self) -> bool:
        return self.budget.take(evaluation=self.evaluation)

    async def record(self, call: LlmCall) -> None:
        self.calls.append(call)
