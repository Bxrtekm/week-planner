from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Proposal
from app.schemas.proposals import ProposalApplied, ProposalApply, ProposalRead
from app.services.proposals import (
    ProposalConflict,
    ProposalError,
    ProposalRetryable,
    apply_proposal,
    reject_proposal,
)

router = APIRouter(prefix="/proposals", tags=["proposals"])


def _get_or_404(db: Session, proposal_id: int) -> Proposal:
    proposal = db.get(Proposal, proposal_id)
    if proposal is None:
        raise HTTPException(status_code=404, detail="Nie znaleziono propozycji")
    return proposal


@router.post("/{proposal_id}/apply", response_model=ProposalApplied)
def apply(
    proposal_id: int,
    body: ProposalApply | None = None,
    db: Session = Depends(get_db),
):
    proposal = _get_or_404(db, proposal_id)
    override = body.payload if body is not None else None
    try:
        return apply_proposal(db, proposal, override_payload=override)
    except ProposalConflict as e:
        raise HTTPException(status_code=409, detail=str(e)) from e
    except ProposalRetryable as e:
        # Zapis importu się nie udał; propozycja zostaje do ponowienia.
        raise HTTPException(status_code=503, detail=str(e)) from e
    except ProposalError as e:
        # Poprawiony szkic poza importem planu albo nieprawidłowy szkic importu.
        raise HTTPException(status_code=422, detail=str(e)) from e


@router.post("/{proposal_id}/reject", response_model=ProposalRead)
def reject(proposal_id: int, db: Session = Depends(get_db)):
    proposal = _get_or_404(db, proposal_id)
    try:
        return reject_proposal(db, proposal)
    except ProposalConflict as e:
        raise HTTPException(status_code=409, detail=str(e)) from e
