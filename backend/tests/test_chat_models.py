import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.models import ChatMessage, Conversation, Proposal


def _make_proposal(db, **overrides):
    conversation = Conversation()
    db.add(conversation)
    db.commit()
    message = ChatMessage(
        conversation_id=conversation.id, role="assistant", content="Proponuję"
    )
    db.add(message)
    db.commit()
    values = {
        "conversation_id": conversation.id,
        "message_id": message.id,
        "kind": "create_task",
        "payload": '{"title": "Algebra"}',
        "summary": "Algebra – powtórka",
    }
    values.update(overrides)
    proposal = Proposal(**values)
    db.add(proposal)
    db.commit()
    return conversation, message, proposal


def test_proposal_defaults(db):
    _, _, proposal = _make_proposal(db)
    assert proposal.status == "pending"
    assert proposal.created_at is not None
    assert proposal.resolved_at is None
    assert proposal.target_id is None
    assert proposal.error is None


def test_import_proposal_without_conversation(db):
    proposal = Proposal(
        kind="import_timetable", payload="{}", summary="Import planu zajęć"
    )
    db.add(proposal)
    db.commit()
    assert proposal.conversation_id is None
    assert proposal.message_id is None


def test_deleting_conversation_removes_messages_and_proposals(db):
    conversation, _, _ = _make_proposal(db)
    conversation_id = conversation.id
    db.execute(
        text("DELETE FROM conversations WHERE id = :id"), {"id": conversation_id}
    )
    db.commit()
    assert db.execute(text("SELECT COUNT(*) FROM chat_messages")).scalar() == 0
    assert db.execute(text("SELECT COUNT(*) FROM proposals")).scalar() == 0


def test_proposal_status_check_rejects_unknown_value(db):
    with pytest.raises(IntegrityError):
        _make_proposal(db, status="unknown")


def test_proposal_kind_check_rejects_unknown_value(db):
    with pytest.raises(IntegrityError):
        _make_proposal(db, kind="drop_everything")


def test_message_role_check_rejects_unknown_value(db):
    conversation = Conversation()
    db.add(conversation)
    db.commit()
    db.add(ChatMessage(conversation_id=conversation.id, role="system", content="x"))
    with pytest.raises(IntegrityError):
        db.commit()
