"""Preferencje planowania (jeden wiersz `id = 1`)."""

from datetime import time

from sqlalchemy.orm import Session

from app.models import Preferences

DEFAULTS = {
    "weekday_start": time(8, 0),
    "weekday_end": time(20, 0),
    "weekend_start": time(10, 0),
    "weekend_end": time(18, 0),
    "break_minutes": 15,
}


def get_preferences(db: Session) -> Preferences:
    """Zwraca preferencje; przy pierwszym odczycie tworzy wiersz z domyślnymi."""
    preferences = db.get(Preferences, 1)
    if preferences is None:
        preferences = Preferences(id=1, **DEFAULTS)
        db.add(preferences)
        db.flush()
    return preferences
