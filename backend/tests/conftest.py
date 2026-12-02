import pytest
from fastapi.testclient import TestClient

from app import database
from app.main import app


@pytest.fixture
def db_url(tmp_path):
    return f"sqlite:///{tmp_path / 'test.db'}"


@pytest.fixture
def client(db_url):
    database.init_db(db_url)
    with TestClient(app) as test_client:
        yield test_client
    database.SessionLocal = None


@pytest.fixture
def db(client):
    session = database.SessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def class_occurrence(db):
    from datetime import date, time

    from app.models import ClassSeries, Semester
    from app.services.regeneration import regenerate_occurrences, sync_week_labels

    semester = Semester(
        name="Zimowy", start_date=date(2026, 10, 1), end_date=date(2026, 10, 11)
    )
    db.add(semester)
    db.commit()
    series = ClassSeries(
        semester_id=semester.id,
        subject="Algebra",
        form="lecture",
        weekday=3,
        start_time=time(10, 0),
        end_time=time(11, 30),
        weeks="AB",
        room="204",
        lecturer="dr Nowak",
    )
    db.add(series)
    db.commit()
    sync_week_labels(db, semester)
    regenerate_occurrences(db)
    db.commit()
    return semester, series
