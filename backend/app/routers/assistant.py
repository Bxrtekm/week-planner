from fastapi import APIRouter
from pydantic import BaseModel

from app import config

router = APIRouter(prefix="/assistant", tags=["assistant"])


class AssistantStatus(BaseModel):
    configured: bool
    model: str


@router.get("", response_model=AssistantStatus)
def assistant_status() -> AssistantStatus:
    # Tylko informacja, czy klucz jest — sam klucz nigdy nie opuszcza backendu.
    return AssistantStatus(
        configured=bool(config.GEMINI_API_KEY), model=config.GEMINI_MODEL
    )
