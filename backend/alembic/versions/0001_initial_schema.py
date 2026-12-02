"""Początkowy schemat bazy

Revision ID: 0001
Revises:
Create Date: 2026-11-18
"""

from alembic import op
import sqlalchemy as sa

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "tasks",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("title", sa.String(), nullable=False),
        sa.Column("description", sa.Text()),
        sa.Column("deadline", sa.DateTime()),
        sa.Column("priority", sa.String(), nullable=False),
        sa.Column("estimated_minutes", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("scheduled_start", sa.DateTime()),
        sa.Column("scheduled_end", sa.DateTime()),
        sa.CheckConstraint(
            "priority IN ('low', 'medium', 'high')", name="ck_tasks_priority"
        ),
        sa.CheckConstraint("status IN ('todo', 'done')", name="ck_tasks_status"),
    )
    op.create_table(
        "semesters",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=False),
    )
    op.create_table(
        "semester_weeks",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "semester_id",
            sa.Integer(),
            sa.ForeignKey("semesters.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("week_start", sa.Date(), nullable=False),
        sa.Column("label", sa.String(), nullable=False),
        sa.UniqueConstraint("semester_id", "week_start", name="uq_semester_weeks"),
        sa.CheckConstraint(
            "label IN ('A', 'B', 'off')", name="ck_semester_weeks_label"
        ),
    )
    op.create_table(
        "calendar_exceptions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "semester_id",
            sa.Integer(),
            sa.ForeignKey("semesters.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("kind", sa.String(), nullable=False),
        sa.Column("note", sa.String()),
        sa.Column("swap_weekday", sa.Integer()),
        sa.Column("swap_week_label", sa.String()),
        sa.UniqueConstraint("semester_id", "date", name="uq_calendar_exceptions"),
        sa.CheckConstraint(
            "kind IN ('day_off', 'swap')", name="ck_calendar_exceptions_kind"
        ),
    )
    op.create_table(
        "class_series",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "semester_id",
            sa.Integer(),
            sa.ForeignKey("semesters.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("subject", sa.String(), nullable=False),
        sa.Column("form", sa.String(), nullable=False),
        sa.Column("weekday", sa.Integer(), nullable=False),
        sa.Column("start_time", sa.Time(), nullable=False),
        sa.Column("end_time", sa.Time(), nullable=False),
        sa.Column("weeks", sa.String(), nullable=False),
        sa.Column("room", sa.String()),
        sa.Column("lecturer", sa.String()),
        sa.CheckConstraint(
            "form IN ('lecture', 'exercises', 'lab', 'seminar', 'other')",
            name="ck_class_series_form",
        ),
        sa.CheckConstraint("weeks IN ('A', 'B', 'AB')", name="ck_class_series_weeks"),
    )
    op.create_table(
        "events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("title", sa.String(), nullable=False),
        sa.Column("description", sa.Text()),
        sa.Column("location", sa.String()),
        sa.Column("start", sa.DateTime(), nullable=False),
        sa.Column("end", sa.DateTime(), nullable=False),
        sa.Column("kind", sa.String(), nullable=False),
        sa.Column(
            "series_id",
            sa.Integer(),
            sa.ForeignKey("class_series.id", ondelete="CASCADE"),
        ),
        sa.Column("occurrence_date", sa.Date()),
        sa.Column("is_detached", sa.Boolean(), nullable=False),
        sa.Column("is_cancelled", sa.Boolean(), nullable=False),
        sa.CheckConstraint(
            "kind IN ('class', 'exam', 'meeting', 'work', 'other')",
            name="ck_events_kind",
        ),
    )


def downgrade() -> None:
    for table in (
        "events",
        "class_series",
        "calendar_exceptions",
        "semester_weeks",
        "semesters",
        "tasks",
    ):
        op.drop_table(table)
