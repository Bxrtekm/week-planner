import threading
from collections import Counter

import pytest
from sqlalchemy import event as sa_event

from app import database
from app.models import Event

SEMESTER = {"name": "Zimowy", "start_date": "2026-10-01", "end_date": "2026-10-25"}
CLASS = {
    "subject": "Algebra",
    "form": "lecture",
    "weekday": 3,
    "start_time": "10:00:00",
    "end_time": "11:30:00",
    "weeks": "AB",
}


def _setup(client, with_class=True):
    assert client.put("/api/semester", json=SEMESTER).status_code == 200
    if with_class:
        response = client.post("/api/semester/classes", json=CLASS)
        assert response.status_code == 201
        return response.json()


def test_get_semester_returns_null_when_missing(client):
    response = client.get("/api/semester")
    assert response.status_code == 200
    assert response.json() is None


def test_put_semester_creates_weeks(client):
    response = client.put("/api/semester", json=SEMESTER)
    assert response.status_code == 200
    assert response.json()["occurrences"] == 0
    assert response.json()["item"]["name"] == "Zimowy"
    weeks = client.get("/api/semester/weeks").json()
    assert [(w["week_start"], w["label"]) for w in weeks] == [
        ("2026-09-28", "A"),
        ("2026-10-05", "B"),
        ("2026-10-12", "A"),
        ("2026-10-19", "B"),
    ]


def test_put_semester_updates_existing(client):
    _setup(client)
    body = {**SEMESTER, "name": "Inny"}
    assert client.put("/api/semester", json=body).json()["item"]["name"] == "Inny"
    assert client.get("/api/semester").json()["name"] == "Inny"


def test_put_semester_rejects_end_before_start(client):
    body = {**SEMESTER, "end_date": "2026-09-01"}
    assert client.put("/api/semester", json=body).status_code == 422


def test_add_class_series_generates_occurrences(client):
    response = client.post("/api/semester/classes", json=CLASS)
    assert response.status_code == 409
    client.put("/api/semester", json=SEMESTER)
    response = client.post("/api/semester/classes", json=CLASS)
    assert response.status_code == 201
    assert response.json()["occurrences"] == 4


def test_patch_week_label_regenerates(client):
    _setup(client)
    response = client.patch("/api/semester/weeks/2026-10-05", json={"label": "off"})
    assert response.status_code == 200
    assert response.json()["occurrences"] == 3
    assert response.json()["item"]["label"] == "off"


def test_patch_unknown_week_returns_404(client):
    _setup(client, with_class=False)
    response = client.patch("/api/semester/weeks/2027-01-04", json={"label": "A"})
    assert response.status_code == 404


def test_class_series_requires_semester(client):
    assert client.post("/api/semester/classes", json=CLASS).status_code == 409


def test_exception_outside_semester_rejected(client):
    _setup(client, with_class=False)
    body = {"date": "2026-12-01", "kind": "day_off"}
    assert client.post("/api/semester/exceptions", json=body).status_code == 422


def test_swap_exception_requires_swap_fields(client):
    _setup(client, with_class=False)
    body = {"date": "2026-10-15", "kind": "swap"}
    assert client.post("/api/semester/exceptions", json=body).status_code == 422


def test_day_off_rejects_swap_fields(client):
    _setup(client, with_class=False)
    body = {"date": "2026-10-15", "kind": "day_off", "swap_weekday": 1}
    assert client.post("/api/semester/exceptions", json=body).status_code == 422


def test_duplicate_exception_date_returns_409(client):
    _setup(client, with_class=False)
    body = {"date": "2026-10-15", "kind": "day_off"}
    assert client.post("/api/semester/exceptions", json=body).status_code == 201
    assert client.post("/api/semester/exceptions", json=body).status_code == 409


def test_adding_day_off_reduces_occurrences(client):
    _setup(client)
    body = {"date": "2026-10-15", "kind": "day_off", "note": "Święto"}
    response = client.post("/api/semester/exceptions", json=body)
    assert response.status_code == 201
    assert response.json()["occurrences"] == 3
    exception_id = response.json()["item"]["id"]
    deleted = client.delete(f"/api/semester/exceptions/{exception_id}")
    assert deleted.status_code == 200
    assert deleted.json() == {"occurrences": 4}


def test_patch_exception_to_swap(client):
    _setup(client, with_class=False)
    body = {"date": "2026-10-15", "kind": "day_off"}
    created = client.post("/api/semester/exceptions", json=body).json()
    url = f"/api/semester/exceptions/{created['item']['id']}"
    assert client.patch(url, json={"kind": "swap"}).status_code == 422
    response = client.patch(
        url, json={"kind": "swap", "swap_weekday": 0, "swap_week_label": "A"}
    )
    assert response.status_code == 200
    assert response.json()["item"]["swap_weekday"] == 0


def test_delete_class_series_removes_occurrences(client):
    item = _setup(client)["item"]
    response = client.delete(f"/api/semester/classes/{item['id']}")
    assert response.status_code == 200
    assert response.json() == {"occurrences": 0}
    events = client.get(
        "/api/events", params={"start": "2026-10-01", "end": "2026-10-25"}
    )
    assert events.json() == []


def test_patch_class_series_validates_times(client):
    item = _setup(client)["item"]
    url = f"/api/semester/classes/{item['id']}"
    assert client.patch(url, json={"end_time": "09:00:00"}).status_code == 422
    response = client.patch(url, json={"room": "204"})
    assert response.status_code == 200
    assert response.json()["item"]["room"] == "204"
    assert response.json()["occurrences"] == 4


def _class_pairs(client):
    events = client.get(
        "/api/events", params={"start": "2026-10-01", "end": "2026-10-25"}
    ).json()
    return Counter(
        (e["series_id"], e["occurrence_date"]) for e in events if e["series_id"]
    )


def test_concurrent_week_changes_keep_one_event_per_occurrence(client):
    """Dwa równoczesne PATCH-e tygodni (np. szybkie klikanie kafelków).

    Słuchacz `before_flush` zatrzymuje regenerację tuż przed zapisem usunięć
    terminów, aż druga dojdzie do tego samego miejsca. Bez serializacji obie
    czytają te same stare terminy i obie wstawiają ich komplet od nowa.
    """
    series_id = _setup(client)["item"]["id"]
    barrier = threading.Barrier(2, timeout=1)

    def wait_for_other_request(session, flush_context, instances):
        if any(isinstance(obj, Event) for obj in session.deleted):
            try:
                barrier.wait()
            except threading.BrokenBarrierError:
                pass  # druga regeneracja czeka na swoją kolej, tak ma być

    statuses = []

    def switch_off(week_start):
        response = client.patch(
            f"/api/semester/weeks/{week_start}", json={"label": "off"}
        )
        statuses.append(response.status_code)

    sa_event.listen(database.SessionLocal, "before_flush", wait_for_other_request)
    try:
        threads = [
            threading.Thread(target=switch_off, args=(week_start,))
            for week_start in ("2026-10-05", "2026-10-12")
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
    finally:
        sa_event.remove(database.SessionLocal, "before_flush", wait_for_other_request)

    assert statuses == [200, 200]
    assert _class_pairs(client) == {
        (series_id, "2026-10-01"): 1,
        (series_id, "2026-10-22"): 1,
    }


def test_failed_regeneration_does_not_save_week_label(client, monkeypatch):
    series_id = _setup(client)["item"]["id"]

    def broken_generator(*args, **kwargs):
        raise RuntimeError("awaria regeneracji")

    monkeypatch.setattr(
        "app.services.regeneration.generate_occurrences", broken_generator
    )
    with pytest.raises(RuntimeError):
        client.patch("/api/semester/weeks/2026-10-05", json={"label": "off"})
    monkeypatch.undo()

    weeks = {
        w["week_start"]: w["label"] for w in client.get("/api/semester/weeks").json()
    }
    assert weeks["2026-10-05"] == "B"
    assert sum(_class_pairs(client).values()) == 4
    assert (series_id, "2026-10-08") in _class_pairs(client)
