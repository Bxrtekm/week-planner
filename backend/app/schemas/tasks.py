from typing import Literal

from pydantic import BaseModel, ConfigDict, field_validator, model_validator

from app.schemas import LocalDateTime

Priority = Literal["low", "medium", "high"]
Status = Literal["todo", "done"]


class TaskCreate(BaseModel):
    title: str
    description: str | None = None
    deadline: LocalDateTime | None = None
    priority: Priority = "medium"
    estimated_minutes: int
    status: Status = "todo"
    scheduled_start: LocalDateTime | None = None
    scheduled_end: LocalDateTime | None = None

    @field_validator("title")
    @classmethod
    def title_not_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Tytuł nie może być pusty")
        return value

    @field_validator("estimated_minutes")
    @classmethod
    def estimate_positive(cls, value: int) -> int:
        if value <= 0:
            raise ValueError("Szacowany czas musi być większy od zera")
        return value

    @model_validator(mode="after")
    def check_schedule(self):
        start, end = self.scheduled_start, self.scheduled_end
        if (start is None) != (end is None):
            raise ValueError("Podaj oba terminy planowania albo żaden")
        if start is not None and end <= start:
            raise ValueError("Koniec planowania musi być po początku")
        return self


class TaskUpdate(BaseModel):
    """Wszystkie pola opcjonalne; wynik scalenia waliduje `TaskCreate`."""

    title: str | None = None
    description: str | None = None
    deadline: LocalDateTime | None = None
    priority: Priority | None = None
    estimated_minutes: int | None = None
    status: Status | None = None
    scheduled_start: LocalDateTime | None = None
    scheduled_end: LocalDateTime | None = None


class TaskRead(TaskCreate):
    model_config = ConfigDict(from_attributes=True)

    id: int
