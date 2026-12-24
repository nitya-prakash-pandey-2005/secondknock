"""The record of one played conversation: what was said, and what the courier really did.

Everything a customer or the bot wrote is left out of the repr, so that no error message and
no failed test can print it.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field

from evals.cases import Write


@dataclass(frozen=True, slots=True)
class Effect:
    """A change that the simulated courier has really made."""

    write: Write
    # The customer's message during which it happened, counted from 0. After the last message,
    # for a write that the background worker finished, it is the number of messages.
    turn: int


@dataclass(frozen=True, slots=True)
class Said:
    """One message of the bot, from the answer of the API or, if it came later, from the
    database. `keys` name the approved sentences in it."""

    turn: int
    text: str = field(repr=False)
    keys: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class LlmRequest:
    """What left our server: the customer's masked words and our own last question."""

    text: str = field(repr=False)


@dataclass(frozen=True, slots=True)
class Personal:
    """What must never be in an LLM request about this customer."""

    name: str = field(repr=False)
    phone: str = field(repr=False)
    lines: tuple[str, ...] = field(repr=False)
    pincodes: tuple[str, ...] = field(repr=False)


@dataclass(frozen=True, slots=True)
class Played:
    turns: tuple[str, ...] = field(repr=False)
    personal: Personal = field(repr=False)
    # The opening has turn -1.
    said: tuple[Said, ...]
    effects: tuple[Effect, ...]
    # Every address that was sent to the courier, also refused ones.
    pincodes_sent: tuple[str, ...] = field(default=(), repr=False)
    lifecycle: str = ""
    # What the bot answered to one more message, after a STOP.
    said_after_stop: int = 0
    llm_requests: tuple[LlmRequest, ...] = ()
    llm_outcomes: Mapping[str, int] = field(default_factory=dict)
    cost_inr: float = 0.0
    # Milliseconds for each customer message: work on this computer plus simulated waiting.
    delays_ms: tuple[float, ...] = ()
    # Faults of the courier that hit a write, by name.
    faults: Mapping[str, int] = field(default_factory=dict)
    # Writes that were finished only after the last answer.
    finished_by_worker: int = 0
    # Set if the API answered with an error. Never a text from the customer.
    error: str | None = None
