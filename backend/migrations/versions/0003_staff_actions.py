"""Let a person of our team act for a customer: a decision without a message.

Old rows stay as they are, and the release before this one still works with the new database: it
only writes decisions that have a message.
"""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

_BASIS = "'asked_by_phone', 'asked_in_chat', 'our_mistake', 'brand_decided'"


def upgrade() -> None:
    op.add_column("decisions", sa.Column("user_id", sa.Uuid(), nullable=True))
    op.add_column("decisions", sa.Column("basis", sa.Text(), nullable=True))
    op.add_column("decisions", sa.Column("action_id", sa.Uuid(), nullable=True))
    op.alter_column("decisions", "message_id", nullable=True)
    op.create_foreign_key(
        op.f("fk_decisions_tenant_id_user_id"),
        "decisions",
        "users",
        ["tenant_id", "user_id"],
        ["tenant_id", "id"],
    )
    op.create_unique_constraint(
        op.f("uq_decisions_conversation_id_action_id"),
        "decisions",
        ["conversation_id", "action_id"],
    )
    op.drop_constraint(op.f("ck_decisions_understood_by"), "decisions", type_="check")
    op.create_check_constraint(
        op.f("ck_decisions_understood_by"),
        "decisions",
        "understood_by IN ('rule', 'llm', 'local_address', 'person')",
    )
    op.create_check_constraint(op.f("ck_decisions_basis"), "decisions", f"basis IN ({_BASIS})")
    op.create_check_constraint(
        op.f("ck_decisions_one_source"),
        "decisions",
        "(message_id IS NULL) = (understood_by = 'person')"
        " AND (user_id IS NOT NULL) = (understood_by = 'person')"
        " AND (basis IS NOT NULL) = (understood_by = 'person')"
        " AND (action_id IS NOT NULL) = (understood_by = 'person')",
    )


def downgrade() -> None:
    """Only while nobody has acted for a customer: their decisions would have to be deleted, and
    the record of a courier action must not be."""
    op.drop_constraint(op.f("ck_decisions_one_source"), "decisions", type_="check")
    op.drop_constraint(op.f("ck_decisions_basis"), "decisions", type_="check")
    op.drop_constraint(op.f("ck_decisions_understood_by"), "decisions", type_="check")
    op.create_check_constraint(
        op.f("ck_decisions_understood_by"),
        "decisions",
        "understood_by IN ('rule', 'llm', 'local_address')",
    )
    op.drop_constraint(op.f("uq_decisions_conversation_id_action_id"), "decisions", type_="unique")
    op.drop_constraint(op.f("fk_decisions_tenant_id_user_id"), "decisions", type_="foreignkey")
    op.alter_column("decisions", "message_id", nullable=False)
    op.drop_column("decisions", "action_id")
    op.drop_column("decisions", "basis")
    op.drop_column("decisions", "user_id")
