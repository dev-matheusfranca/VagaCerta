"""customer phone, counter bookings without e-mail and time blocks

Revision ID: 0005
Revises: 0004
"""

import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"


def upgrade() -> None:
    op.add_column("bookings", sa.Column("customer_phone", sa.String(20)))
    op.alter_column("bookings", "customer_email", nullable=True)
    op.create_table(
        "time_blocks",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("professional_id", sa.Uuid()),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ends_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reason", sa.String(120), nullable=False),
    )
    op.create_index("ix_time_blocks_business", "time_blocks", ["business_id", "starts_at"])


def downgrade() -> None:
    op.drop_table("time_blocks")
    op.alter_column("bookings", "customer_email", nullable=False)
    op.drop_column("bookings", "customer_phone")
