from app.models import Proposal

DEFAULTS = {
    "weekday_start": "08:00:00",
    "weekday_end": "20:00:00",
    "weekend_start": "10:00:00",
    "weekend_end": "18:00:00",
    "break_minutes": 15,
}


def test_get_preferences_returns_defaults(client):
    response = client.get("/api/preferences")
    assert response.status_code == 200
    assert response.json() == DEFAULTS


def test_put_preferences_saves_and_returns(client):
    body = {
        "weekday_start": "07:30:00",
        "weekday_end": "21:00:00",
        "weekend_start": "09:00:00",
        "weekend_end": "15:00:00",
        "break_minutes": 10,
    }
    response = client.put("/api/preferences", json=body)
    assert response.status_code == 200
    assert response.json() == body
    assert client.get("/api/preferences").json() == body


def test_put_preferences_rejects_start_after_end(client):
    body = {**DEFAULTS, "weekend_start": "18:00:00", "weekend_end": "10:00:00"}
    response = client.put("/api/preferences", json=body)
    assert response.status_code == 422
    assert "Godziny nauki w weekend" in str(response.json())
    assert client.get("/api/preferences").json() == DEFAULTS


def test_put_preferences_rejects_break_out_of_range(client):
    for value in (-1, 121):
        response = client.put(
            "/api/preferences", json={**DEFAULTS, "break_minutes": value}
        )
        assert response.status_code == 422


def test_proposal_kind_schedule_plan_allowed(db):
    proposal = Proposal(kind="schedule_plan", payload="{}", summary="Plan dnia")
    db.add(proposal)
    db.commit()
    assert proposal.id is not None


def test_theme_defaults_to_system(client):
    response = client.get("/api/preferences/theme")
    assert response.status_code == 200
    assert response.json() == {"theme": "system"}


def test_theme_is_saved_independently_of_study_hours(client):
    hours = {**DEFAULTS, "break_minutes": 30}
    client.put("/api/preferences", json=hours)
    response = client.put("/api/preferences/theme", json={"theme": "dark"})
    assert response.status_code == 200
    assert response.json() == {"theme": "dark"}
    assert client.get("/api/preferences").json() == hours

    client.put("/api/preferences", json=DEFAULTS)
    assert client.get("/api/preferences/theme").json() == {"theme": "dark"}


def test_unknown_theme_is_rejected(client):
    response = client.put("/api/preferences/theme", json={"theme": "blue"})
    assert response.status_code == 422
    assert client.get("/api/preferences/theme").json() == {"theme": "system"}
