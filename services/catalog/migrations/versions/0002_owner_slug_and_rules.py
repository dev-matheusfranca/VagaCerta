"""owner, slug, phone, active and scheduling rules

Revision ID: 0002
Revises: 0001
"""

import re
import unicodedata

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"

RULES = {
    "min_advance_minutes": "60",
    "max_advance_days": "60",
    "cancel_deadline_hours": "2",
    "buffer_minutes": "0",
}


def slugify(name: str) -> str:
    ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", ascii_name.lower()).strip("-")[:60]


def upgrade() -> None:
    op.add_column("businesses", sa.Column("slug", sa.String(60)))
    op.add_column(
        "businesses", sa.Column("phone", sa.String(20), nullable=False, server_default="")
    )
    op.add_column(
        "businesses", sa.Column("active", sa.Boolean(), nullable=False, server_default="true")
    )
    for name, default in RULES.items():
        op.add_column(
            "businesses", sa.Column(name, sa.Integer(), nullable=False, server_default=default)
        )
    op.add_column("businesses", sa.Column("owner_id", sa.String(64)))
    op.create_unique_constraint("businesses_owner_id_key", "businesses", ["owner_id"])

    connection = op.get_bind()
    for business_id, name in connection.execute(sa.text("SELECT id, name FROM businesses")):
        connection.execute(
            sa.text("UPDATE businesses SET slug = :slug WHERE id = :id"),
            {"slug": slugify(name), "id": business_id},
        )
    op.alter_column("businesses", "slug", nullable=False)
    op.create_unique_constraint("businesses_slug_key", "businesses", ["slug"])


def downgrade() -> None:
    for name in ("slug", "phone", "active", *RULES, "owner_id"):
        op.drop_column("businesses", name)
