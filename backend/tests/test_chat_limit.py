from datetime import datetime, timedelta

import pytest
from sqlalchemy import func, select

from app.main import app
from app.models import ChatMessage, Conversation
from app.routers.chat import get_chat_model_dependency
from app.services.chat_limit import ChatLimitExceeded, check_chat_limit
from app.services.llm import TextDelta
from tests.fakes import FakeChatModel

NOW = datetime(2026, 12, 2, 12, 0)
MINUTE_TEXT = (
    "Wysłano już 10 wiadomości w ciągu minuty. Odczekaj chwilę i spróbuj ponownie."
)
DAY_TEXT = (
    "Wykorzystano dzienny limit 100 wiadomości do asystenta. Limit odnowi się "
    "o północy."
)


def _add(db, count, created_at, role="user"):
    conversation = Conversation()
    db.add(conversation)
    db.flush()
    db.add_all(
        ChatMessage(
            conversation_id=conversation.id,
            role=role,
            content="x",
            created_at=created_at,
        )
        for _ in range(count)
    )
    db.commit()


def test_minute_limit_counts_all_conversations(db):
    _add(db, 5, NOW - timedelta(seconds=59))
    _add(db, 4, NOW)
    check_chat_limit(db, NOW)
    _add(db, 1, NOW)
    with pytest.raises(ChatLimitExceeded) as raised:
        check_chat_limit(db, NOW)
    assert str(raised.value) == MINUTE_TEXT


def test_minute_limit_ignores_older_messages_and_replies(db):
    _add(db, 10, NOW - timedelta(seconds=60))
    _add(db, 50, NOW, role="assistant")
    check_chat_limit(db, NOW)


def test_day_limit_resets_at_midnight(db):
    _add(db, 100, datetime(2026, 12, 1, 23, 59, 59))
    _add(db, 99, datetime(2026, 12, 2, 0, 0))
    check_chat_limit(db, NOW)
    _add(db, 1, datetime(2026, 12, 2, 8, 0))
    with pytest.raises(ChatLimitExceeded) as raised:
        check_chat_limit(db, NOW)
    assert str(raised.value) == DAY_TEXT


def test_post_over_limit_returns_429_without_saving_or_calling_model(client, db):
    _add(db, 10, datetime.now())
    model = FakeChatModel([[TextDelta("Ok")]])
    app.dependency_overrides[get_chat_model_dependency] = lambda: model
    try:
        response = client.post("/api/chat/messages", json={"content": "Hej"})
    finally:
        app.dependency_overrides.clear()
    assert response.status_code == 429
    assert response.json() == {"detail": MINUTE_TEXT}
    assert model.calls == []
    db.expire_all()
    assert db.scalar(select(func.count()).select_from(ChatMessage)) == 10
