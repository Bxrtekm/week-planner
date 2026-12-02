from datetime import datetime

from pydantic import BaseModel, field_validator

from app.schemas.proposals import ProposalRead


class ChatMessageCreate(BaseModel):
    content: str

    @field_validator("content")
    @classmethod
    def not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Wiadomość nie może być pusta")
        return value


class ChatMessageRead(BaseModel):
    id: int
    role: str
    content: str
    created_at: datetime
    proposals: list[ProposalRead] = []


class ChatRead(BaseModel):
    configured: bool
    conversation_id: int
    messages: list[ChatMessageRead]


class NewConversationRead(BaseModel):
    conversation_id: int
