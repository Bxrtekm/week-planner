from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Event
from app.schemas.events import EventCreate, EventRead, EventUpdate
from app.services import plan_changes

router = APIRouter(prefix="/events", tags=["events"])


def _get_or_404(db: Session, event_id: int) -> Event:
    event = db.get(Event, event_id)
    if event is None:
        raise HTTPException(status_code=404, detail="Nie znaleziono wydarzenia")
    return event


@router.get("", response_model=list[EventRead])
def list_events(start: date, end: date, db: Session = Depends(get_db)):
    return plan_changes.list_events(db, start, end)


@router.post("", response_model=EventRead, status_code=201)
def create_event(payload: EventCreate, db: Session = Depends(get_db)):
    event = plan_changes.create_event(db, payload)
    db.commit()
    return event


@router.patch("/{event_id}", response_model=EventRead)
def update_event(event_id: int, payload: EventUpdate, db: Session = Depends(get_db)):
    event = _get_or_404(db, event_id)
    plan_changes.update_event(db, event, payload)
    db.commit()
    return event


@router.delete("/{event_id}", status_code=204)
def delete_event(event_id: int, db: Session = Depends(get_db)):
    plan_changes.delete_event(db, _get_or_404(db, event_id))
    db.commit()
    return Response(status_code=204)
