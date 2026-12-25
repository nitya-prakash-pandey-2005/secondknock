"""Add the link between a conversation and a Telegram chat.

It only adds an empty table, so the release before this one still works with the new database.
"""

import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "telegram_links",
        sa.Column("conversation_id", sa.Text(), nullable=False),
        sa.Column("code_hash", sa.Text(), nullable=True),
        sa.Column("code_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("chat_hash", sa.Text(), nullable=True),
        sa.Column("chat_box", sa.LargeBinary(), nullable=True),
        sa.Column("sent_seq", sa.BigInteger(), server_default=sa.text("0"), nullable=False),
        sa.Column("busy_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "code_hash ~ '^[0-9a-f]{64}$'", name=op.f("ck_telegram_links_code_hash")
        ),
        sa.CheckConstraint(
            "chat_hash ~ '^[0-9a-f]{64}$'", name=op.f("ck_telegram_links_chat_hash")
        ),
        sa.CheckConstraint(
            "(code_hash IS NULL) = (code_until IS NULL)",
            name=op.f("ck_telegram_links_code_expires"),
        ),
        sa.CheckConstraint(
            "chat_box IS NULL OR chat_hash IS NOT NULL", name=op.f("ck_telegram_links_known_chat")
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "conversation_id"],
            ["conversations.tenant_id", "conversations.id"],
            name=op.f("fk_telegram_links_tenant_id_conversation_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"], ["tenants.id"], name=op.f("fk_telegram_links_tenant_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_telegram_links")),
        sa.UniqueConstraint("conversation_id", name=op.f("uq_telegram_links_conversation_id")),
        sa.UniqueConstraint("code_hash", name=op.f("uq_telegram_links_code_hash")),
        sa.UniqueConstraint("chat_hash", name=op.f("uq_telegram_links_chat_hash")),
    )


def downgrade() -> None:
    op.drop_table("telegram_links")
