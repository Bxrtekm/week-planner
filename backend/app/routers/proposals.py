from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Proposal
from app.schemas.proposals import ProposalApply, ProposalRead
from app.services.proposals import (
    ProposalConflict,
    apply_proposal,
    reject_proposal,
)

router = APIRouter(prefix="/proposals", tags=["proposals"])


def _get_or_404(db: Session, proposal_id: int) -> Proposal:
    proposal = db.get(Proposal, proposal_id)
    if proposal is None:
        raise HTTPException(status_code=404, detail="Nie znaleziono propozycji")
    return proposal


@router.post("/{proposal_id}/apply", response_model=ProposalRead)
def apply(
    proposal_id: int,
    body: ProposalApply | None = None,
    db: Session = Depends(get_db),
):
    proposal = _get_or_404(db, proposal_id)
    override = body.payload if body is not None else None
    # Punkt rozszerzenia: poprawiony szkic przyjmie tylko `import_timetable`
    # (dodawany w osobnym zadaniu); dla pozostałych rodzajów to błąd żądania.
    if override is not None:
        raise HTTPException(
            status_code=422,
            detail="Poprawiona treść jest dozwolona tylko dla importu planu zajęć",
        )
    try:
        return apply_proposal(db, proposal)
    except ProposalConflict as e:
        raise HTTPException(status_code=409, detail=str(e)) from e


@router.post("/{proposal_id}/reject", response_model=ProposalRead)
def reject(proposal_id: int, db: Session = Depends(get_db)):
    proposal = _get_or_404(db, proposal_id)
    try:
        return reject_proposal(db, proposal)
    except ProposalConflict as e:
        raise HTTPException(status_code=409, detail=str(e)) from e
