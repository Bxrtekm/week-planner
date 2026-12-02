from datetime import date, datetime, time, timedelta

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Event
from app.schemas import merge_patch
from app.schemas.events import EventCreate, EventRead, EventUpdate

router = APIRouter(prefix="/events", tags=["events"])


def _get_or_404(db: Session, event_id: int) -> Event:
    event = db.get(Event, event_id)
    if event is None:
        raise HTTPException(status_code=404, detail="Nie znaleziono wydarzenia")
    return event


@router.get("", response_model=list[EventRead])
def list_events(start: date, end: date, db: Session = Depends(get_db)):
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
    return db.scalars(query).all()


@router.post("", response_model=EventRead, status_code=201)
def create_event(payload: EventCreate, db: Session = Depends(get_db)):
    event = Event(**payload.model_dump())
    db.add(event)
    db.commit()
    return event


@router.patch("/{event_id}", response_model=EventRead)
def update_event(event_id: int, payload: EventUpdate, db: Session = Depends(get_db)):
    event = _get_or_404(db, event_id)
    stored = EventRead.model_validate(event)
    merged = merge_patch(EventCreate, stored, payload)
    changed = merged.model_dump() != stored.model_dump(
        include=set(EventCreate.model_fields)
    )
    for field, value in merged.model_dump().items():
        setattr(event, field, value)
    # Termin z reguły odłącza się tylko przy faktycznej zmianie; „Zapisz” bez zmian
    # zostawia go pod regułą (np. zmiana sali w zajęciach nadal go obejmie).
    if event.series_id is not None and changed:
        event.is_detached = True
    db.commit()
    return event


@router.delete("/{event_id}", status_code=204)
def delete_event(event_id: int, db: Session = Depends(get_db)):
    event = _get_or_404(db, event_id)
    if event.series_id is not None:
        event.is_cancelled = True
    else:
        db.delete(event)
    db.commit()
    return Response(status_code=204)
