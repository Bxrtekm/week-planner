from app import config


def test_assistant_status_with_key(client, monkeypatch):
    monkeypatch.setattr(config, "GEMINI_API_KEY", "tajny-klucz-123")
    monkeypatch.setattr(config, "GEMINI_MODEL", "gemini-3.5-flash-lite")
    response = client.get("/api/assistant")
    assert response.status_code == 200
    assert response.json() == {"configured": True, "model": "gemini-3.5-flash-lite"}


def test_assistant_status_without_key(client, monkeypatch):
    monkeypatch.setattr(config, "GEMINI_API_KEY", None)
    response = client.get("/api/assistant")
    assert response.status_code == 200
    assert response.json()["configured"] is False


def test_assistant_status_never_returns_key(client, monkeypatch):
    monkeypatch.setattr(config, "GEMINI_API_KEY", "tajny-klucz-123")
    response = client.get("/api/assistant")
    assert "tajny-klucz-123" not in response.text
