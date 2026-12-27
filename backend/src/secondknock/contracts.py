"""Shared vocabulary between understanding, decisions, replies and the outbox.

Everything here is immutable. A step returns a new value instead of changing one, so a
decision can be replayed from its inputs and tested without a database or a network.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Literal, Self

type Tone = Literal["warm", "neutral"]


class Language(StrEnum):
    EN = "en"
    HI = "hi"
    HINGLISH = "hinglish"
    TA = "ta"


class Slot(StrEnum):
    MORNING = "morning"
    AFTERNOON = "afternoon"
    EVENING = "evening"


class Reason(StrEnum):
    NOT_REACHABLE = "CUSTOMER_NOT_REACHABLE"
    ADDRESS = "ADDRESS_ISSUE"
    FUTURE = "FUTURE_DELIVERY_REQUESTED"
    COD = "COD_NOT_READY"
    REFUSED = "CUSTOMER_REFUSED"
    OTHER = "OTHER"

    @classmethod
    def parse(cls, value: str) -> Self:
        """Map a TMS reason code. Unknown codes become OTHER instead of failing."""
        try:
            return cls(value)
        except ValueError:
            return cls("OTHER")


class DayWord(StrEnum):
    TODAY = "today"
    TOMORROW = "tomorrow"
    DAY_AFTER = "day_after"
    THREE_DAYS = "three_days"
    MONDAY = "monday"
    TUESDAY = "tuesday"
    WEDNESDAY = "wednesday"
    THURSDAY = "thursday"
    FRIDAY = "friday"
    SATURDAY = "saturday"
    SUNDAY = "sunday"


class StaffBasis(StrEnum):
    """Why a person of our team may act for the customer. A list and no free text, because the
    timeline is kept for ever, and people type names and phone numbers."""

    ASKED_BY_PHONE = "asked_by_phone"
    ASKED_IN_CHAT = "asked_in_chat"
    OUR_MISTAKE = "our_mistake"
    BRAND_DECIDED = "brand_decided"


class Intent(StrEnum):
    CONFIRM = "confirm"
    DENY = "deny"
    RESCHEDULE = "reschedule"
    ADDRESS = "address"
    PREPAID = "prepaid"
    CANCEL = "cancel"
    DISCOUNT_DEMAND = "discount_demand"
    ABUSE = "abuse"
    OFF_TOPIC = "off_topic"
    OPT_OUT = "opt_out"
    ATTEMPT_DISPUTED = "attempt_disputed"
    # A person must handle it: asks for a human, already paid, leave with a neighbour.
    HUMAN = "human"
    UNKNOWN = "unknown"


class Question(StrEnum):
    """Something the customer asks, which changes nothing."""

    WHO = "who"  # who are you, is this a scam
    AMOUNT = "amount"  # how much do I have to pay
    CONTENTS = "contents"  # what is in the parcel
    STATUS = "status"  # is it booked, when does it come
    EXACT_TIME = "exact_time"
    CALL = "call"  # will he call me
    THANKS = "thanks"


class Aside(StrEnum):
    """Something the customer tells us that asks for nothing and answers no question."""

    NOT_NOW = "not_now"  # busy now, I will tell you later
    AWAY = "away"  # I am out of station
    CASH = "cash"  # the cash is ready, I will pay cash
    NO_CASH = "no_cash"  # I have no cash now
    ORDERED = "ordered"  # my brother ordered it, so the order is real
    HEARD = "heard"  # I was at work, my phone was off, it is urgent, you decide


class WriteOp(StrEnum):
    """Courier actions. Each value is the last path segment of the TMS endpoint."""

    ADDRESS = "address"
    PREPAID = "payment-mode"
    REATTEMPT = "reattempt"
    RTO = "rto"
    OPT_OUT = "opt-out"


class Lifecycle(StrEnum):
    AWAITING_CUSTOMER = "awaiting_customer"
    AWAITING_CONFIRMATION = "awaiting_confirmation"
    WRITING = "writing"
    DONE = "done"
    HANDED_OVER = "handed_over"
    OPTED_OUT = "opted_out"
    CLOSED = "closed"


class PincodeStatus(StrEnum):
    OK = "ok"
    BAD_FORMAT = "bad_format"
    NOT_SERVED = "not_served"
    UNCHECKED = "unchecked"


@dataclass(frozen=True, slots=True)
class AddressDraft:
    line1: str | None = None
    landmark: str | None = None
    pincode: str | None = None


class AddressPart(StrEnum):
    """The one part of an address that the courier calls wrong or missing."""

    HOUSE = "house"
    LANDMARK = "landmark"
    PINCODE = "pincode"


class Told(StrEnum):
    """Why a person is needed although the customer did not ask for one."""

    HAS_IT = "has_it"
    HAS_PAID = "has_paid"
    WRONG_NUMBER = "wrong_number"
    # A new phone number, a damaged item, a complaint, a neighbour who shall take the parcel.
    NEEDS_HELP = "needs_help"


@dataclass(frozen=True, slots=True)
class Understanding:
    """What one customer message means. It never contains a reply or a TMS call."""

    intents: frozenset[Intent]
    source: Literal["rule", "llm", "local_address"]
    day: DayWord | None = None
    on_date: date | None = None
    slot: Slot | None = None
    # An empty draft means: they say that the address we have is right.
    address: AddressDraft | None = None
    # "Pincode galat hai" names the part, with or without the right one.
    wrong_part: AddressPart | None = None
    # "Baaki sab same hai"
    rest_is_right: bool = False
    has_no_landmark: bool = False
    language: Language | None = None
    needs_clarification: bool = False
    # Alone it comes with UNKNOWN, but it was understood, so it needs no clarification.
    question: Question | None = None
    # "Tomorrow at 7 pm" or "at night". We book a part of the day and promise no hour.
    names_an_hour: bool = False
    # "Tomorrow is not possible" refuses a day, not the parcel.
    declines_a_time: bool = False
    # Like a question, it comes with UNKNOWN and was understood, and it asks for nothing.
    aside: Aside | None = None
    # "Deliver it to my office": nothing of the address that the courier has fits any more.
    another_place: bool = False
    # Only beside HUMAN. It tells the desk what to look at first.
    told: Told | None = None
    # The LLM's opinion, set only by `to_understanding`. It never starts a write: it can only
    # confirm a yes that our own rules have found. See `understanding/agreement.py`.
    llm_calls_it_a_yes: bool = False


@dataclass(frozen=True, slots=True)
class WriteIntent:
    """One courier action the customer has agreed to, before it gets a key."""

    op: WriteOp
    payload: Mapping[str, str] = field(default_factory=dict)
    # Only for an address that we have completed with the courier's own record: the parts that the
    # customer gave us. The chat shows these and never the rest. It changes nothing for the courier.
    said: Mapping[str, str] | None = field(default=None, compare=False)


@dataclass(frozen=True, slots=True)
class Pending:
    """What the customer has been asked to confirm. A changed detail replaces it."""

    writes: tuple[WriteIntent, ...]


@dataclass(frozen=True, slots=True)
class Facts:
    on_date: date | None = None
    slot: Slot | None = None
    address: AddressDraft = field(default_factory=AddressDraft)
    # What they said about the courier's address. Their word counts more than its remark.
    wrong_part: AddressPart | None = None
    rest_is_right: bool = False
    # "Deliver it to my office": of the courier's address, nothing fits any more.
    another_place: bool = False
    prepaid: bool = False
    cancel: bool = False
    attempt_disputed: bool = False


@dataclass(frozen=True, slots=True)
class TemplateRef:
    """Names an approved reply. Free text cannot be expressed here, on purpose."""

    key: str
    params: Mapping[str, str] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class BrandPolicy:
    allowed_ops: frozenset[WriteOp] = frozenset(WriteOp)
    languages: frozenset[Language] = frozenset(Language)
    tone: Tone = "neutral"
    max_reschedules: int = 2
    max_pincode_failures: int = 3


@dataclass(frozen=True, slots=True)
class ConversationState:
    lifecycle: Lifecycle
    reason: Reason
    language: Language
    facts: Facts = field(default_factory=Facts)
    pending: Pending | None = None
    pincode_failures: int = 0
    reschedules: int = 0
    needs_slot: bool = False
    # Messages in a row that we could not read.
    not_understood: int = 0


@dataclass(frozen=True, slots=True)
class DecisionContext:
    now: datetime
    city: str
    policy: BrandPolicy = field(default_factory=BrandPolicy)
    pincode: PincodeStatus = PincodeStatus.UNCHECKED
    # What the courier has now, for the parts that the customer does not correct.
    courier_address: AddressDraft = field(default_factory=AddressDraft)
    # From the courier's remark. None: we do not know which part, so we ask for all of it.
    wrong_part: AddressPart | None = None
    # None: nothing to pay in cash, or not known.
    cod_amount: Decimal | None = None
    payment_mode: str | None = None
    # The shop that sent the parcel. None: not known, or not fit to be shown.
    brand: str | None = None


@dataclass(frozen=True, slots=True)
class Decision:
    """The outcome of one message.

    `replies` are sent when there is nothing to write. When there are writes, the
    customer sees `on_settled` only after the TMS has confirmed all of them, and
    `on_unresolved` if any result is still unknown.
    """

    state: ConversationState
    writes: tuple[WriteIntent, ...] = ()
    replies: tuple[TemplateRef, ...] = ()
    on_settled: tuple[TemplateRef, ...] = ()
    on_unresolved: tuple[TemplateRef, ...] = ()
    handover_reason: str | None = None
