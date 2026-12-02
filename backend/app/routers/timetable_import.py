from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.timetable_import import ImportRead
from app.services.gemini_client import get_vision_model
from app.services.llm import (
    ModelError,
    ModelNotConfigured,
    ModelRateLimited,
    VisionModel,
)
from app.services.proposals import create_proposal
from app.services.timetable_import import DraftUnreadable, read_timetable

router = APIRouter(prefix="/timetable-import", tags=["timetable-import"])

MAX_IMAGE_BYTES = 5 * 1024 * 1024
WRONG_TYPE_MESSAGE = "Dozwolone formaty: JPG, PNG, WebP"
TOO_LARGE_MESSAGE = "Zdjęcie jest większe niż 5 MB"
MISSING_WEEK_A_MESSAGE = "Dodaj zdjęcie planu tygodnia A"


def get_vision_model_dependency() -> VisionModel:
    """Model odczytu zdjęć; testy nadpisują tę zależność atrapą."""
    try:
        return get_vision_model()
    except ModelNotConfigured as e:
        raise HTTPException(status_code=503, detail=str(e)) from e


def _image_type(data: bytes) -> str | None:
    """Typ MIME po sygnaturze pliku (nie po nazwie ani nagłówku klienta)."""
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


def _read_image(upload: UploadFile | None) -> tuple[bytes, str] | None:
    """Zdjęcie z formularza; puste pole pliku (bez nazwy albo 0 B) -> `None`."""
    if upload is None or not upload.filename:
        return None
    data = upload.file.read(MAX_IMAGE_BYTES + 1)
    if not data:
        return None
    mime_type = _image_type(data)
    if mime_type is None:
        raise HTTPException(status_code=415, detail=WRONG_TYPE_MESSAGE)
    if len(data) > MAX_IMAGE_BYTES:
        raise HTTPException(status_code=413, detail=TOO_LARGE_MESSAGE)
    return data, mime_type


@router.post("", status_code=201, response_model=ImportRead)
def import_timetable(
    # `week_a` jest wymagane, ale sprawdzane tutaj, żeby brak albo puste pole
    # dawało polski komunikat zamiast domyślnego błędu walidacji FastAPI.
    week_a: UploadFile | None = File(None),
    week_b: UploadFile | None = File(None),
    calendar: UploadFile | None = File(None),
    model: VisionModel = Depends(get_vision_model_dependency),
    db: Session = Depends(get_db),
):
    images = [_read_image(upload) for upload in (week_a, week_b, calendar)]
    if images[0] is None:
        raise HTTPException(status_code=422, detail=MISSING_WEEK_A_MESSAGE)
    try:
        draft = read_timetable(model, *images)
    except DraftUnreadable as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    except ModelRateLimited as e:
        raise HTTPException(status_code=429, detail=str(e)) from e
    except ModelError as e:
        raise HTTPException(status_code=503, detail=str(e)) from e
    proposal = create_proposal(
        db,
        conversation_id=None,
        message_id=None,
        kind="import_timetable",
        args=draft,
    )
    return ImportRead(proposal_id=proposal.id, draft=draft)
