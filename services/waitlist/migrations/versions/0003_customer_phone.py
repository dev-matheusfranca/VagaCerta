"""customer phone on waitlist entries

Revision ID: 0003
Revises: 0002
"""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"


def upgrade() -> None:
    op.add_column("entries", sa.Column("customer_phone", sa.String(20)))


def downgrade() -> None:
    op.drop_column("entries", "customer_phone")
