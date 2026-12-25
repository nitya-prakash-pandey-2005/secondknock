"""What differs between the services that can label a message: how to ask, and how to read."""

from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, JsonValue

from secondknock.contracts import Language
from secondknock.understanding.llm_answer import LlmAnswer
from secondknock.understanding.llm_ledger import ProviderName

# Official FBIL reference rate shown on https://www.rbi.org.in/ for 23 Dec 2026.
INR_PER_USD = Decimal("92.9061")


class Lenient(BaseModel):
    """Services add fields over time. Only the ones we read must be right."""

    model_config = ConfigDict(extra="ignore", strict=True, hide_input_in_errors=True)


class Usage(Lenient):
    # Far above any real call. A larger number is a mistake, and would not fit the table.
    tokens_in: int = Field(ge=0, le=1_000_000)
    tokens_out: int = Field(ge=0, le=1_000_000)


@dataclass(frozen=True, slots=True)
class Reading:
    # None: the reply does not fit the form.
    answer: LlmAnswer | None
    # Read apart from the answer: an invalid answer costs the same as a good one.
    usage: Usage | None


@dataclass(frozen=True, slots=True)
class Service:
    name: ProviderName
    url: str
    model: str
    key_header: str
    key_prefix: str
    inr_per_million_in: Decimal
    inr_per_million_out: Decimal
    # Gets the masked message, our last question and the language of the conversation.
    body: Callable[[str, str, Language], dict[str, JsonValue]]
    # Never raises: whatever comes back, the caller needs to know what it cost.
    read: Callable[[bytes], Reading]
