def _create(client, **fields):
    payload = {"title": "Zadanie", "estimated_minutes": 30, **fields}
    r = client.post("/api/tasks", json=payload)
    assert r.status_code == 201
    return r.json()


def test_create_task_with_defaults(client):
    r = client.post(
        "/api/tasks", json={"title": "Sprawozdanie", "estimated_minutes": 90}
    )
    assert r.status_code == 201
    body = r.json()
    assert body["priority"] == "medium" and body["status"] == "todo"
    assert body["scheduled_start"] is None and body["deadline"] is None


def test_create_task_serializes_naive_datetimes(client):
    body = _create(client, deadline="2026-11-20T18:00:00")
    assert body["deadline"] == "2026-11-20T18:00:00"


def test_create_task_rejects_blank_title(client):
    r = client.post("/api/tasks", json={"title": "   ", "estimated_minutes": 30})
    assert r.status_code == 422


def test_create_task_rejects_non_positive_estimate(client):
    r = client.post("/api/tasks", json={"title": "A", "estimated_minutes": 0})
    assert r.status_code == 422


def test_create_task_rejects_invalid_enums(client):
    base = {"title": "A", "estimated_minutes": 30}
    assert client.post("/api/tasks", json={**base, "priority": "x"}).status_code == 422
    assert client.post("/api/tasks", json={**base, "status": "x"}).status_code == 422


def test_create_task_requires_both_schedule_fields(client):
    r = client.post(
        "/api/tasks",
        json={
            "title": "A",
            "estimated_minutes": 30,
            "scheduled_start": "2026-11-20T10:00:00",
        },
    )
    assert r.status_code == 422


def test_create_task_rejects_schedule_end_before_start(client):
    r = client.post(
        "/api/tasks",
        json={
            "title": "A",
            "estimated_minutes": 30,
            "scheduled_start": "2026-11-20T10:00:00",
            "scheduled_end": "2026-11-20T09:00:00",
        },
    )
    assert r.status_code == 422


def test_list_tasks_filters_by_status(client):
    _create(client, title="Jedno")
    _create(client, title="Drugie", status="done")
    assert len(client.get("/api/tasks").json()) == 2
    r = client.get("/api/tasks?status=todo")
    assert r.status_code == 200
    assert [t["title"] for t in r.json()] == ["Jedno"]
    assert client.get("/api/tasks?status=bogus").status_code == 422


def test_patch_task_partial_update(client):
    task = _create(client, priority="high", description="Opis")
    r = client.patch(f"/api/tasks/{task['id']}", json={"status": "done"})
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "done"
    assert {**task, "status": "done"} == body


def test_patch_rejects_only_start_on_unscheduled_task(client):
    task = _create(client)
    r = client.patch(
        f"/api/tasks/{task['id']}", json={"scheduled_start": "2026-11-20T10:00:00"}
    )
    assert r.status_code == 422
    tasks = client.get("/api/tasks").json()
    assert tasks[0]["scheduled_start"] is None


def test_patch_rejects_blank_title_and_saves_nothing(client):
    task = _create(client, title="Stary")
    r = client.patch(f"/api/tasks/{task['id']}", json={"title": " "})
    assert r.status_code == 422
    assert client.get("/api/tasks").json()[0]["title"] == "Stary"


def test_patch_can_unschedule_with_both_null(client):
    task = _create(
        client,
        scheduled_start="2026-11-20T10:00:00",
        scheduled_end="2026-11-20T11:00:00",
    )
    r = client.patch(
        f"/api/tasks/{task['id']}",
        json={"scheduled_start": None, "scheduled_end": None},
    )
    assert r.status_code == 200
    assert r.json()["scheduled_start"] is None and r.json()["scheduled_end"] is None


def test_delete_task(client):
    task = _create(client)
    assert client.delete(f"/api/tasks/{task['id']}").status_code == 204
    assert client.get("/api/tasks").json() == []


def test_missing_task_returns_404(client):
    assert client.patch("/api/tasks/999", json={"status": "done"}).status_code == 404
    assert client.delete("/api/tasks/999").status_code == 404
