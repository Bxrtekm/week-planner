from datetime import date, datetime

from app.models import CalendarException, Event, SemesterWeek
from app.services.regeneration import regenerate_occurrences, sync_week_labels


def _events(db, day):
    return db.query(Event).filter(Event.occurrence_date == day).all()


def test_regenerate_creates_events_for_whole_semester(db, class_occurrence):
    assert regenerate_occurrences(db) == 2
    events = db.query(Event).order_by(Event.start).all()
    assert [e.start for e in events] == [
        datetime(2026, 10, 1, 10, 0),
        datetime(2026, 10, 8, 10, 0),
    ]
    assert [e.end for e in events] == [
        datetime(2026, 10, 1, 11, 30),
        datetime(2026, 10, 8, 11, 30),
    ]
    for e in events:
        assert e.title == "Algebra (wykład)"
        assert e.location == "204"
        assert e.description == "dr Nowak"
        assert e.kind == "class"


def test_regenerate_keeps_detached_occurrence_that_still_matches(db, class_occurrence):
    _, series = class_occurrence
    event = _events(db, date(2026, 10, 1))[0]
    event.location = "Aula"
    event.is_detached = True
    series.room = "305"
    db.commit()
    regenerate_occurrences(db)
    assert _events(db, date(2026, 10, 1))[0].location == "Aula"
    assert _events(db, date(2026, 10, 8))[0].location == "305"
    assert db.query(Event).count() == 2


def test_regenerate_keeps_cancelled_occurrence(db, class_occurrence):
    event = _events(db, date(2026, 10, 8))[0]
    event.is_cancelled = True
    db.commit()
    assert regenerate_occurrences(db) == 1
    on_day = _events(db, date(2026, 10, 8))
    assert len(on_day) == 1
    assert on_day[0].is_cancelled


def test_regenerate_removes_detached_when_rule_no_longer_produces_it(
    db, class_occurrence
):
    _, series = class_occurrence
    _events(db, date(2026, 10, 1))[0].is_detached = True
    series.weekday = 4
    db.commit()
    regenerate_occurrences(db)
    assert _events(db, date(2026, 10, 1)) == []
    assert len(_events(db, date(2026, 10, 2))) == 1
    assert len(_events(db, date(2026, 10, 9))) == 1


def test_regenerate_removes_detached_when_day_becomes_day_off(db, class_occurrence):
    semester, _ = class_occurrence
    _events(db, date(2026, 10, 8))[0].is_detached = True
    db.add(
        CalendarException(
            semester_id=semester.id, date=date(2026, 10, 8), kind="day_off"
        )
    )
    db.commit()
    regenerate_occurrences(db)
    assert _events(db, date(2026, 10, 8)) == []


def test_deleting_series_removes_all_its_events(db, class_occurrence):
    _, series = class_occurrence
    assert db.query(Event).count() == 2
    db.delete(series)
    db.commit()
    assert db.query(Event).count() == 0


def test_sync_week_labels_preserves_existing_labels(db, class_occurrence):
    semester, _ = class_occurrence
    week = db.query(SemesterWeek).filter_by(week_start=date(2026, 10, 5)).one()
    week.label = "off"
    semester.end_date = date(2026, 10, 25)
    db.commit()
    sync_week_labels(db, semester)
    labels = {
        w.week_start: w.label
        for w in db.query(SemesterWeek).order_by(SemesterWeek.week_start)
    }
    assert labels == {
        date(2026, 9, 28): "A",
        date(2026, 10, 5): "off",
        date(2026, 10, 12): "B",
        date(2026, 10, 19): "A",
    }


def test_regenerate_without_semester_returns_zero(db):
    assert regenerate_occurrences(db) == 0
