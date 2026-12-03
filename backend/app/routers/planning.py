import datetime as dt

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import ChatMessage
from app.schemas.proposals import ProposalRead
from app.services.assistant import current_conversation
from app.services.planning import (
    NothingToPlan,
    PastDay,
    build_catch_up_plan,
    build_day_plan,
    create_plan_proposal,
)
from app.services.proposals import day_label

router = APIRouter(prefix="/planning", tags=["planning"])


class DayPlanRequest(BaseModel):
    date: dt.date | None = None


class PlanCreated(BaseModel):
    message_id: int
    proposal: ProposalRead


def current_time() -> dt.datetime:
    """Bieżący czas lokalny; testy nadpisują tę zależność."""
    return dt.datetime.now()


def _post_to_chat(db: Session, text: str, payload: dict) -> PlanCreated:
    """Wiadomość asystenta z kartą planu w bieżącej rozmowie (bez modelu)."""
    conversation = current_conversation(db)
    message = ChatMessage(
        conversation_id=conversation.id, role="assistant", content=text
    )
    db.add(message)
    db.commit()
    proposal = create_plan_proposal(
        db, payload, conversation_id=conversation.id, message_id=message.id
    )
    return PlanCreated(
        message_id=message.id, proposal=ProposalRead.model_validate(proposal)
    )


@router.post("/day", status_code=201, response_model=PlanCreated)
def plan_day(
    body: DayPlanRequest | None = None,
    now: dt.datetime = Depends(current_time),
    db: Session = Depends(get_db),
):
    day = (body.date if body else None) or now.date()
    try:
        payload = build_day_plan(db, day, now)
    except PastDay as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    except NothingToPlan as e:
        db.commit()  # domyślne preferencje mogły zostać utworzone
        return JSONResponse({"message": str(e)})
    return _post_to_chat(db, f"Oto propozycja planu na {day_label(day)}:", payload)


@router.post("/catch-up", status_code=201, response_model=PlanCreated)
def catch_up(
    now: dt.datetime = Depends(current_time),
    db: Session = Depends(get_db),
):
    try:
        payload = build_catch_up_plan(db, now)
    except NothingToPlan as e:
        db.commit()
        return JSONResponse({"message": str(e)})
    return _post_to_chat(
        db, "Oto propozycja przeniesienia niewykonanych zadań:", payload
    )
