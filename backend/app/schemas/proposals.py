import json
from typing import Any

from pydantic import BaseModel, ConfigDict, field_validator


class ProposalRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    kind: str
    target_id: int | None
    summary: str
    status: str
    error: str | None
    payload: dict[str, Any]

    @field_validator("payload", mode="before")
    @classmethod
    def parse_payload(cls, value):
        return json.loads(value) if isinstance(value, str) else value


class ProposalApplied(ProposalRead):
    """Wynik `apply`; dla importu planu zajęć z liczbą terminów zajęć."""

    occurrences: int | None = None


class ProposalApply(BaseModel):
    """Opcjonalne ciało `apply`; poprawiony szkic dla `import_timetable`."""

    payload: dict[str, Any] | None = None
