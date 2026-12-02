from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, field_validator, model_validator

from app.schemas import LocalDateTime

EventKind = Literal["class", "exam", "meeting", "work", "other"]


class EventCreate(BaseModel):
    title: str
    description: str | None = None
    location: str | None = None
    start: LocalDateTime
    end: LocalDateTime
    kind: EventKind = "other"

    @field_validator("title")
    @classmethod
    def title_not_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Tytuł nie może być pusty")
        return value

    @model_validator(mode="after")
    def check_range(self):
        if self.end <= self.start:
            raise ValueError("Koniec wydarzenia musi być po początku")
        return self


class EventUpdate(BaseModel):
    """Wszystkie pola opcjonalne; wynik scalenia waliduje `EventCreate`."""

    title: str | None = None
    description: str | None = None
    location: str | None = None
    start: LocalDateTime | None = None
    end: LocalDateTime | None = None
    kind: EventKind | None = None


class EventRead(EventCreate):
    model_config = ConfigDict(from_attributes=True)

    id: int
    series_id: int | None = None
    occurrence_date: date | None = None
    is_detached: bool = False
