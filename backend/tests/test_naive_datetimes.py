TASK = {"title": "Zadanie", "estimated_minutes": 30}
EVENT = {
    "title": "Spotkanie",
    "start": "2026-12-03T10:00:00",
    "end": "2026-12-03T11:00:00",
}


def test_task_with_utc_deadline_is_rejected(client):
    response = client.post(
        "/api/tasks", json={**TASK, "deadline": "2026-12-05T12:00:00Z"}
    )
    assert response.status_code == 422


def test_event_with_offset_is_rejected(client):
    response = client.post(
        "/api/events", json={**EVENT, "start": "2026-12-03T10:00:00+01:00"}
    )
    assert response.status_code == 422


def test_patch_with_timezone_is_rejected(client):
    created = client.post("/api/tasks", json=TASK).json()
    response = client.patch(
        f"/api/tasks/{created['id']}",
        json={
            "scheduled_start": "2026-12-05T10:00:00Z",
            "scheduled_end": "2026-12-05T11:00:00Z",
        },
    )
    assert response.status_code == 422


def test_naive_datetime_still_accepted(client):
    response = client.post(
        "/api/tasks", json={**TASK, "deadline": "2026-12-05T12:00:00"}
    )
    assert response.status_code == 201
