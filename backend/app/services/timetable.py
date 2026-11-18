"""Generowanie terminów zajęć z reguł cyklicznych (czysta funkcja, bez bazy)."""

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

OFF = "off"


@dataclass(frozen=True)
class SeriesSpec:
    id: int
    weekday: int  # 0 = poniedziałek ... 6 = niedziela
    start_time: time
    end_time: time
    weeks: str  # "A", "B" lub "AB"


@dataclass(frozen=True)
class ExceptionSpec:
    date: date
    kind: str  # "day_off" lub "swap"
    swap_weekday: int | None = None
    swap_week_label: str | None = None


@dataclass(frozen=True)
class Occurrence:
    series_id: int
    occurrence_date: date
    start: datetime
    end: datetime


def monday_of(d: date) -> date:
    return d - timedelta(days=d.weekday())


def default_week_labels(
    start_date: date, end_date: date, existing: dict[date, str]
) -> dict[date, str]:
    """Etykiety tygodni semestru: istniejące zachowane, nowe na przemian A/B."""
    labels: dict[date, str] = {}
    last_label: str | None = None  # ostatnia etykieta nie-off
    week = monday_of(start_date)
    while week <= end_date:
        label = existing.get(week)
        if label is None:
            label = "B" if last_label == "A" else "A"
        labels[week] = label
        if label != OFF:
            last_label = label
        week += timedelta(days=7)
    return labels


def generate_occurrences(
    start_date: date,
    end_date: date,
    week_labels: dict[date, str],
    exceptions: list[ExceptionSpec],
    series: list[SeriesSpec],
) -> list[Occurrence]:
    exceptions_by_date = {e.date: e for e in exceptions}
    result: list[Occurrence] = []
    d = start_date
    while d <= end_date:
        week_label = week_labels.get(monday_of(d), OFF)
        d_next = d + timedelta(days=1)
        if week_label == OFF:
            d = d_next
            continue
        weekday, label = d.weekday(), week_label
        exc = exceptions_by_date.get(d)
        if exc is not None:
            if exc.kind == "day_off":
                d = d_next
                continue
            if exc.kind == "swap":
                weekday, label = exc.swap_weekday, exc.swap_week_label
        for s in series:
            if s.weekday == weekday and label is not None and label in s.weeks:
                result.append(
                    Occurrence(
                        s.id,
                        d,
                        datetime.combine(d, s.start_time),
                        datetime.combine(d, s.end_time),
                    )
                )
        d = d_next
    result.sort(key=lambda o: (o.occurrence_date, o.start, o.series_id))
    return result
