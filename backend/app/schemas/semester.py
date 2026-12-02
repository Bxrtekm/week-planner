import datetime as dt
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

WeekLabel = Literal["A", "B", "off"]
SeriesWeeks = Literal["A", "B", "AB"]
ExceptionKind = Literal["day_off", "swap"]
ClassForm = Literal["lecture", "exercises", "lab", "seminar", "other"]


class SemesterWrite(BaseModel):
    name: str
    start_date: dt.date
    end_date: dt.date

    @field_validator("name")
    @classmethod
    def name_not_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Nazwa semestru nie może być pusta")
        return value

    @model_validator(mode="after")
    def check_range(self):
        if self.end_date < self.start_date:
            raise ValueError("Koniec semestru nie może być przed początkiem")
        return self


class SemesterRead(SemesterWrite):
    model_config = ConfigDict(from_attributes=True)

    id: int


class WeekRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    week_start: dt.date
    label: WeekLabel


class WeekUpdate(BaseModel):
    label: WeekLabel


class ExceptionCreate(BaseModel):
    date: dt.date
    kind: ExceptionKind
    note: str | None = None
    swap_weekday: int | None = Field(default=None, ge=0, le=6)
    swap_week_label: Literal["A", "B"] | None = None

    @model_validator(mode="after")
    def check_swap_fields(self):
        has_swap = self.swap_weekday is not None and self.swap_week_label is not None
        has_any = self.swap_weekday is not None or self.swap_week_label is not None
        if self.kind == "swap" and not has_swap:
            raise ValueError("Zamiana wymaga swap_weekday i swap_week_label")
        if self.kind == "day_off" and has_any:
            raise ValueError("Dzień wolny nie przyjmuje pól swap_*")
        return self


class ExceptionUpdate(BaseModel):
    date: dt.date | None = None
    kind: ExceptionKind | None = None
    note: str | None = None
    swap_weekday: int | None = None
    swap_week_label: Literal["A", "B"] | None = None


class ExceptionRead(ExceptionCreate):
    model_config = ConfigDict(from_attributes=True)

    id: int


class ClassCreate(BaseModel):
    subject: str
    form: ClassForm
    weekday: int = Field(ge=0, le=6)
    start_time: dt.time
    end_time: dt.time
    weeks: SeriesWeeks = "AB"
    room: str | None = None
    lecturer: str | None = None

    @field_validator("subject")
    @classmethod
    def subject_not_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Przedmiot nie może być pusty")
        return value

    @model_validator(mode="after")
    def check_times(self):
        if self.end_time <= self.start_time:
            raise ValueError("Koniec zajęć musi być po początku")
        return self


class ClassUpdate(BaseModel):
    subject: str | None = None
    form: ClassForm | None = None
    weekday: int | None = None
    start_time: dt.time | None = None
    end_time: dt.time | None = None
    weeks: SeriesWeeks | None = None
    room: str | None = None
    lecturer: str | None = None


class ClassRead(ClassCreate):
    model_config = ConfigDict(from_attributes=True)

    id: int
