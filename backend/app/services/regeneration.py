"""Zapis wygenerowanych terminów zajęć w bazie z zachowaniem ręcznych poprawek.

Funkcje tylko wysyłają zmiany do bazy (`flush`), nie zatwierdzają transakcji:
robi to wywołujący, razem ze zmianą, która wymusiła przeliczenie.
"""

import threading

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    CalendarException,
    ClassSeries,
    Event,
    Semester,
    SemesterWeek,
)
from app.services.timetable import (
    ExceptionSpec,
    SeriesSpec,
    default_week_labels,
    generate_occurrences,
)

# Zmiany planu zajęć razem z przeliczeniem terminów wykonują się po jednej (blokadę
# trzyma się aż do commitu). Bez tego dwa równoczesne żądania (np. szybkie klikanie
# kafelków tygodni) czytają te same stare terminy i oba wstawiają ich komplet, więc
# każdy termin jest dwa razy.
TIMETABLE_LOCK = threading.Lock()

FORM_LABELS = {
    "lecture": "wykład",
    "exercises": "ćwiczenia",
    "lab": "laboratorium",
    "seminar": "seminarium",
    "other": "inne",
}


def sync_week_labels(db: Session, semester: Semester) -> None:
    """Dopasowuje wiersze SemesterWeek do zakresu dat semestru."""
    rows = {
        w.week_start: w
        for w in db.scalars(
            select(SemesterWeek).where(SemesterWeek.semester_id == semester.id)
        )
    }
    labels = default_week_labels(
        semester.start_date,
        semester.end_date,
        {start: row.label for start, row in rows.items()},
    )
    for week_start, row in rows.items():
        if week_start not in labels:
            db.delete(row)
    for week_start, label in labels.items():
        if week_start not in rows:
            db.add(
                SemesterWeek(
                    semester_id=semester.id, week_start=week_start, label=label
                )
            )
    db.flush()


def regenerate_occurrences(db: Session) -> int:
    """Przelicza terminy zajęć dla całego semestru; zwraca liczbę aktywnych."""
    semester = db.scalars(select(Semester).order_by(Semester.id)).first()
    if semester is None:
        return 0

    week_labels = {
        w.week_start: w.label
        for w in db.scalars(
            select(SemesterWeek).where(SemesterWeek.semester_id == semester.id)
        )
    }
    exceptions = [
        ExceptionSpec(e.date, e.kind, e.swap_weekday, e.swap_week_label)
        for e in db.scalars(
            select(CalendarException).where(
                CalendarException.semester_id == semester.id
            )
        )
    ]
    all_series = list(
        db.scalars(select(ClassSeries).where(ClassSeries.semester_id == semester.id))
    )
    series_by_id = {s.id: s for s in all_series}
    specs = [
        SeriesSpec(s.id, s.weekday, s.start_time, s.end_time, s.weeks)
        for s in all_series
    ]
    occurrences = generate_occurrences(
        semester.start_date, semester.end_date, week_labels, exceptions, specs
    )
    wanted = {(o.series_id, o.occurrence_date) for o in occurrences}

    kept: set[tuple[int, object]] = set()
    for event in db.scalars(select(Event).where(Event.series_id.is_not(None))):
        pair = (event.series_id, event.occurrence_date)
        if (event.is_detached or event.is_cancelled) and pair in wanted:
            kept.add(pair)
        else:
            db.delete(event)

    for occ in occurrences:
        if (occ.series_id, occ.occurrence_date) in kept:
            continue
        series = series_by_id[occ.series_id]
        db.add(
            Event(
                title=f"{series.subject} ({FORM_LABELS[series.form]})",
                description=series.lecturer,
                location=series.room,
                start=occ.start,
                end=occ.end,
                kind="class",
                series_id=series.id,
                occurrence_date=occ.occurrence_date,
            )
        )
    db.flush()

    return db.scalar(
        select(func.count())
        .select_from(Event)
        .where(Event.series_id.is_not(None), Event.is_cancelled.is_(False))
    )
