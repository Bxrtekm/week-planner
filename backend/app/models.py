from datetime import date, datetime, time

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    String,
    Text,
    Time,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Task(Base):
    __tablename__ = "tasks"
    __table_args__ = (
        CheckConstraint(
            "priority IN ('low', 'medium', 'high')", name="ck_tasks_priority"
        ),
        CheckConstraint("status IN ('todo', 'done')", name="ck_tasks_status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String)
    description: Mapped[str | None] = mapped_column(Text)
    deadline: Mapped[datetime | None] = mapped_column(DateTime)
    priority: Mapped[str] = mapped_column(String, default="medium")
    estimated_minutes: Mapped[int]
    status: Mapped[str] = mapped_column(String, default="todo")
    scheduled_start: Mapped[datetime | None] = mapped_column(DateTime)
    scheduled_end: Mapped[datetime | None] = mapped_column(DateTime)


class Semester(Base):
    __tablename__ = "semesters"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String)
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date] = mapped_column(Date)


class SemesterWeek(Base):
    __tablename__ = "semester_weeks"
    __table_args__ = (
        UniqueConstraint("semester_id", "week_start", name="uq_semester_weeks"),
        CheckConstraint("label IN ('A', 'B', 'off')", name="ck_semester_weeks_label"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    semester_id: Mapped[int] = mapped_column(
        ForeignKey("semesters.id", ondelete="CASCADE")
    )
    week_start: Mapped[date] = mapped_column(Date)
    label: Mapped[str] = mapped_column(String)


class CalendarException(Base):
    __tablename__ = "calendar_exceptions"
    __table_args__ = (
        UniqueConstraint("semester_id", "date", name="uq_calendar_exceptions"),
        CheckConstraint(
            "kind IN ('day_off', 'swap')", name="ck_calendar_exceptions_kind"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    semester_id: Mapped[int] = mapped_column(
        ForeignKey("semesters.id", ondelete="CASCADE")
    )
    date: Mapped[date] = mapped_column(Date)
    kind: Mapped[str] = mapped_column(String)
    note: Mapped[str | None] = mapped_column(String)
    swap_weekday: Mapped[int | None]
    swap_week_label: Mapped[str | None] = mapped_column(String)


class ClassSeries(Base):
    __tablename__ = "class_series"
    __table_args__ = (
        CheckConstraint(
            "form IN ('lecture', 'exercises', 'lab', 'seminar', 'other')",
            name="ck_class_series_form",
        ),
        CheckConstraint("weeks IN ('A', 'B', 'AB')", name="ck_class_series_weeks"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    semester_id: Mapped[int] = mapped_column(
        ForeignKey("semesters.id", ondelete="CASCADE")
    )
    subject: Mapped[str] = mapped_column(String)
    form: Mapped[str] = mapped_column(String)
    weekday: Mapped[int]
    start_time: Mapped[time] = mapped_column(Time)
    end_time: Mapped[time] = mapped_column(Time)
    weeks: Mapped[str] = mapped_column(String)
    room: Mapped[str | None] = mapped_column(String)
    lecturer: Mapped[str | None] = mapped_column(String)


class Event(Base):
    __tablename__ = "events"
    __table_args__ = (
        CheckConstraint(
            "kind IN ('class', 'exam', 'meeting', 'work', 'other')",
            name="ck_events_kind",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String)
    description: Mapped[str | None] = mapped_column(Text)
    location: Mapped[str | None] = mapped_column(String)
    start: Mapped[datetime] = mapped_column(DateTime)
    end: Mapped[datetime] = mapped_column(DateTime)
    kind: Mapped[str] = mapped_column(String, default="other")
    series_id: Mapped[int | None] = mapped_column(
        ForeignKey("class_series.id", ondelete="CASCADE")
    )
    occurrence_date: Mapped[date | None] = mapped_column(Date)
    is_detached: Mapped[bool] = mapped_column(Boolean, default=False)
    is_cancelled: Mapped[bool] = mapped_column(Boolean, default=False)


class Conversation(Base):
    __tablename__ = "conversations"

    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)


class ChatMessage(Base):
    __tablename__ = "chat_messages"
    __table_args__ = (
        CheckConstraint("role IN ('user', 'assistant')", name="ck_chat_messages_role"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    conversation_id: Mapped[int] = mapped_column(
        ForeignKey("conversations.id", ondelete="CASCADE")
    )
    role: Mapped[str] = mapped_column(String)
    content: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)


class Proposal(Base):
    __tablename__ = "proposals"
    __table_args__ = (
        CheckConstraint(
            "kind IN ('create_task', 'update_task', 'delete_task', "
            "'create_event', 'update_event', 'delete_event', 'import_timetable', "
            "'schedule_plan')",
            name="ck_proposals_kind",
        ),
        CheckConstraint(
            "status IN ('pending', 'applied', 'rejected', 'failed')",
            name="ck_proposals_status",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    conversation_id: Mapped[int | None] = mapped_column(
        ForeignKey("conversations.id", ondelete="CASCADE")
    )
    message_id: Mapped[int | None] = mapped_column(
        ForeignKey("chat_messages.id", ondelete="CASCADE")
    )
    kind: Mapped[str] = mapped_column(String)
    target_id: Mapped[int | None]
    payload: Mapped[str] = mapped_column(Text)
    summary: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(
        String, default="pending", server_default="pending"
    )
    error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime)


class Preferences(Base):
    """Preferencje planowania; jeden wiersz (`id = 1`)."""

    __tablename__ = "preferences"

    id: Mapped[int] = mapped_column(primary_key=True)
    weekday_start: Mapped[time] = mapped_column(Time)
    weekday_end: Mapped[time] = mapped_column(Time)
    weekend_start: Mapped[time] = mapped_column(Time)
    weekend_end: Mapped[time] = mapped_column(Time)
    break_minutes: Mapped[int]
    # Motyw interfejsu: light / dark / system.
    theme: Mapped[str] = mapped_column(
        String, default="system", server_default="system"
    )
