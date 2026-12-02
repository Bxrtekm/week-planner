import threading
from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import CalendarException, ClassSeries, Semester, SemesterWeek
from app.schemas import merge_patch
from app.schemas.semester import (
    ClassCreate,
    ClassRead,
    ClassUpdate,
    ExceptionCreate,
    ExceptionRead,
    ExceptionUpdate,
    SemesterRead,
    SemesterWrite,
    WeekRead,
    WeekUpdate,
)
from app.services.regeneration import regenerate_occurrences, sync_week_labels

router = APIRouter(prefix="/semester", tags=["semester"])

# Zmiany planu zajęć razem z przeliczeniem terminów wykonują się po jednej. Bez tego
# dwa równoczesne żądania (np. szybkie klikanie kafelków tygodni) czytają te same
# stare terminy i oba wstawiają ich komplet, więc każdy termin jest dwa razy.
_timetable_lock = threading.Lock()


def _current_semester(db: Session) -> Semester | None:
    return db.scalars(select(Semester).order_by(Semester.id)).first()


def _require_semester(db: Session) -> Semester:
    semester = _current_semester(db)
    if semester is None:
        raise HTTPException(status_code=409, detail="Najpierw ustaw semestr")
    return semester


def _refresh(db: Session, semester: Semester) -> int:
    """Synchronizuje tygodnie, przelicza terminy i zatwierdza całość.

    Zmiana wywołującego i przeliczenie trafiają do bazy w jednej transakcji, więc
    błąd przeliczenia cofa też samą zmianę. Zwraca liczbę terminów.
    """
    db.flush()
    sync_week_labels(db, semester)
    occurrences = regenerate_occurrences(db)
    db.commit()
    return occurrences


def _check_in_semester(semester: Semester, day: date) -> None:
    if not semester.start_date <= day <= semester.end_date:
        raise HTTPException(status_code=422, detail="Data poza semestrem")


def _check_unique_date(
    db: Session, semester: Semester, day: date, own_id: int | None = None
) -> None:
    existing = db.scalars(
        select(CalendarException).where(
            CalendarException.semester_id == semester.id,
            CalendarException.date == day,
        )
    ).first()
    if existing is not None and existing.id != own_id:
        raise HTTPException(status_code=409, detail="Na ten dzień jest już wyjątek")


@router.get("", response_model=SemesterRead | None)
def get_semester(db: Session = Depends(get_db)):
    return _current_semester(db)


@router.put("")
def put_semester(payload: SemesterWrite, db: Session = Depends(get_db)):
    with _timetable_lock:
        semester = _current_semester(db)
        if semester is None:
            semester = Semester(**payload.model_dump())
            db.add(semester)
        else:
            for field, value in payload.model_dump().items():
                setattr(semester, field, value)
        occurrences = _refresh(db, semester)
    return {"item": SemesterRead.model_validate(semester), "occurrences": occurrences}


@router.get("/weeks", response_model=list[WeekRead])
def list_weeks(db: Session = Depends(get_db)):
    semester = _current_semester(db)
    if semester is None:
        return []
    return db.scalars(
        select(SemesterWeek)
        .where(SemesterWeek.semester_id == semester.id)
        .order_by(SemesterWeek.week_start)
    ).all()


@router.patch("/weeks/{week_start}")
def update_week(week_start: date, payload: WeekUpdate, db: Session = Depends(get_db)):
    with _timetable_lock:
        semester = _require_semester(db)
        week = db.scalars(
            select(SemesterWeek).where(
                SemesterWeek.semester_id == semester.id,
                SemesterWeek.week_start == week_start,
            )
        ).first()
        if week is None:
            raise HTTPException(status_code=404, detail="Nie znaleziono tygodnia")
        week.label = payload.label
        occurrences = _refresh(db, semester)
    return {"item": WeekRead.model_validate(week), "occurrences": occurrences}


def _get_exception_or_404(db: Session, exception_id: int) -> CalendarException:
    item = db.get(CalendarException, exception_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Nie znaleziono wyjątku")
    return item


@router.get("/exceptions", response_model=list[ExceptionRead])
def list_exceptions(db: Session = Depends(get_db)):
    return db.scalars(select(CalendarException).order_by(CalendarException.date)).all()


@router.post("/exceptions", status_code=201)
def create_exception(payload: ExceptionCreate, db: Session = Depends(get_db)):
    with _timetable_lock:
        semester = _require_semester(db)
        _check_in_semester(semester, payload.date)
        _check_unique_date(db, semester, payload.date)
        item = CalendarException(semester_id=semester.id, **payload.model_dump())
        db.add(item)
        occurrences = _refresh(db, semester)
    return {"item": ExceptionRead.model_validate(item), "occurrences": occurrences}


@router.patch("/exceptions/{exception_id}")
def update_exception(
    exception_id: int, payload: ExceptionUpdate, db: Session = Depends(get_db)
):
    with _timetable_lock:
        semester = _require_semester(db)
        item = _get_exception_or_404(db, exception_id)
        stored = ExceptionRead.model_validate(item)
        merged = merge_patch(ExceptionCreate, stored, payload)
        _check_in_semester(semester, merged.date)
        _check_unique_date(db, semester, merged.date, own_id=item.id)
        for field, value in merged.model_dump().items():
            setattr(item, field, value)
        occurrences = _refresh(db, semester)
    return {"item": ExceptionRead.model_validate(item), "occurrences": occurrences}


@router.delete("/exceptions/{exception_id}")
def delete_exception(exception_id: int, db: Session = Depends(get_db)):
    with _timetable_lock:
        semester = _require_semester(db)
        item = _get_exception_or_404(db, exception_id)
        db.delete(item)
        occurrences = _refresh(db, semester)
    return {"occurrences": occurrences}


def _get_class_or_404(db: Session, class_id: int) -> ClassSeries:
    item = db.get(ClassSeries, class_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Nie znaleziono zajęć")
    return item


@router.get("/classes", response_model=list[ClassRead])
def list_classes(db: Session = Depends(get_db)):
    return db.scalars(
        select(ClassSeries).order_by(ClassSeries.weekday, ClassSeries.start_time)
    ).all()


@router.post("/classes", status_code=201)
def create_class(payload: ClassCreate, db: Session = Depends(get_db)):
    with _timetable_lock:
        semester = _require_semester(db)
        item = ClassSeries(semester_id=semester.id, **payload.model_dump())
        db.add(item)
        occurrences = _refresh(db, semester)
    return {"item": ClassRead.model_validate(item), "occurrences": occurrences}


@router.patch("/classes/{class_id}")
def update_class(class_id: int, payload: ClassUpdate, db: Session = Depends(get_db)):
    with _timetable_lock:
        semester = _require_semester(db)
        item = _get_class_or_404(db, class_id)
        merged = merge_patch(ClassCreate, ClassRead.model_validate(item), payload)
        for field, value in merged.model_dump().items():
            setattr(item, field, value)
        occurrences = _refresh(db, semester)
    return {"item": ClassRead.model_validate(item), "occurrences": occurrences}


@router.delete("/classes/{class_id}")
def delete_class(class_id: int, db: Session = Depends(get_db)):
    with _timetable_lock:
        semester = _require_semester(db)
        item = _get_class_or_404(db, class_id)
        db.delete(item)
        occurrences = _refresh(db, semester)
    return {"occurrences": occurrences}
