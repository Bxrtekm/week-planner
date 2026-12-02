"""Wspólna logika odczytu i zmian zadań i wydarzeń.

Używają jej routery REST, narzędzia asystenta oraz zatwierdzanie propozycji.
Funkcje zmian tylko robią `flush` — `commit` należy do wywołującego, więc
zatwierdzenie propozycji może objąć zmianę i zmianę statusu jedną transakcją.
"""

from datetime import date, datetime, time, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Event, Task
from app.schemas import merge_patch
from app.schemas.events import EventCreate, EventRead, EventUpdate
from app.schemas.tasks import TaskCreate, TaskRead, TaskUpdate


def list_tasks(db: Session, status: str | None = None) -> list[Task]:
    query = select(Task).order_by(Task.id)
    if status is not None:
        query = query.where(Task.status == status)
    return list(db.scalars(query).all())


def list_events(db: Session, start: date, end: date) -> list[Event]:
    """Wydarzenia nachodzące na dni od `start` do `end` włącznie, bez odwołanych."""
    range_start = datetime.combine(start, time.min)
    range_end = datetime.combine(end + timedelta(days=1), time.min)
    query = (
        select(Event)
        .where(
            Event.start < range_end,
            Event.end > range_start,
            Event.is_cancelled.is_(False),
        )
        .order_by(Event.start, Event.id)
    )
    return list(db.scalars(query).all())


def create_task(db: Session, data: TaskCreate) -> Task:
    task = Task(**data.model_dump())
    db.add(task)
    db.flush()
    return task


def update_task(db: Session, task: Task, patch: TaskUpdate) -> Task:
    merged = merge_patch(TaskCreate, TaskRead.model_validate(task), patch)
    for field, value in merged.model_dump().items():
        setattr(task, field, value)
    db.flush()
    return task


def delete_task(db: Session, task: Task) -> None:
    db.delete(task)
    db.flush()


def create_event(db: Session, data: EventCreate) -> Event:
    event = Event(**data.model_dump())
    db.add(event)
    db.flush()
    return event


def update_event(db: Session, event: Event, patch: EventUpdate) -> Event:
    stored = EventRead.model_validate(event)
    merged = merge_patch(EventCreate, stored, patch)
    changed = merged.model_dump() != stored.model_dump(
        include=set(EventCreate.model_fields)
    )
    for field, value in merged.model_dump().items():
        setattr(event, field, value)
    # Termin z reguły odłącza się tylko przy faktycznej zmianie; „Zapisz” bez zmian
    # zostawia go pod regułą (np. zmiana sali w zajęciach nadal go obejmie).
    if event.series_id is not None and changed:
        event.is_detached = True
    db.flush()
    return event


def delete_event(db: Session, event: Event) -> None:
    if event.series_id is not None:
        event.is_cancelled = True
    else:
        db.delete(event)
    db.flush()
