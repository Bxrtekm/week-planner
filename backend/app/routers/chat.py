import json
import logging
from collections.abc import Iterator
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import config, database
from app.database import get_db
from app.models import ChatMessage, Conversation, Proposal
from app.schemas.chat import (
    ChatMessageCreate,
    ChatMessageRead,
    ChatRead,
    NewConversationRead,
)
from app.schemas.proposals import ProposalRead
from app.services.assistant import INTERRUPTED_SUFFIX, current_conversation, run_turn
from app.services.chat_limit import ChatLimitExceeded, check_chat_limit
from app.services.gemini_client import get_chat_model
from app.services.llm import ChatModel, ModelNotConfigured

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/chat", tags=["chat"])


def get_chat_model_dependency() -> ChatModel:
    """Model czatu; testy nadpisują tę zależność atrapą."""
    try:
        return get_chat_model()
    except ModelNotConfigured as e:
        raise HTTPException(status_code=503, detail=str(e)) from e


def _history(db: Session, conversation_id: int) -> list[ChatMessageRead]:
    rows = db.scalars(
        select(ChatMessage)
        .where(ChatMessage.conversation_id == conversation_id)
        .order_by(ChatMessage.id)
    ).all()
    proposals = db.scalars(
        select(Proposal)
        .where(Proposal.message_id.in_([row.id for row in rows]))
        .order_by(Proposal.id)
    ).all()
    by_message: dict[int, list[ProposalRead]] = {}
    for proposal in proposals:
        by_message.setdefault(proposal.message_id, []).append(
            ProposalRead.model_validate(proposal)
        )
    return [
        ChatMessageRead(
            id=row.id,
            role=row.role,
            content=row.content,
            created_at=row.created_at,
            proposals=by_message.get(row.id, []),
        )
        for row in rows
    ]


@router.get("", response_model=ChatRead)
def get_chat(db: Session = Depends(get_db)):
    conversation = current_conversation(db)
    return ChatRead(
        configured=bool(config.GEMINI_API_KEY),
        conversation_id=conversation.id,
        messages=_history(db, conversation.id),
    )


@router.post("/new", response_model=NewConversationRead)
def new_conversation(db: Session = Depends(get_db)):
    conversation = Conversation()
    db.add(conversation)
    db.commit()
    return NewConversationRead(conversation_id=conversation.id)


def _sse(event: dict) -> str:
    data = {key: value for key, value in event.items() if key != "type"}
    if "proposal" in data:
        data["proposal"] = data["proposal"].model_dump(mode="json")
    body = json.dumps(data, ensure_ascii=False)
    return f"event: {event['type']}\ndata: {body}\n\n"


def _save_interrupted(db: Session, partial: str) -> None:
    """Zapisuje częściową odpowiedź, gdy klient zamknął strumień w trakcie tury."""
    message = db.scalars(
        select(ChatMessage)
        .where(ChatMessage.role == "assistant")
        .order_by(ChatMessage.id.desc())
    ).first()
    if message is None or message.content:
        return
    message.content = (
        f"{partial}{INTERRUPTED_SUFFIX}" if partial else INTERRUPTED_SUFFIX.strip()
    )
    db.commit()


def stream_turn(model: ChatModel, user_text: str, now: datetime) -> Iterator[str]:
    """Strumień SSE jednej tury z własną sesją, żywą do końca strumienia.

    Zależność `get_db` mogłaby zostać zamknięta przed końcem odpowiedzi, dlatego
    sesję otwiera sam generator.
    """
    db = database.SessionLocal()
    events = run_turn(db, model, user_text, now)
    partial: list[str] = []
    try:
        for event in events:
            if event["type"] == "text":
                partial.append(event["text"])
            yield _sse(event)
    except GeneratorExit:
        events.close()
        try:
            _save_interrupted(db, "".join(partial))
        except Exception:
            logger.exception("Nie udało się zapisać przerwanej odpowiedzi")
        raise
    finally:
        db.close()


@router.post("/messages")
def post_message(
    body: ChatMessageCreate,
    model: ChatModel = Depends(get_chat_model_dependency),
    db: Session = Depends(get_db),
):
    now = datetime.now()
    try:
        check_chat_limit(db, now)
    except ChatLimitExceeded as e:
        raise HTTPException(status_code=429, detail=str(e)) from e
    return StreamingResponse(
        stream_turn(model, body.content, now),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
