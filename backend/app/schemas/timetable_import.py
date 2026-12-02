"""Szkic planu zajęć odczytany ze zdjęć i jego walidacja przy zatwierdzeniu.

Szkic to zwykły słownik (zapisany jako treść propozycji `import_timetable`).
Pola pomocnicze (`uncertain`, `warnings`) są przy walidacji pomijane.
"""

import datetime as dt
from typing import Any

from pydantic import BaseModel, field_validator, model_validator

from app.schemas.semester import (
    ClassCreate,
    ExceptionCreate,
    SemesterWrite,
    WeekLabel,
)


class DraftWeek(BaseModel):
    week_start: dt.date
    label: WeekLabel

    @field_validator("week_start")
    @classmethod
    def must_be_monday(cls, value: dt.date) -> dt.date:
        if value.weekday() != 0:
            raise ValueError("Tydzień musi zaczynać się w poniedziałek")
        return value


class ImportDraft(BaseModel):
    """Kompletny szkic do zapisania: semestr z datami jest wymagany."""

    semester: SemesterWrite
    week_labels: list[DraftWeek] = []
    exceptions: list[ExceptionCreate] = []
    classes: list[ClassCreate] = []

    @model_validator(mode="after")
    def check_dates(self):
        start, end = self.semester.start_date, self.semester.end_date
        first_monday = start - dt.timedelta(days=start.weekday())
        weeks = [week.week_start for week in self.week_labels]
        if any(not first_monday <= week <= end for week in weeks):
            raise ValueError("Tydzień poza semestrem")
        if len(set(weeks)) != len(weeks):
            raise ValueError("Ten sam tydzień podano kilka razy")
        days = [item.date for item in self.exceptions]
        if any(not start <= day <= end for day in days):
            raise ValueError("Data wyjątku poza semestrem")
        if len(set(days)) != len(days):
            raise ValueError("Na jeden dzień podano kilka wyjątków")
        return self


class ImportRead(BaseModel):
    proposal_id: int
    draft: dict[str, Any]
