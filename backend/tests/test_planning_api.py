from datetime import datetime

import pytest

from app.main import app
from app.models import Task
from app.routers.planning import current_time

NOW = datetime(2026, 12, 9, 7, 0)  # środa rano


@pytest.fixture
def at_now(client):
    app.dependency_overrides[current_time] = lambda: NOW
    yield client
    app.dependency_overrides.pop(current_time, None)


def add_task(db, title, minutes, **fields):
    db.add(Task(title=title, estimated_minutes=minutes, **fields))
    db.commit()


def test_plan_day_endpoint_creates_message_and_proposal(at_now, db):
    add_task(db, "Sprawozdanie z fizyki", 90)
    response = at_now.post("/api/planning/day", json={"date": "2026-12-09"})
    assert response.status_code == 201
    body = response.json()
    assert body["proposal"]["kind"] == "schedule_plan"
    assert body["proposal"]["summary"] == "Plan dnia · śr 9.12: 1 zadanie"
    assert "_target" not in body["proposal"]["payload"]["items"][0]

    chat = at_now.get("/api/chat").json()
    message = chat["messages"][-1]
    assert message["id"] == body["message_id"]
    assert message["role"] == "assistant"
    assert message["content"] == "Oto propozycja planu na śr 9.12:"
    assert [p["id"] for p in message["proposals"]] == [body["proposal"]["id"]]


def test_plan_day_endpoint_defaults_to_today(at_now, db):
    add_task(db, "Nowe", 30)
    response = at_now.post("/api/planning/day", json={})
    assert response.status_code == 201
    assert response.json()["proposal"]["payload"]["date"] == "2026-12-09"


def test_plan_day_endpoint_nothing_to_plan_returns_200_message(at_now):
    response = at_now.post("/api/planning/day", json={"date": "2026-12-09"})
    assert response.status_code == 200
    assert response.json() == {"message": "Nie ma zadań do zaplanowania."}


def test_plan_day_endpoint_past_day_422(at_now, db):
    add_task(db, "Nowe", 30)
    response = at_now.post("/api/planning/day", json={"date": "2026-12-08"})
    assert response.status_code == 422
    assert response.json()["detail"] == "Nie można planować dnia, który już minął."


def test_catch_up_endpoint(at_now, db):
    add_task(
        db,
        "Zaległe",
        60,
        scheduled_start=datetime(2026, 12, 8, 10),
        scheduled_end=datetime(2026, 12, 8, 11),
    )
    response = at_now.post("/api/planning/catch-up")
    assert response.status_code == 201
    body = response.json()
    assert body["proposal"]["summary"] == "Przeplanowanie: 1 zadanie"
    message = at_now.get("/api/chat").json()["messages"][-1]
    assert message["content"] == "Oto propozycja przeniesienia niewykonanych zadań:"


def test_catch_up_endpoint_nothing_missed(at_now):
    response = at_now.post("/api/planning/catch-up")
    assert response.status_code == 200
    assert response.json() == {
        "message": "Nie ma niewykonanych zadań do przeniesienia."
    }
