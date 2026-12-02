"""owner e-mail, business logo and professional photos

Revision ID: 0003
Revises: 0002
"""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"


def upgrade() -> None:
    op.add_column(
        "businesses", sa.Column("email", sa.String(254), nullable=False, server_default="")
    )
    op.create_table(
        "images",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("content_type", sa.String(20), nullable=False),
        sa.Column("data", sa.LargeBinary(), nullable=False),
    )
    op.add_column(
        "businesses",
        sa.Column("logo_id", sa.Uuid(), sa.ForeignKey("images.id", ondelete="SET NULL")),
    )
    op.add_column(
        "professionals",
        sa.Column("photo_id", sa.Uuid(), sa.ForeignKey("images.id", ondelete="SET NULL")),
    )


def downgrade() -> None:
    op.drop_column("professionals", "photo_id")
    op.drop_column("businesses", "logo_id")
    op.drop_table("images")
    op.drop_column("businesses", "email")
