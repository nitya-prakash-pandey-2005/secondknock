"""Create all tables.

This file is history: change the schema with a new migration, never by editing this one. The
lists of allowed values are written out for the same reason, instead of imported.
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "rate_limits",
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("key_fingerprint", sa.Text(), nullable=False),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.CheckConstraint(
            "key_fingerprint ~ '^[0-9a-f]{64}$'", name=op.f("ck_rate_limits_key_fingerprint")
        ),
        sa.CheckConstraint(
            "kind IN ('customer', 'background', 'pause')", name=op.f("ck_rate_limits_kind")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_rate_limits")),
    )
    op.create_index("ix_rate_limits_key", "rate_limits", ["key_fingerprint", "expires_at"])
    op.create_table(
        "tenants",
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("name", sa.Text(), nullable=True),
        sa.Column("opt_out_scope", sa.Text(), nullable=False),
        sa.Column("key_fingerprint", sa.Text(), nullable=True),
        sa.Column("tms_key_encrypted", sa.LargeBinary(), nullable=True),
        sa.Column("tms_key_delete_after", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "key_fingerprint ~ '^[0-9a-f]{64}$'", name=op.f("ck_tenants_key_fingerprint")
        ),
        sa.CheckConstraint(
            "kind <> 'evaluation' OR tms_key_encrypted IS NULL OR tms_key_delete_after IS NOT NULL",
            name=op.f("ck_tenants_submitted_key_expires"),
        ),
        sa.CheckConstraint("kind IN ('pilot', 'demo', 'evaluation')", name=op.f("ck_tenants_kind")),
        sa.CheckConstraint(
            "opt_out_scope IN ('person', 'shipment')", name=op.f("ck_tenants_opt_out_scope")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_tenants")),
        sa.UniqueConstraint(
            "kind", "key_fingerprint", name=op.f("uq_tenants_kind_key_fingerprint")
        ),
    )
    op.create_table(
        "brands",
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("tone", sa.Text(), nullable=False),
        sa.Column("allowed_ops", postgresql.ARRAY(sa.Text()), nullable=False),
        sa.Column("languages", postgresql.ARRAY(sa.Text()), nullable=False),
        sa.Column("max_reschedules", sa.Integer(), nullable=False),
        sa.Column("max_pincode_failures", sa.Integer(), nullable=False),
        sa.Column("contact_from", sa.Time(), nullable=True),
        sa.Column("contact_until", sa.Time(), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "allowed_ops <@ ARRAY["
            "'address', 'payment-mode', 'reattempt', 'rto', 'opt-out']::text[]",
            name=op.f("ck_brands_allowed_ops"),
        ),
        sa.CheckConstraint(
            "languages <@ ARRAY['en', 'hi', 'hinglish', 'ta']::text[]",
            name=op.f("ck_brands_languages"),
        ),
        sa.CheckConstraint(
            "(contact_from IS NULL) = (contact_until IS NULL)"
            " AND (contact_from IS NULL OR contact_from < contact_until)",
            name=op.f("ck_brands_contact_hours"),
        ),
        sa.CheckConstraint("tone IN ('warm', 'neutral')", name=op.f("ck_brands_tone")),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], name=op.f("fk_brands_tenant_id")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_brands")),
        sa.UniqueConstraint("tenant_id", "id", name=op.f("uq_brands_tenant_id_id")),
        sa.UniqueConstraint("tenant_id", "name", name=op.f("uq_brands_tenant_id_name")),
    )
    op.create_table(
        "eval_runs",
        sa.Column("set_name", sa.Text(), nullable=False),
        sa.Column("approach", sa.Text(), nullable=False),
        sa.Column("code_version", sa.Text(), nullable=False),
        sa.Column("total", sa.Integer(), nullable=False),
        sa.Column("passed", sa.Integer(), nullable=False),
        sa.Column("results", postgresql.JSONB(), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], name=op.f("fk_eval_runs_tenant_id")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_eval_runs")),
    )
    op.create_table(
        "users",
        sa.Column("login", sa.Text(), nullable=False),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column("role", sa.Text(), nullable=False),
        sa.Column("disabled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("role IN ('viewer', 'agent', 'admin')", name=op.f("ck_users_role")),
        sa.CheckConstraint("login = lower(login)", name=op.f("ck_users_login")),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], name=op.f("fk_users_tenant_id")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_users")),
        sa.UniqueConstraint("login", name=op.f("uq_users_login")),
        sa.UniqueConstraint("tenant_id", "id", name=op.f("uq_users_tenant_id_id")),
    )
    op.create_table(
        "sessions",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("token_hash", sa.Text(), nullable=False),
        sa.Column(
            "last_seen_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("token_hash ~ '^[0-9a-f]{64}$'", name=op.f("ck_sessions_token_hash")),
        sa.ForeignKeyConstraint(
            ["tenant_id", "user_id"],
            ["users.tenant_id", "users.id"],
            name=op.f("fk_sessions_tenant_id_user_id"),
        ),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], name=op.f("fk_sessions_tenant_id")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_sessions")),
        sa.UniqueConstraint("token_hash", name=op.f("uq_sessions_token_hash")),
    )
    op.create_table(
        "shipments",
        sa.Column("awb", sa.Text(), nullable=False),
        sa.Column("brand_id", sa.Uuid(), nullable=True),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("payment_mode", sa.Text(), nullable=True),
        sa.Column("cod_amount", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column("customer_name", sa.Text(), nullable=True),
        sa.Column("phone_hash", sa.Text(), nullable=True),
        sa.Column("preferred_language", sa.Text(), nullable=True),
        sa.Column("line1", sa.Text(), nullable=True),
        sa.Column("landmark", sa.Text(), nullable=True),
        sa.Column("city", sa.Text(), nullable=True),
        sa.Column("pincode", sa.Text(), nullable=True),
        sa.Column("next_attempt_date", sa.Date(), nullable=True),
        sa.Column("next_attempt_slot", sa.Text(), nullable=True),
        sa.Column("opted_out", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("client_request_id", sa.Uuid(), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("phone_hash ~ '^[0-9a-f]{64}$'", name=op.f("ck_shipments_phone_hash")),
        sa.ForeignKeyConstraint(
            ["tenant_id", "brand_id"],
            ["brands.tenant_id", "brands.id"],
            name=op.f("fk_shipments_tenant_id_brand_id"),
        ),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], name=op.f("fk_shipments_tenant_id")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_shipments")),
        sa.UniqueConstraint("tenant_id", "awb", name=op.f("uq_shipments_tenant_id_awb")),
        sa.UniqueConstraint(
            "tenant_id",
            "client_request_id",
            name=op.f("uq_shipments_tenant_id_client_request_id"),
        ),
        sa.UniqueConstraint("tenant_id", "id", name=op.f("uq_shipments_tenant_id_id")),
    )
    op.create_table(
        "ndr_events",
        sa.Column("shipment_id", sa.Uuid(), nullable=False),
        sa.Column("ndr_id", sa.Text(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("remark", sa.Text(), nullable=True),
        sa.Column("attempt_no", sa.Integer(), nullable=True),
        sa.Column("attempted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_open", sa.Boolean(), nullable=False),
        sa.Column("source", sa.Text(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "reason IN ('CUSTOMER_NOT_REACHABLE', 'ADDRESS_ISSUE', 'FUTURE_DELIVERY_REQUESTED',"
            " 'COD_NOT_READY', 'CUSTOMER_REFUSED', 'OTHER')",
            name=op.f("ck_ndr_events_reason"),
        ),
        sa.CheckConstraint(
            "source IN ('poll', 'webhook', 'csv', 'sandbox', 'evaluation')",
            name=op.f("ck_ndr_events_source"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "shipment_id"],
            ["shipments.tenant_id", "shipments.id"],
            name=op.f("fk_ndr_events_tenant_id_shipment_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"], ["tenants.id"], name=op.f("fk_ndr_events_tenant_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_ndr_events")),
        sa.UniqueConstraint("tenant_id", "id", name=op.f("uq_ndr_events_tenant_id_id")),
        sa.UniqueConstraint("tenant_id", "ndr_id", name=op.f("uq_ndr_events_tenant_id_ndr_id")),
    )
    op.create_index("ix_ndr_events_shipment", "ndr_events", ["tenant_id", "shipment_id"])
    op.create_table(
        "conversations",
        sa.Column("id", sa.Text(), nullable=False),
        sa.Column("ref", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("shipment_id", sa.Uuid(), nullable=False),
        sa.Column("ndr_event_id", sa.Uuid(), nullable=True),
        sa.Column("channel", sa.Text(), nullable=False),
        sa.Column("lifecycle", sa.Text(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("language", sa.Text(), nullable=False),
        sa.Column("facts", postgresql.JSONB(), nullable=False),
        sa.Column("pending", postgresql.JSONB(), nullable=True),
        sa.Column("pincode_failures", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("reschedules", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("needs_slot", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("not_understood", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("holder", sa.Text(), server_default=sa.text("'bot'"), nullable=False),
        sa.Column("held_by", sa.Uuid(), nullable=True),
        sa.Column("handover_reason", sa.Text(), nullable=True),
        sa.Column("simulated", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("version", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "channel IN ('web_chat', 'voice', 'evaluation')", name=op.f("ck_conversations_channel")
        ),
        sa.CheckConstraint("holder IN ('bot', 'human')", name=op.f("ck_conversations_holder")),
        sa.CheckConstraint("id ~ '^[A-Za-z0-9_-]{43}$'", name=op.f("ck_conversations_id")),
        sa.CheckConstraint(
            "language IN ('en', 'hi', 'hinglish', 'ta')", name=op.f("ck_conversations_language")
        ),
        sa.CheckConstraint(
            "lifecycle IN ('awaiting_customer', 'awaiting_confirmation', 'writing',"
            " 'done', 'handed_over', 'opted_out', 'closed')",
            name=op.f("ck_conversations_lifecycle"),
        ),
        sa.CheckConstraint(
            "reason IN ('CUSTOMER_NOT_REACHABLE', 'ADDRESS_ISSUE', 'FUTURE_DELIVERY_REQUESTED',"
            " 'COD_NOT_READY', 'CUSTOMER_REFUSED', 'OTHER')",
            name=op.f("ck_conversations_reason"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "held_by"],
            ["users.tenant_id", "users.id"],
            name=op.f("fk_conversations_tenant_id_held_by"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "ndr_event_id"],
            ["ndr_events.tenant_id", "ndr_events.id"],
            name=op.f("fk_conversations_tenant_id_ndr_event_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "shipment_id"],
            ["shipments.tenant_id", "shipments.id"],
            name=op.f("fk_conversations_tenant_id_shipment_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"], ["tenants.id"], name=op.f("fk_conversations_tenant_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_conversations")),
        sa.UniqueConstraint("ref", name=op.f("uq_conversations_ref")),
        sa.UniqueConstraint("tenant_id", "id", name=op.f("uq_conversations_tenant_id_id")),
    )
    op.create_index(
        "ix_conversations_desk",
        "conversations",
        ["tenant_id", "lifecycle", "updated_at"],
    )
    op.create_index(
        "ix_conversations_needs_human",
        "conversations",
        ["tenant_id", "updated_at", "ref"],
        postgresql_where=sa.text(
            "lifecycle = 'handed_over' OR holder = 'human' OR handover_reason IS NOT NULL"
        ),
    )
    op.create_index("ix_conversations_newest", "conversations", ["tenant_id", "updated_at", "ref"])
    op.create_index("ix_conversations_shipment", "conversations", ["tenant_id", "shipment_id"])
    op.create_table(
        "messages",
        sa.Column("seq", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("conversation_id", sa.Text(), nullable=False),
        sa.Column("author", sa.Text(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=True),
        sa.Column("client_message_id", sa.Text(), nullable=True),
        sa.Column("template_key", sa.Text(), nullable=True),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "author IN ('customer', 'bot', 'human')", name=op.f("ck_messages_author")
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "conversation_id"],
            ["conversations.tenant_id", "conversations.id"],
            name=op.f("fk_messages_tenant_id_conversation_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "user_id"],
            ["users.tenant_id", "users.id"],
            name=op.f("fk_messages_tenant_id_user_id"),
        ),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], name=op.f("fk_messages_tenant_id")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_messages")),
        sa.UniqueConstraint(
            "conversation_id",
            "client_message_id",
            name=op.f("uq_messages_conversation_id_client_message_id"),
        ),
        sa.UniqueConstraint("tenant_id", "id", name=op.f("uq_messages_tenant_id_id")),
    )
    op.create_index("ix_messages_history", "messages", ["tenant_id", "conversation_id", "seq"])
    op.create_table(
        "decisions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("conversation_id", sa.Text(), nullable=False),
        sa.Column("message_id", sa.Uuid(), nullable=False),
        sa.Column("understood_by", sa.Text(), nullable=False),
        sa.Column("replies", postgresql.JSONB(), nullable=False),
        sa.Column("waiting_told_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "understood_by IN ('rule', 'llm', 'local_address')",
            name=op.f("ck_decisions_understood_by"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "conversation_id"],
            ["conversations.tenant_id", "conversations.id"],
            name=op.f("fk_decisions_tenant_id_conversation_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "message_id"],
            ["messages.tenant_id", "messages.id"],
            name=op.f("fk_decisions_tenant_id_message_id"),
        ),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], name=op.f("fk_decisions_tenant_id")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_decisions")),
    )
    op.create_index("ix_decisions_conversation", "decisions", ["tenant_id", "conversation_id"])
    op.create_index("ix_decisions_message", "decisions", ["tenant_id", "message_id"])
    op.create_table(
        "opt_outs",
        sa.Column("scope", sa.Text(), nullable=False),
        sa.Column("phone_hash", sa.Text(), nullable=True),
        sa.Column("shipment_id", sa.Uuid(), nullable=True),
        sa.Column("conversation_id", sa.Text(), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "(scope = 'person') = (phone_hash IS NOT NULL)"
            " AND (scope = 'shipment') = (shipment_id IS NOT NULL)",
            name=op.f("ck_opt_outs_one_target"),
        ),
        sa.CheckConstraint("phone_hash ~ '^[0-9a-f]{64}$'", name=op.f("ck_opt_outs_phone_hash")),
        sa.CheckConstraint("scope IN ('person', 'shipment')", name=op.f("ck_opt_outs_scope")),
        sa.ForeignKeyConstraint(
            ["tenant_id", "conversation_id"],
            ["conversations.tenant_id", "conversations.id"],
            name=op.f("fk_opt_outs_tenant_id_conversation_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "shipment_id"],
            ["shipments.tenant_id", "shipments.id"],
            name=op.f("fk_opt_outs_tenant_id_shipment_id"),
        ),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], name=op.f("fk_opt_outs_tenant_id")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_opt_outs")),
        sa.UniqueConstraint(
            "tenant_id", "phone_hash", name=op.f("uq_opt_outs_tenant_id_phone_hash")
        ),
        sa.UniqueConstraint(
            "tenant_id", "shipment_id", name=op.f("uq_opt_outs_tenant_id_shipment_id")
        ),
    )
    op.create_table(
        "outbox",
        sa.Column("seq", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("conversation_id", sa.Text(), nullable=False),
        sa.Column("shipment_id", sa.Uuid(), nullable=False),
        sa.Column("decision_id", sa.Uuid(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("op", sa.Text(), nullable=False),
        sa.Column("payload", postgresql.JSONB(), nullable=False),
        sa.Column("idempotency_key", sa.Uuid(), nullable=False),
        sa.Column("state", sa.Text(), server_default=sa.text("'queued'"), nullable=False),
        sa.Column("attempts", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column(
            "next_try_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("claimed_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("claim_token", sa.Uuid(), nullable=True),
        sa.Column("in_doubt_since", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error_code", sa.Text(), nullable=True),
        sa.Column("replayed", sa.Boolean(), nullable=True),
        sa.Column(
            "confirmation",
            postgresql.JSONB(),
            nullable=True,
        ),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reported_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "op IN ('address', 'payment-mode', 'reattempt', 'rto', 'opt-out')",
            name=op.f("ck_outbox_op"),
        ),
        sa.CheckConstraint(
            "state IN ('queued', 'in_flight', 'unknown', 'settled', 'rejected', "
            "'dropped', 'handed_over')",
            name=op.f("ck_outbox_state"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "conversation_id"],
            ["conversations.tenant_id", "conversations.id"],
            name=op.f("fk_outbox_tenant_id_conversation_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "shipment_id"],
            ["shipments.tenant_id", "shipments.id"],
            name=op.f("fk_outbox_tenant_id_shipment_id"),
        ),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], name=op.f("fk_outbox_tenant_id")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_outbox")),
        sa.UniqueConstraint("decision_id", "position", name=op.f("uq_outbox_decision_id_position")),
        sa.UniqueConstraint("idempotency_key", name=op.f("uq_outbox_idempotency_key")),
        sa.UniqueConstraint("tenant_id", "id", name=op.f("uq_outbox_tenant_id_id")),
    )
    op.create_index("ix_outbox_queue", "outbox", ["tenant_id", "shipment_id", "seq"])
    op.create_index(
        "ix_outbox_unfinished",
        "outbox",
        ["next_try_at"],
        postgresql_where=sa.text("state IN ('queued', 'in_flight', 'unknown')"),
    )
    op.create_index(
        "ix_outbox_unreported",
        "outbox",
        ["tenant_id", "decision_id"],
        postgresql_where=sa.text("reported_at IS NULL"),
    )
    op.create_index(
        "uq_outbox_one_in_flight",
        "outbox",
        ["tenant_id", "shipment_id"],
        unique=True,
        postgresql_where=sa.text("state IN ('in_flight', 'unknown')"),
    )
    op.create_table(
        "timers",
        sa.Column("conversation_id", sa.Text(), nullable=False),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("fired_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("kind IN ('reminder', 'handover')", name=op.f("ck_timers_kind")),
        sa.ForeignKeyConstraint(
            ["tenant_id", "conversation_id"],
            ["conversations.tenant_id", "conversations.id"],
            name=op.f("fk_timers_tenant_id_conversation_id"),
        ),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], name=op.f("fk_timers_tenant_id")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_timers")),
    )
    op.create_index(
        "ix_timers_due",
        "timers",
        ["due_at"],
        postgresql_where=sa.text("fired_at IS NULL AND cancelled_at IS NULL"),
    )
    op.create_index(
        "uq_timers_one_waiting",
        "timers",
        ["tenant_id", "conversation_id", "kind"],
        unique=True,
        postgresql_where=sa.text("fired_at IS NULL AND cancelled_at IS NULL"),
    )
    op.create_table(
        "llm_calls",
        sa.Column("conversation_id", sa.Text(), nullable=True),
        sa.Column("message_id", sa.Uuid(), nullable=True),
        sa.Column("provider", sa.Text(), nullable=False),
        sa.Column("model", sa.Text(), nullable=False),
        sa.Column("masked_text", sa.Text(), nullable=False),
        sa.Column("answer", postgresql.JSONB(), nullable=True),
        sa.Column("outcome", sa.Text(), nullable=False),
        sa.Column("tokens_in", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("tokens_out", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column(
            "cost_inr",
            sa.Numeric(precision=12, scale=6),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column("duration_ms", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "outcome IN ('ok', 'timeout', 'error', 'invalid', 'blocked')",
            name=op.f("ck_llm_calls_outcome"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "conversation_id"],
            ["conversations.tenant_id", "conversations.id"],
            name=op.f("fk_llm_calls_tenant_id_conversation_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "message_id"],
            ["messages.tenant_id", "messages.id"],
            name=op.f("fk_llm_calls_tenant_id_message_id"),
        ),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], name=op.f("fk_llm_calls_tenant_id")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_llm_calls")),
    )
    op.create_index("ix_llm_calls_spend", "llm_calls", ["tenant_id", "created_at"])
    op.create_table(
        "timeline_events",
        sa.Column("seq", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("shipment_id", sa.Uuid(), nullable=False),
        sa.Column("conversation_id", sa.Text(), nullable=True),
        sa.Column("message_id", sa.Uuid(), nullable=True),
        sa.Column("outbox_id", sa.Uuid(), nullable=True),
        sa.Column("user_id", sa.Uuid(), nullable=True),
        sa.Column("actor", sa.Text(), nullable=False),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column(
            "data",
            postgresql.JSONB(),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.CheckConstraint(
            "actor IN ('customer', 'bot', 'human', 'courier', 'system')",
            name=op.f("ck_timeline_events_actor"),
        ),
        sa.CheckConstraint("kind ~ '^[a-z][a-z_]{1,39}$'", name=op.f("ck_timeline_events_kind")),
        sa.ForeignKeyConstraint(
            ["tenant_id", "conversation_id"],
            ["conversations.tenant_id", "conversations.id"],
            name=op.f("fk_timeline_events_tenant_id_conversation_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "message_id"],
            ["messages.tenant_id", "messages.id"],
            name=op.f("fk_timeline_events_tenant_id_message_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "outbox_id"],
            ["outbox.tenant_id", "outbox.id"],
            name=op.f("fk_timeline_events_tenant_id_outbox_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "shipment_id"],
            ["shipments.tenant_id", "shipments.id"],
            name=op.f("fk_timeline_events_tenant_id_shipment_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "user_id"],
            ["users.tenant_id", "users.id"],
            name=op.f("fk_timeline_events_tenant_id_user_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"], ["tenants.id"], name=op.f("fk_timeline_events_tenant_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_timeline_events")),
    )
    op.create_index("ix_timeline_events_at", "timeline_events", ["tenant_id", "at"])
    op.create_index(
        "ix_timeline_events_conversation",
        "timeline_events",
        ["tenant_id", "conversation_id", "seq"],
    )
    op.create_index("ix_timeline_events_seq", "timeline_events", ["tenant_id", "seq"])
    op.create_index(
        "ix_timeline_events_shipment",
        "timeline_events",
        ["tenant_id", "shipment_id", "seq"],
    )
    # The table owner can still remove the trigger. The app must not run as the owner.
    op.execute(
        """
        CREATE FUNCTION refuse_timeline_change() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'timeline_events is append-only'
                USING ERRCODE = 'restrict_violation';
        END $$
        """
    )
    op.execute(
        """
        CREATE TRIGGER timeline_events_append_only
        BEFORE UPDATE OR DELETE OR TRUNCATE ON timeline_events
        FOR EACH STATEMENT EXECUTE FUNCTION refuse_timeline_change()
        """
    )


def downgrade() -> None:
    op.drop_table("timeline_events")
    op.execute("DROP FUNCTION refuse_timeline_change")
    op.drop_table("llm_calls")
    op.drop_table("timers")
    op.drop_table("outbox")
    op.drop_table("opt_outs")
    op.drop_table("decisions")
    op.drop_table("messages")
    op.drop_table("conversations")
    op.drop_table("ndr_events")
    op.drop_table("shipments")
    op.drop_table("sessions")
    op.drop_table("users")
    op.drop_table("eval_runs")
    op.drop_table("brands")
    op.drop_table("tenants")
    op.drop_table("rate_limits")
