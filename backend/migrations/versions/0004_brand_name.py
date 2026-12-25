"""Keep the shop's name as the courier gives it, for the messages to the customer.

It only adds an empty column, so the release before this one still works with the new database.
"""

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("shipments", sa.Column("brand_name", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("shipments", "brand_name")
