"""Preferencje planowania i rodzaj propozycji `schedule_plan`

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-03
"""

from alembic import op
import sqlalchemy as sa

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

_KINDS = (
    "'create_task', 'update_task', 'delete_task', "
    "'create_event', 'update_event', 'delete_event', 'import_timetable'"
)


def _replace_kind_check(kinds: str) -> None:
    # SQLite nie zmienia ograniczeń w miejscu; batch przebudowuje tabelę.
    with op.batch_alter_table("proposals", recreate="always") as batch:
        batch.drop_constraint("ck_proposals_kind", type_="check")
        batch.create_check_constraint("ck_proposals_kind", f"kind IN ({kinds})")


def upgrade() -> None:
    op.create_table(
        "preferences",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("weekday_start", sa.Time(), nullable=False),
        sa.Column("weekday_end", sa.Time(), nullable=False),
        sa.Column("weekend_start", sa.Time(), nullable=False),
        sa.Column("weekend_end", sa.Time(), nullable=False),
        sa.Column("break_minutes", sa.Integer(), nullable=False),
    )
    _replace_kind_check(_KINDS + ", 'schedule_plan'")


def downgrade() -> None:
    op.execute("DELETE FROM proposals WHERE kind = 'schedule_plan'")
    _replace_kind_check(_KINDS)
    op.drop_table("preferences")
