from typing import TypeVar

from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, ValidationError

CreateSchema = TypeVar("CreateSchema", bound=BaseModel)


def merge_patch(
    create_schema: type[CreateSchema], stored: BaseModel, patch: BaseModel
) -> CreateSchema:
    """Reguła PATCH: scala zapisane wartości z przesłanymi i waliduje wynik.

    `stored` to aktualny stan zasobu (schemat *Read*), `patch` to schemat *Update*.
    Walidacja idzie schematem *Create*, więc niezmienniki obejmujące kilka pól
    (np. "oba albo żadne") są sprawdzane na całości. Błąd daje 422 i nic
    nie jest zapisywane (zapis robi dopiero wywołujący po udanym scaleniu).
    """
    data = stored.model_dump(include=set(create_schema.model_fields))
    data.update(patch.model_dump(exclude_unset=True))
    try:
        return create_schema.model_validate(data)
    except ValidationError as e:
        raise RequestValidationError(e.errors()) from e
