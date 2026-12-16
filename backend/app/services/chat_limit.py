"""Limit wiadomości do asystenta, liczony z zapisanych wiadomości użytkownika.

Klucz Gemini w paczce jest wspólny dla wszystkich odbiorców, więc jedna kopia
aplikacji nie powinna go szybko zużyć. Licznik z bazy przeżywa restart.
"""

from datetime import datetime, time, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import ChatMessage

MAX_PER_MINUTE = 10
MAX_PER_DAY = 100

MINUTE_LIMIT_MESSAGE = (
    f"Wysłano już {MAX_PER_MINUTE} wiadomości w ciągu minuty. "
    "Odczekaj chwilę i spróbuj ponownie."
)
DAY_LIMIT_MESSAGE = (
    f"Wykorzystano dzienny limit {MAX_PER_DAY} wiadomości do asystenta. "
    "Limit odnowi się o północy."
)


class ChatLimitExceeded(Exception):
    """Limit wykorzystany; `str(e)` to komunikat po polsku dla użytkownika."""


def _sent(db: Session, *conditions) -> int:
    return db.scalar(
        select(func.count())
        .select_from(ChatMessage)
        .where(ChatMessage.role == "user", *conditions)
    )


def check_chat_limit(db: Session, now: datetime) -> None:
    """Sprawdza, czy można wysłać kolejną wiadomość; nie -> `ChatLimitExceeded`."""
    # Wiadomości „z przyszłości” (cofnięty zegar) nie mogą blokować czatu.
    not_future = ChatMessage.created_at <= now
    midnight = datetime.combine(now.date(), time.min)
    if _sent(db, ChatMessage.created_at >= midnight, not_future) >= MAX_PER_DAY:
        raise ChatLimitExceeded(DAY_LIMIT_MESSAGE)
    minute_ago = now - timedelta(minutes=1)
    if _sent(db, ChatMessage.created_at > minute_ago, not_future) >= MAX_PER_MINUTE:
        raise ChatLimitExceeded(MINUTE_LIMIT_MESSAGE)
