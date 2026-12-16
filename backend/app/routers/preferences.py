from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.preferences import PreferencesRead, PreferencesWrite, ThemePreference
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


# Osobny adres: zapis motywu i godzin nauki nie może nadpisywać się nawzajem.
@router.get("/theme", response_model=ThemePreference)
def read_theme(db: Session = Depends(get_db)):
    preferences = get_preferences(db)
    db.commit()
    return preferences


@router.put("/theme", response_model=ThemePreference)
def write_theme(payload: ThemePreference, db: Session = Depends(get_db)):
    preferences = get_preferences(db)
    preferences.theme = payload.theme
    db.commit()
    return preferences
