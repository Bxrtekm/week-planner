"""Motyw interfejsu w preferencjach

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-16
"""

from alembic import op
import sqlalchemy as sa

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "preferences",
        sa.Column("theme", sa.String(), nullable=False, server_default="system"),
    )


def downgrade() -> None:
    with op.batch_alter_table("preferences") as batch:
        batch.drop_column("theme")
