"""initial schema

Revision ID: 0001
Revises:
"""

import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None


def upgrade() -> None:
    op.create_table(
        "subscriptions",
        sa.Column("business_id", sa.Uuid(), primary_key=True),
        sa.Column("plan", sa.String(20), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("trial_ends_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("next_due_date", sa.Date()),
        sa.Column("payment_url", sa.String(500)),
        sa.Column("asaas_customer_id", sa.String(50)),
        sa.Column("asaas_subscription_id", sa.String(50), unique=True),
        sa.Column("business_active", sa.Boolean(), nullable=False),
    )
    op.create_table("processed_events", sa.Column("id", sa.String(200), primary_key=True))


def downgrade() -> None:
    for table in ("processed_events", "subscriptions"):
        op.drop_table(table)
