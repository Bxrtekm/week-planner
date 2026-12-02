from datetime import datetime

from sqlalchemy import select

from app import config
from app.main import app
from app.models import ChatMessage
from app.routers.chat import get_chat_model_dependency, stream_turn
from app.services.llm import (
    NOT_CONFIGURED_MESSAGE,
    ModelRateLimited,
    TextDelta,
    ToolCall,
)
from tests.fakes import FakeChatModel


def _use_model(model):
    app.dependency_overrides[get_chat_model_dependency] = lambda: model


def _task_call():
    return ToolCall(
        "c1", "propose_create_task", {"title": "Nauka", "estimated_minutes": 60}
    )


def _post(client, model, content):
    _use_model(model)
    try:
        return client.post("/api/chat/messages", json={"content": content})
    finally:
        app.dependency_overrides.clear()


def test_get_chat_creates_conversation(client, monkeypatch):
    monkeypatch.setattr(config, "GEMINI_API_KEY", "klucz")
    body = client.get("/api/chat").json()
    assert body["configured"] is True
    assert body["messages"] == []
    assert client.get("/api/chat").json()["conversation_id"] == body["conversation_id"]
    monkeypatch.setattr(config, "GEMINI_API_KEY", None)
    assert client.get("/api/chat").json()["configured"] is False


def test_post_message_streams_events(client):
    model = FakeChatModel([[TextDelta("Dodaję."), _task_call()], [TextDelta("Ok")]])
    response = _post(client, model, "dodaj")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    text = response.text
    assert text.index("event: text") < text.index("event: proposal")
    assert text.index("event: proposal") < text.index("event: done")
    assert 'data: {"text": "Dodaję."}\n\n' in text
    messages = client.get("/api/chat").json()["messages"]
    assert [m["role"] for m in messages] == ["user", "assistant"]
    assert messages[1]["content"] == "Dodaję.\n\nOk"
    assert messages[1]["proposals"][0]["status"] == "pending"


def test_post_message_without_key_returns_503(client, monkeypatch):
    monkeypatch.setattr(config, "GEMINI_API_KEY", None)
    response = client.post("/api/chat/messages", json={"content": "cześć"})
    assert response.status_code == 503
    assert response.json()["detail"] == NOT_CONFIGURED_MESSAGE
    assert client.get("/api/chat").json()["messages"] == []


def test_blank_message_rejected(client):
    for content in ("", "   \n"):
        response = _post(client, FakeChatModel([]), content)
        assert response.status_code == 422


def test_new_conversation_starts_empty_history(client):
    _post(client, FakeChatModel([[TextDelta("Cześć")]]), "hej")
    old = client.get("/api/chat").json()
    assert len(old["messages"]) == 2
    new_id = client.post("/api/chat/new").json()["conversation_id"]
    assert new_id != old["conversation_id"]
    current = client.get("/api/chat").json()
    assert current["conversation_id"] == new_id
    assert current["messages"] == []


def test_history_returns_proposals_with_status(client):
    _post(client, FakeChatModel([[_task_call()], [TextDelta("Gotowe")]]), "dodaj")
    proposal = client.get("/api/chat").json()["messages"][1]["proposals"][0]
    assert client.post(f"/api/proposals/{proposal['id']}/apply").status_code == 200
    after = client.get("/api/chat").json()["messages"][1]["proposals"][0]
    assert after["status"] == "applied"


def test_model_error_event_ends_stream_without_done(client):
    model = FakeChatModel([[TextDelta("Zaczynam"), ModelRateLimited()]])
    text = _post(client, model, "x").text
    assert "event: error" in text
    assert "event: done" not in text


def test_closed_stream_saves_partial_reply(client, db):
    model = FakeChatModel([[TextDelta("Część "), TextDelta("dalej"), _task_call()]])
    stream = stream_turn(model, "pytanie", datetime.now())
    assert next(stream).startswith("event: text")
    stream.close()
    db.expire_all()
    rows = db.scalars(select(ChatMessage).order_by(ChatMessage.id)).all()
    assert [r.role for r in rows] == ["user", "assistant"]
    assert rows[1].content == "Część \n\n(Odpowiedź przerwana.)"
