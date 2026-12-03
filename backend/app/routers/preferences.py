from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.preferences import PreferencesRead, PreferencesWrite
from app.services.preferences import get_preferences

router = APIRouter(prefix="/preferences", tags=["preferences"])


@router.get("", response_model=PreferencesRead)
def read_preferences(db: Session = Depends(get_db)):
    preferences = get_preferences(db)
    db.commit()
    return preferences


@router.put("", response_model=PreferencesRead)
def write_preferences(payload: PreferencesWrite, db: Session = Depends(get_db)):
    preferences = get_preferences(db)
    for field, value in payload.model_dump().items():
        setattr(preferences, field, value)
    db.commit()
    return preferences
