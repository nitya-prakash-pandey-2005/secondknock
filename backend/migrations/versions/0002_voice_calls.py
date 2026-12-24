"""Add the voice call: two tables and one empty column.

It only adds things, so the release before this one still works with the new database.
"""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "calls",
        sa.Column("conversation_id", sa.Text(), nullable=False),
        sa.Column("asked_by", sa.Text(), nullable=False),
        sa.Column("state", sa.Text(), server_default=sa.text("'ringing'"), nullable=False),
        sa.Column("outcome", sa.Text(), nullable=True),
        sa.Column("device", sa.Uuid(), nullable=True),
        sa.Column("answered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("heard_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("turns", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("misses", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("asked_by IN ('silence', 'visitor')", name=op.f("ck_calls_asked_by")),
        sa.CheckConstraint("state IN ('ringing', 'active', 'ended')", name=op.f("ck_calls_state")),
        sa.CheckConstraint(
            "outcome IN ('completed', 'stopped', 'handed_over', 'address_in_chat', 'typed',"
            " 'taken_over', 'replaced', 'declined', 'missed', 'hung_up', 'no_microphone',"
            " 'silent', 'not_heard', 'lost', 'speech_failed', 'too_long', 'no_budget')",
            name=op.f("ck_calls_outcome"),
        ),
        sa.CheckConstraint(
            "(state = 'ended') = (outcome IS NOT NULL)", name=op.f("ck_calls_ended_with_outcome")
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "conversation_id"],
            ["conversations.tenant_id", "conversations.id"],
            name=op.f("fk_calls_tenant_id_conversation_id"),
        ),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], name=op.f("fk_calls_tenant_id")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_calls")),
        sa.UniqueConstraint("tenant_id", "id", name=op.f("uq_calls_tenant_id_id")),
        sa.UniqueConstraint("conversation_id", name=op.f("uq_calls_conversation_id")),
    )
    op.create_index(
        "ix_calls_open", "calls", ["created_at"], postgresql_where=sa.text("state <> 'ended'")
    )
    op.create_table(
        "speech_calls",
        sa.Column("call_id", sa.Uuid(), nullable=False),
        sa.Column("provider", sa.Text(), nullable=False),
        sa.Column("model", sa.Text(), nullable=False),
        sa.Column("outcome", sa.Text(), nullable=False),
        sa.Column("audio_ms", sa.Integer(), nullable=False),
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
            "outcome IN ('ok', 'empty', 'timeout', 'error', 'invalid')",
            name=op.f("ck_speech_calls_outcome"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "call_id"],
            ["calls.tenant_id", "calls.id"],
            name=op.f("fk_speech_calls_tenant_id_call_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"], ["tenants.id"], name=op.f("fk_speech_calls_tenant_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_speech_calls")),
    )
    op.create_index("ix_speech_calls_spend", "speech_calls", ["created_at"])
    op.create_index("ix_speech_calls_call", "speech_calls", ["tenant_id", "call_id"])
    op.add_column("messages", sa.Column("call_id", sa.Uuid(), nullable=True))
    op.create_foreign_key(
        op.f("fk_messages_tenant_id_call_id"),
        "messages",
        "calls",
        ["tenant_id", "call_id"],
        ["tenant_id", "id"],
    )


def downgrade() -> None:
    op.drop_constraint(op.f("fk_messages_tenant_id_call_id"), "messages", type_="foreignkey")
    op.drop_column("messages", "call_id")
    op.drop_table("speech_calls")
    op.drop_table("calls")
