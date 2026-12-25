"""Every table. The migrations create exactly this; a test compares the two.

Rules that hold everywhere:
- Every row has a tenant ID, and a row can only point to rows of its own tenant, because
  the foreign keys include the tenant.
- A list of allowed values comes from our own code, so the database checks it. Values that
  the courier invents, such as a shipment status, are plain text: a new one must not stop us.
- No phone number is stored. An opt-out needs only a keyed hash of it.
"""

import secrets
import uuid
from collections.abc import Iterable
from datetime import date, datetime, time
from decimal import Decimal
from enum import StrEnum
from typing import Any, ClassVar

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Identity,
    Index,
    LargeBinary,
    MetaData,
    Numeric,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, declared_attr, mapped_column

from secondknock.contracts import Language, Lifecycle, Reason, StaffBasis, WriteOp


class TenantKind(StrEnum):
    PILOT = "pilot"
    DEMO = "demo"
    EVALUATION = "evaluation"


class OptOutScope(StrEnum):
    PERSON = "person"
    SHIPMENT = "shipment"


class Tone(StrEnum):
    WARM = "warm"
    NEUTRAL = "neutral"


class Role(StrEnum):
    VIEWER = "viewer"
    AGENT = "agent"
    ADMIN = "admin"


class NdrSource(StrEnum):
    POLL = "poll"
    WEBHOOK = "webhook"
    CSV = "csv"
    # Made by us on the courier's sandbox, for a visitor or for a simulated customer.
    SANDBOX = "sandbox"
    EVALUATION = "evaluation"


class Channel(StrEnum):
    WEB_CHAT = "web_chat"
    VOICE = "voice"
    EVALUATION = "evaluation"


class Holder(StrEnum):
    BOT = "bot"
    HUMAN = "human"


class Author(StrEnum):
    CUSTOMER = "customer"
    BOT = "bot"
    HUMAN = "human"


class OutboxState(StrEnum):
    QUEUED = "queued"  # never sent
    IN_FLIGHT = "in_flight"  # may have been sent; after a crash, treat it as unknown
    UNKNOWN = "unknown"  # sent, and the courier's answer is missing
    SETTLED = "settled"  # verified against the courier's state
    REJECTED = "rejected"  # the courier refused it
    DROPPED = "dropped"  # never sent, because an earlier write of the same decision failed
    HANDED_OVER = "handed_over"  # a person decides


class Actor(StrEnum):
    CUSTOMER = "customer"
    BOT = "bot"
    HUMAN = "human"
    COURIER = "courier"
    SYSTEM = "system"


class TimerKind(StrEnum):
    REMINDER = "reminder"
    HANDOVER = "handover"


class Understood(StrEnum):
    """Who read the message: the values of `Understanding.source`. Or, where there is no message
    that says yes, a person of our team."""

    RULE = "rule"
    LLM = "llm"
    LOCAL_ADDRESS = "local_address"
    PERSON = "person"


class LlmOutcome(StrEnum):
    OK = "ok"
    TIMEOUT = "timeout"
    ERROR = "error"
    INVALID = "invalid"
    BLOCKED = "blocked"


class CallAsker(StrEnum):
    """Why we called: nobody answered the reminder, or a visitor wanted to see a call now."""

    SILENCE = "silence"
    VISITOR = "visitor"


class CallState(StrEnum):
    RINGING = "ringing"
    ACTIVE = "active"
    ENDED = "ended"


class CallOutcome(StrEnum):
    """How a call ended. `conversation/calls.py` says which of them need a person."""

    COMPLETED = "completed"
    STOPPED = "stopped"
    HANDED_OVER = "handed_over"
    ADDRESS_IN_CHAT = "address_in_chat"
    TYPED = "typed"
    TAKEN_OVER = "taken_over"
    REPLACED = "replaced"
    DECLINED = "declined"
    MISSED = "missed"
    HUNG_UP = "hung_up"
    NO_MICROPHONE = "no_microphone"
    SILENT = "silent"
    NOT_HEARD = "not_heard"
    LOST = "lost"
    SPEECH_FAILED = "speech_failed"
    TOO_LONG = "too_long"
    NO_BUDGET = "no_budget"


class SpeechOutcome(StrEnum):
    OK = "ok"
    # It answered, and heard no words.
    EMPTY = "empty"
    TIMEOUT = "timeout"
    ERROR = "error"
    INVALID = "invalid"


class RateLimitKind(StrEnum):
    CUSTOMER = "customer"
    BACKGROUND = "background"
    PAUSE = "pause"


HEX_64 = "^[0-9a-f]{64}$"
CONVERSATION_ID_PATTERN = "^[A-Za-z0-9_-]{43}$"


def new_conversation_id() -> str:
    """Return 256 random bits. Whoever knows the ID can post to the conversation."""
    return secrets.token_urlsafe(32)


def _quoted(values: Iterable[str]) -> str:
    return ", ".join(f"'{value}'" for value in values)


def _one_of(column: str, values: type[StrEnum]) -> CheckConstraint:
    return CheckConstraint(f"{column} IN ({_quoted(values)})", name=column)


def _some_of(column: str, values: type[StrEnum]) -> CheckConstraint:
    return CheckConstraint(f"{column} <@ ARRAY[{_quoted(values)}]::text[]", name=column)


def _matches(column: str, pattern: str) -> CheckConstraint:
    return CheckConstraint(f"{column} ~ '{pattern}'", name=column)


def _own(column: str, table: str) -> ForeignKeyConstraint:
    """A foreign key that also compares the tenant, so rows of two tenants never mix."""
    return ForeignKeyConstraint(["tenant_id", column], [f"{table}.tenant_id", f"{table}.id"])


class Base(DeclarativeBase):
    metadata = MetaData(
        naming_convention={
            "pk": "pk_%(table_name)s",
            "fk": "fk_%(table_name)s_%(column_0_N_name)s",
            "uq": "uq_%(table_name)s_%(column_0_N_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
        }
    )
    type_annotation_map: ClassVar[dict[Any, Any]] = {
        str: Text,
        bytes: LargeBinary,
        datetime: DateTime(timezone=True),
        Decimal: Numeric(12, 2),
        # None means "no value" in SQL, not the JSON word null.
        dict[str, Any]: JSONB(none_as_null=True),
        list[str]: ARRAY(Text),
    }


class _Id:
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)


class _Tenant:
    @declared_attr
    def tenant_id(cls) -> Mapped[uuid.UUID]:
        return mapped_column(ForeignKey("tenants.id"))


class _Created:
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class Tenant(_Id, _Created, Base):
    """A brand owner, our demo, or one evaluator's key. Its own ID is its tenant ID."""

    __tablename__ = "tenants"
    __table_args__ = (
        _one_of("kind", TenantKind),
        _one_of("opt_out_scope", OptOutScope),
        _matches("key_fingerprint", HEX_64),
        CheckConstraint(
            "kind <> 'evaluation' OR tms_key_encrypted IS NULL OR tms_key_delete_after IS NOT NULL",
            name="submitted_key_expires",
        ),
        # Two starts with one key must find the same evaluation tenant.
        UniqueConstraint("kind", "key_fingerprint"),
    )

    kind: Mapped[str]
    name: Mapped[str | None]
    opt_out_scope: Mapped[str]
    key_fingerprint: Mapped[str | None]
    tms_key_encrypted: Mapped[bytes | None]
    tms_key_delete_after: Mapped[datetime | None]


class Brand(_Id, _Tenant, _Created, Base):
    __tablename__ = "brands"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id"),
        UniqueConstraint("tenant_id", "name"),
        _one_of("tone", Tone),
        _some_of("allowed_ops", WriteOp),
        _some_of("languages", Language),
        CheckConstraint(
            "(contact_from IS NULL) = (contact_until IS NULL)"
            " AND (contact_from IS NULL OR contact_from < contact_until)",
            name="contact_hours",
        ),
    )

    name: Mapped[str]
    tone: Mapped[str]
    allowed_ops: Mapped[list[str]]
    languages: Mapped[list[str]]
    max_reschedules: Mapped[int]
    max_pincode_failures: Mapped[int]
    # When we may write first, in Indian time. Empty: at any time. An answer is never held back.
    contact_from: Mapped[time | None]
    contact_until: Mapped[time | None]


class User(_Id, _Tenant, _Created, Base):
    __tablename__ = "users"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id"),
        UniqueConstraint("login"),
        _one_of("role", Role),
        CheckConstraint("login = lower(login)", name="login"),
    )

    login: Mapped[str]
    password_hash: Mapped[str]
    role: Mapped[str]
    disabled_at: Mapped[datetime | None]


class Session(_Id, _Tenant, _Created, Base):
    """A login. Only the hash of the cookie is stored, so a database copy logs nobody in."""

    __tablename__ = "sessions"
    __table_args__ = (
        _own("user_id", "users"),
        UniqueConstraint("token_hash"),
        _matches("token_hash", HEX_64),
    )

    user_id: Mapped[uuid.UUID]
    token_hash: Mapped[str]
    last_seen_at: Mapped[datetime] = mapped_column(server_default=func.now())
    expires_at: Mapped[datetime]
    revoked_at: Mapped[datetime | None]


class Shipment(_Id, _Tenant, _Created, Base):
    """The last state the courier showed us."""

    __tablename__ = "shipments"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id"),
        UniqueConstraint("tenant_id", "awb"),
        UniqueConstraint("tenant_id", "client_request_id"),
        _own("brand_id", "brands"),
        _matches("phone_hash", HEX_64),
    )

    awb: Mapped[str]
    brand_id: Mapped[uuid.UUID | None]
    # What the courier calls the shop, if we can show it. A client may have one entry in `brands`
    # for all of its shops.
    brand_name: Mapped[str | None]
    status: Mapped[str]
    payment_mode: Mapped[str | None]
    cod_amount: Mapped[Decimal | None]
    customer_name: Mapped[str | None]
    phone_hash: Mapped[str | None]
    preferred_language: Mapped[str | None]
    line1: Mapped[str | None]
    landmark: Mapped[str | None]
    city: Mapped[str | None]
    pincode: Mapped[str | None]
    next_attempt_date: Mapped[date | None]
    next_attempt_slot: Mapped[str | None]
    opted_out: Mapped[bool] = mapped_column(server_default=text("false"))
    read_at: Mapped[datetime]
    # From the visitor who had this one made in "Try as customer". The same request again finds
    # it here, instead of making another.
    client_request_id: Mapped[uuid.UUID | None]


class NdrEvent(_Id, _Tenant, _Created, Base):
    """One failed delivery attempt, as reported by the courier."""

    __tablename__ = "ndr_events"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id"),
        UniqueConstraint("tenant_id", "ndr_id"),
        _own("shipment_id", "shipments"),
        _one_of("reason", Reason),
        _one_of("source", NdrSource),
        Index("ix_ndr_events_shipment", "tenant_id", "shipment_id"),
    )

    shipment_id: Mapped[uuid.UUID]
    ndr_id: Mapped[str]
    reason: Mapped[str]
    # A name we chose for the remark. The courier's own text is untrusted and is not kept.
    remark: Mapped[str | None]
    attempt_no: Mapped[int | None]
    attempted_at: Mapped[datetime | None]
    is_open: Mapped[bool]
    source: Mapped[str]


class Conversation(_Tenant, _Created, Base):
    __tablename__ = "conversations"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id"),
        UniqueConstraint("ref"),
        _own("shipment_id", "shipments"),
        _own("ndr_event_id", "ndr_events"),
        _own("held_by", "users"),
        _matches("id", CONVERSATION_ID_PATTERN),
        _one_of("channel", Channel),
        _one_of("lifecycle", Lifecycle),
        _one_of("reason", Reason),
        _one_of("language", Language),
        _one_of("holder", Holder),
        Index("ix_conversations_shipment", "tenant_id", "shipment_id"),
        Index("ix_conversations_desk", "tenant_id", "lifecycle", "updated_at"),
        # The list of the desk: newest first, and the few that wait for a person.
        Index("ix_conversations_newest", "tenant_id", "updated_at", "ref"),
        Index(
            "ix_conversations_needs_human",
            "tenant_id",
            "updated_at",
            "ref",
            postgresql_where=text(
                "lifecycle = 'handed_over' OR holder = 'human' OR handover_reason IS NOT NULL"
            ),
        ),
    )

    id: Mapped[str] = mapped_column(primary_key=True, default=new_conversation_id)
    # The name of this conversation on the desk. Its ID would let the desk write as the customer.
    ref: Mapped[uuid.UUID] = mapped_column(server_default=func.gen_random_uuid())
    shipment_id: Mapped[uuid.UUID]
    ndr_event_id: Mapped[uuid.UUID | None]
    channel: Mapped[str]
    lifecycle: Mapped[str]
    reason: Mapped[str]
    language: Mapped[str]
    facts: Mapped[dict[str, Any]]
    pending: Mapped[dict[str, Any] | None]
    pincode_failures: Mapped[int] = mapped_column(server_default=text("0"))
    reschedules: Mapped[int] = mapped_column(server_default=text("0"))
    needs_slot: Mapped[bool] = mapped_column(server_default=text("false"))
    # Messages in a row that we could not read.
    not_understood: Mapped[int] = mapped_column(server_default=text("0"))
    holder: Mapped[str] = mapped_column(server_default=text("'bot'"))
    held_by: Mapped[uuid.UUID | None]
    handover_reason: Mapped[str | None]
    # A scripted customer, always labelled as one on screen.
    simulated: Mapped[bool] = mapped_column(server_default=text("false"))
    version: Mapped[int] = mapped_column(server_default=text("1"))
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())
    closed_at: Mapped[datetime | None]
    # When its texts and the address were deleted: see conversation/forget.py.
    forgotten_at: Mapped[datetime | None]


# In place of a text that was deleted: see conversation/forget.py.
DELETED_TEXT = "[deleted]"


class Message(_Id, _Tenant, _Created, Base):
    __tablename__ = "messages"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id"),
        # The same message sent twice is stored once. Our own messages have no client ID.
        UniqueConstraint("conversation_id", "client_message_id"),
        _own("conversation_id", "conversations"),
        _own("user_id", "users"),
        _own("call_id", "calls"),
        _one_of("author", Author),
        Index("ix_messages_history", "tenant_id", "conversation_id", "seq"),
    )

    seq: Mapped[int] = mapped_column(BigInteger, Identity(always=True))
    conversation_id: Mapped[str]
    author: Mapped[str]
    user_id: Mapped[uuid.UUID | None]
    client_message_id: Mapped[str | None]
    template_key: Mapped[str | None]
    text: Mapped[str]
    # The call in which it was said. Empty for everything that was written.
    call_id: Mapped[uuid.UUID | None]


class Call(_Id, _Tenant, _Created, Base):
    """The one voice call of a conversation. It has no audio and no words: what was said is in
    `messages`."""

    __tablename__ = "calls"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id"),
        # Nobody is called twice about one failed delivery.
        UniqueConstraint("conversation_id"),
        _own("conversation_id", "conversations"),
        _one_of("asked_by", CallAsker),
        _one_of("state", CallState),
        _one_of("outcome", CallOutcome),
        CheckConstraint("(state = 'ended') = (outcome IS NOT NULL)", name="ended_with_outcome"),
        Index("ix_calls_open", "created_at", postgresql_where=text("state <> 'ended'")),
    )

    conversation_id: Mapped[str]
    asked_by: Mapped[str]
    state: Mapped[str] = mapped_column(server_default=text("'ringing'"))
    outcome: Mapped[str | None]
    # The page that answered. Another page of the same customer cannot speak in this call.
    device: Mapped[uuid.UUID | None]
    answered_at: Mapped[datetime | None]
    # The last sign of life from that page.
    heard_at: Mapped[datetime | None]
    ended_at: Mapped[datetime | None]
    turns: Mapped[int] = mapped_column(server_default=text("0"))
    # Turns in a row without any words.
    misses: Mapped[int] = mapped_column(server_default=text("0"))


class TelegramLink(_Id, _Tenant, _Created, Base):
    """The Telegram chat in which a customer goes on with a conversation from the website.

    First only a code, for the link that opens the bot. Whoever uses it is connected. The chat's
    number is locked with our key, and it is thrown away after a STOP. The hash stays, so that we
    still know this chat and stay silent in it. A used code stays too, but it has expired.
    """

    __tablename__ = "telegram_links"
    __table_args__ = (
        _own("conversation_id", "conversations"),
        UniqueConstraint("conversation_id"),
        UniqueConstraint("code_hash"),
        # A chat belongs to one conversation at a time.
        UniqueConstraint("chat_hash"),
        _matches("code_hash", HEX_64),
        _matches("chat_hash", HEX_64),
        CheckConstraint("(code_hash IS NULL) = (code_until IS NULL)", name="code_expires"),
        CheckConstraint("chat_box IS NULL OR chat_hash IS NOT NULL", name="known_chat"),
    )

    conversation_id: Mapped[str]
    code_hash: Mapped[str | None]
    code_until: Mapped[datetime | None]
    chat_hash: Mapped[str | None]
    chat_box: Mapped[bytes | None]
    # The last of our messages that Telegram has got.
    sent_seq: Mapped[int] = mapped_column(BigInteger, server_default=text("0"))
    # Somebody is sending the next one until then.
    busy_until: Mapped[datetime | None]


class SpeechCall(_Id, _Tenant, _Created, Base):
    """One request to the speech service, with its price. Never the audio, never the words."""

    __tablename__ = "speech_calls"
    __table_args__ = (
        _own("call_id", "calls"),
        _one_of("outcome", SpeechOutcome),
        Index("ix_speech_calls_spend", "created_at"),
        Index("ix_speech_calls_call", "tenant_id", "call_id"),
    )

    call_id: Mapped[uuid.UUID]
    provider: Mapped[str]
    model: Mapped[str]
    outcome: Mapped[str]
    audio_ms: Mapped[int]
    cost_inr: Mapped[Decimal] = mapped_column(Numeric(12, 6), server_default=text("0"))
    duration_ms: Mapped[int]


class ConfirmedDecision(_Tenant, _Created, Base):
    """What the customer agreed to in one message, and what they hear when it is settled. Or what
    a person of our team has done for them: then it has a user and a basis, and no message.

    Saved together with its outbox rows, so that a worker can finish it after a crash.
    """

    __tablename__ = "decisions"
    __table_args__ = (
        _own("conversation_id", "conversations"),
        _own("message_id", "messages"),
        _own("user_id", "users"),
        _one_of("understood_by", Understood),
        _one_of("basis", StaffBasis),
        # Never both, and never neither: a yes of the customer is not the word of our team.
        CheckConstraint(
            "(message_id IS NULL) = (understood_by = 'person')"
            " AND (user_id IS NOT NULL) = (understood_by = 'person')"
            " AND (basis IS NOT NULL) = (understood_by = 'person')"
            " AND (action_id IS NOT NULL) = (understood_by = 'person')",
            name="one_source",
        ),
        UniqueConstraint("conversation_id", "action_id"),
        Index("ix_decisions_conversation", "tenant_id", "conversation_id"),
        Index("ix_decisions_message", "tenant_id", "message_id"),
    )

    # The `decision_id` of its outbox rows.
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    conversation_id: Mapped[str]
    message_id: Mapped[uuid.UUID | None]
    understood_by: Mapped[str]
    user_id: Mapped[uuid.UUID | None]
    basis: Mapped[str | None]
    # From the browser: one press of the button. Pressed twice, it is still one decision.
    action_id: Mapped[uuid.UUID | None]
    # {"on_settled": [...], "on_unresolved": [...]}: names of approved replies.
    replies: Mapped[dict[str, Any]]
    # When we said that the courier has not confirmed it yet. A result after that is news.
    waiting_told_at: Mapped[datetime | None]


class OutboxWrite(_Id, _Tenant, _Created, Base):
    """One courier action the customer confirmed, with its key and body frozen."""

    __tablename__ = "outbox"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id"),
        UniqueConstraint("idempotency_key"),
        UniqueConstraint("decision_id", "position"),
        _own("conversation_id", "conversations"),
        _own("shipment_id", "shipments"),
        _one_of("op", WriteOp),
        _one_of("state", OutboxState),
        # Writes for a shipment go one at a time. An unknown one still blocks the next,
        # because a late success would overwrite it.
        Index(
            "uq_outbox_one_in_flight",
            "tenant_id",
            "shipment_id",
            unique=True,
            postgresql_where=text("state IN ('in_flight', 'unknown')"),
        ),
        Index("ix_outbox_queue", "tenant_id", "shipment_id", "seq"),
        Index(
            "ix_outbox_unfinished",
            "next_try_at",
            postgresql_where=text("state IN ('queued', 'in_flight', 'unknown')"),
        ),
        Index(
            "ix_outbox_unreported",
            "tenant_id",
            "decision_id",
            postgresql_where=text("reported_at IS NULL"),
        ),
    )

    seq: Mapped[int] = mapped_column(BigInteger, Identity(always=True))
    conversation_id: Mapped[str]
    shipment_id: Mapped[uuid.UUID]
    decision_id: Mapped[uuid.UUID]
    position: Mapped[int]
    op: Mapped[str]
    payload: Mapped[dict[str, Any]]
    idempotency_key: Mapped[uuid.UUID] = mapped_column(default=uuid.uuid4)
    state: Mapped[str] = mapped_column(server_default=text("'queued'"))
    attempts: Mapped[int] = mapped_column(server_default=text("0"))
    next_try_at: Mapped[datetime] = mapped_column(server_default=func.now())
    # Until this moment one process owns the row, so the API and the worker do not both send.
    claimed_until: Mapped[datetime | None]
    # New for each claim. A process that was too slow no longer knows the right one, so it
    # cannot overwrite the result of the next owner.
    claim_token: Mapped[uuid.UUID | None]
    # Set before the first call that may write, and removed only when the courier client says
    # for certain that nothing was written. So a crash leaves the doubt in place.
    in_doubt_since: Mapped[datetime | None]
    error_code: Mapped[str | None]
    replayed: Mapped[bool | None]
    # What the courier's state was when we verified the write: the proof on the receipt.
    confirmation: Mapped[dict[str, Any] | None]
    finished_at: Mapped[datetime | None]
    # Set by the engine in the transaction that tells the customer. Until then the outcome
    # of the decision is reported again and again.
    reported_at: Mapped[datetime | None]


class TimelineEvent(_Id, _Tenant, Base):
    """What happened, in order. The migration adds a trigger that refuses any change."""

    __tablename__ = "timeline_events"
    __table_args__ = (
        _own("shipment_id", "shipments"),
        _own("conversation_id", "conversations"),
        _own("message_id", "messages"),
        _own("outbox_id", "outbox"),
        _own("user_id", "users"),
        _one_of("actor", Actor),
        # Not a fixed list: later modules add kinds. Only the shape is checked.
        _matches("kind", "^[a-z][a-z_]{1,39}$"),
        Index("ix_timeline_events_shipment", "tenant_id", "shipment_id", "seq"),
        Index("ix_timeline_events_conversation", "tenant_id", "conversation_id", "seq"),
        # Live updates: what is new, and what came after the last event a browser saw.
        Index("ix_timeline_events_at", "tenant_id", "at"),
        Index("ix_timeline_events_seq", "tenant_id", "seq"),
    )

    seq: Mapped[int] = mapped_column(BigInteger, Identity(always=True))
    shipment_id: Mapped[uuid.UUID]
    conversation_id: Mapped[str | None]
    message_id: Mapped[uuid.UUID | None]
    outbox_id: Mapped[uuid.UUID | None]
    user_id: Mapped[uuid.UUID | None]
    actor: Mapped[str]
    kind: Mapped[str]
    data: Mapped[dict[str, Any]] = mapped_column(server_default=text("'{}'::jsonb"))
    at: Mapped[datetime] = mapped_column(server_default=func.now())


class OptOut(_Id, _Tenant, _Created, Base):
    """A person or a shipment we must not message again."""

    __tablename__ = "opt_outs"
    __table_args__ = (
        _own("shipment_id", "shipments"),
        _own("conversation_id", "conversations"),
        UniqueConstraint("tenant_id", "phone_hash"),
        UniqueConstraint("tenant_id", "shipment_id"),
        _one_of("scope", OptOutScope),
        _matches("phone_hash", HEX_64),
        CheckConstraint(
            "(scope = 'person') = (phone_hash IS NOT NULL)"
            " AND (scope = 'shipment') = (shipment_id IS NOT NULL)",
            name="one_target",
        ),
    )

    scope: Mapped[str]
    phone_hash: Mapped[str | None]
    shipment_id: Mapped[uuid.UUID | None]
    conversation_id: Mapped[str | None]


class Timer(_Id, _Tenant, _Created, Base):
    __tablename__ = "timers"
    __table_args__ = (
        _own("conversation_id", "conversations"),
        _one_of("kind", TimerKind),
        Index(
            "uq_timers_one_waiting",
            "tenant_id",
            "conversation_id",
            "kind",
            unique=True,
            postgresql_where=text("fired_at IS NULL AND cancelled_at IS NULL"),
        ),
        Index(
            "ix_timers_due",
            "due_at",
            postgresql_where=text("fired_at IS NULL AND cancelled_at IS NULL"),
        ),
    )

    conversation_id: Mapped[str]
    kind: Mapped[str]
    due_at: Mapped[datetime]
    fired_at: Mapped[datetime | None]
    cancelled_at: Mapped[datetime | None]


class LlmCall(_Id, _Tenant, _Created, Base):
    """What we sent to a model. Only masked text may be written here."""

    __tablename__ = "llm_calls"
    __table_args__ = (
        _own("conversation_id", "conversations"),
        _own("message_id", "messages"),
        _one_of("outcome", LlmOutcome),
        Index("ix_llm_calls_spend", "tenant_id", "created_at"),
    )

    conversation_id: Mapped[str | None]
    message_id: Mapped[uuid.UUID | None]
    provider: Mapped[str]
    model: Mapped[str]
    masked_text: Mapped[str]
    answer: Mapped[dict[str, Any] | None]
    outcome: Mapped[str]
    tokens_in: Mapped[int] = mapped_column(server_default=text("0"))
    tokens_out: Mapped[int] = mapped_column(server_default=text("0"))
    cost_inr: Mapped[Decimal] = mapped_column(Numeric(12, 6), server_default=text("0"))
    duration_ms: Mapped[int]


class RateLimit(_Id, Base):
    """One row per courier call in the last minute, or per pause the courier asked for.

    The courier counts by key, and two tenants may share a key, so the limiter counts by key
    too. The tenant ID says who made the call. It has no foreign key: an evaluation's first
    call checks the submitted key, and only then is the tenant saved.
    """

    __tablename__ = "rate_limits"
    __table_args__ = (
        _one_of("kind", RateLimitKind),
        _matches("key_fingerprint", HEX_64),
        Index("ix_rate_limits_key", "key_fingerprint", "expires_at"),
    )

    tenant_id: Mapped[uuid.UUID]
    key_fingerprint: Mapped[str]
    kind: Mapped[str]
    expires_at: Mapped[datetime]


class EvalRun(_Id, _Tenant, _Created, Base):
    __tablename__ = "eval_runs"

    set_name: Mapped[str]
    approach: Mapped[str]
    code_version: Mapped[str]
    total: Mapped[int]
    passed: Mapped[int]
    results: Mapped[dict[str, Any]]
    finished_at: Mapped[datetime | None]
