from sqlalchemy import select

from app.models import Event


def _create(client, **fields):
    payload = {
        "title": "Egzamin",
        "start": "2026-11-18T10:00:00",
        "end": "2026-11-18T11:30:00",
        "kind": "exam",
        **fields,
    }
    r = client.post("/api/events", json=payload)
    assert r.status_code == 201
    return r.json()


def test_create_and_list_event_in_range(client):
    event = _create(client)
    assert event["is_detached"] is False and event["series_id"] is None
    r = client.get("/api/events?start=2026-11-16&end=2026-11-22")
    assert [e["id"] for e in r.json()] == [event["id"]]
    r = client.get("/api/events?start=2026-11-23&end=2026-11-29")
    assert r.json() == []


def test_event_end_must_be_after_start(client):
    r = client.post(
        "/api/events",
        json={
            "title": "A",
            "start": "2026-11-18T10:00:00",
            "end": "2026-11-18T10:00:00",
            "kind": "other",
        },
    )
    assert r.status_code == 422


def test_invalid_kind_rejected(client):
    r = client.post(
        "/api/events",
        json={
            "title": "A",
            "start": "2026-11-18T10:00:00",
            "end": "2026-11-18T11:00:00",
            "kind": "party",
        },
    )
    assert r.status_code == 422


def test_patch_event_end_before_existing_start(client):
    event = _create(client)
    r = client.patch(f"/api/events/{event['id']}", json={"end": "2026-11-18T09:00:00"})
    assert r.status_code == 422


def test_patch_series_occurrence_marks_detached(client, class_occurrence):
    events = client.get("/api/events?start=2026-10-01&end=2026-10-11").json()
    assert len(events) == 2 and events[0]["series_id"] is not None
    r = client.patch(f"/api/events/{events[0]['id']}", json={"location": "301"})
    assert r.status_code == 200
    assert r.json()["location"] == "301"
    assert r.json()["is_detached"] is True


def test_patch_series_occurrence_without_changes_keeps_it_attached(
    client, class_occurrence
):
    _, series = class_occurrence
    occurrence = client.get("/api/events?start=2026-10-01&end=2026-10-11").json()[0]
    fields = ("title", "kind", "start", "end", "location", "description")
    unchanged = {field: occurrence[field] for field in fields}
    r = client.patch(f"/api/events/{occurrence['id']}", json=unchanged)
    assert r.status_code == 200
    assert r.json()["is_detached"] is False
    client.patch(f"/api/semester/classes/{series.id}", json={"room": "305"})
    events = client.get("/api/events?start=2026-10-01&end=2026-10-11").json()
    assert [e["location"] for e in events] == ["305", "305"]


def test_delete_series_occurrence_cancels_instead_of_deleting(
    client, db, class_occurrence
):
    events = client.get("/api/events?start=2026-10-01&end=2026-10-11").json()
    event_id = events[0]["id"]
    assert client.delete(f"/api/events/{event_id}").status_code == 204
    remaining = client.get("/api/events?start=2026-10-01&end=2026-10-11").json()
    assert event_id not in [e["id"] for e in remaining]
    assert db.get(Event, event_id).is_cancelled is True


def test_delete_plain_event_removes_it(client, db):
    event = _create(client)
    assert client.delete(f"/api/events/{event['id']}").status_code == 204
    assert db.scalars(select(Event)).all() == []


def test_missing_event_returns_404(client):
    assert client.patch("/api/events/999", json={"title": "x"}).status_code == 404
    assert client.delete("/api/events/999").status_code == 404
