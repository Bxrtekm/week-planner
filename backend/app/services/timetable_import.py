"""Odczyt planu zajęć ze zdjęć i zapis zatwierdzonego szkicu.

Model tylko odczytuje zdjęcia do `IMPORT_SCHEMA`. Łączenie tygodni A/B i walidację
robi kod: błędne pozycje zostają w szkicu z `uncertain: true` i opisem w
`warnings`, żeby użytkownik mógł je poprawić. Plan zmienia się dopiero po
zatwierdzeniu propozycji (`replace_timetable`).
"""

import datetime as dt
from typing import Any

from pydantic import ValidationError
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models import CalendarException, ClassSeries, Event, Semester, SemesterWeek
from app.schemas.semester import ClassCreate, ExceptionCreate
from app.schemas.timetable_import import DraftWeek, ImportDraft
from app.services.llm import ModelOutputInvalid, VisionModel
from app.services.regeneration import (
    TIMETABLE_LOCK,
    regenerate_occurrences,
    sync_week_labels,
)

UNREADABLE_MESSAGE = (
    "Nie udało się odczytać planu ze zdjęć. Spróbuj wyraźniejszego zdjęcia."
)

_NULLABLE_STRING = {"type": ["string", "null"]}
_CLASS_SCHEMA = {
    "type": "object",
    "properties": {
        "subject": {"type": "string", "description": "Nazwa przedmiotu"},
        "form": {
            "type": "string",
            "enum": ["lecture", "exercises", "lab", "seminar", "other"],
        },
        "weekday": {
            "type": "integer",
            "minimum": 0,
            "maximum": 6,
            "description": "0 = poniedziałek ... 6 = niedziela",
        },
        "start_time": {"type": "string", "description": "Godzina HH:MM"},
        "end_time": {"type": "string", "description": "Godzina HH:MM"},
        "room": _NULLABLE_STRING,
        "lecturer": _NULLABLE_STRING,
        "uncertain": {"type": "boolean"},
    },
    "required": [
        "subject",
        "form",
        "weekday",
        "start_time",
        "end_time",
        "room",
        "lecturer",
        "uncertain",
    ],
}

IMPORT_SCHEMA: dict = {
    "type": "object",
    "properties": {
        "semester": {
            "type": "object",
            "properties": {
                "name": {"type": "string"},
                "start_date": {
                    "type": ["string", "null"],
                    "description": "Data YYYY-MM-DD",
                },
                "end_date": {
                    "type": ["string", "null"],
                    "description": "Data YYYY-MM-DD",
                },
            },
            "required": ["name", "start_date", "end_date"],
        },
        "week_labels": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "week_start": {
                        "type": "string",
                        "description": "Poniedziałek tygodnia, YYYY-MM-DD",
                    },
                    "label": {"type": "string", "enum": ["A", "B", "off"]},
                },
                "required": ["week_start", "label"],
            },
        },
        "exceptions": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "date": {"type": "string", "description": "Data YYYY-MM-DD"},
                    "kind": {"type": "string", "enum": ["day_off", "swap"]},
                    "swap_weekday": {
                        "type": ["integer", "null"],
                        "minimum": 0,
                        "maximum": 6,
                        "description": "Dla swap: plan którego dnia obowiązuje",
                    },
                    "swap_week_label": {
                        "type": ["string", "null"],
                        "description": "Dla swap: A albo B",
                    },
                    "note": _NULLABLE_STRING,
                    "uncertain": {"type": "boolean"},
                },
                "required": [
                    "date",
                    "kind",
                    "swap_weekday",
                    "swap_week_label",
                    "note",
                    "uncertain",
                ],
            },
        },
        "classes_week_a": {"type": "array", "items": _CLASS_SCHEMA},
        "classes_week_b": {"type": "array", "items": _CLASS_SCHEMA},
    },
    "required": [
        "semester",
        "week_labels",
        "exceptions",
        "classes_week_a",
        "classes_week_b",
    ],
}

_PROMPT = """\
Odczytaj plan zajęć studenta ze zdjęć i zwróć go w zadanym schemacie JSON.

Zdjęcia w kolejności:
{images}

Zasady:
- `classes_week_a`: wszystkie zajęcia z planu tygodnia A (z pierwszego zdjęcia).
- `classes_week_b`: {week_b}
- `form`: lecture (wykład), exercises (ćwiczenia), lab (laboratorium),
  seminar (seminarium), other (inne).
- `weekday`: 0 = poniedziałek, 1 = wtorek, ..., 6 = niedziela.
- Godziny w formacie HH:MM (24-godzinnym), daty w formacie YYYY-MM-DD.
- `semester`, `week_labels`, `exceptions`: {calendar}
- `week_labels`: tylko tygodnie oznaczone w kalendarzu jako A, B albo wolne (off);
  `week_start` to poniedziałek tygodnia.
- `exceptions`: dni wolne (day_off) i dni z planem innego dnia (swap, wtedy
  `swap_weekday` i `swap_week_label` mówią, plan którego dnia i tygodnia obowiązuje).
- Nie zgaduj: brakującą wartość tekstową zostaw pustą (null), a pozycję, której nie
  da się odczytać pewnie, oznacz `uncertain: true`.
"""

_FIELD_NAMES = {
    "subject": "przedmiot",
    "form": "forma",
    "weekday": "dzień tygodnia",
    "start_time": "początek",
    "end_time": "koniec",
    "weeks": "tygodnie A/B",
    "room": "sala",
    "lecturer": "prowadzący",
    "date": "data",
    "kind": "rodzaj",
    "swap_weekday": "dzień zamiany",
    "swap_week_label": "tydzień zamiany",
    "note": "opis",
    "week_start": "tydzień",
    "label": "oznaczenie",
    "semester": "semestr",
    "name": "nazwa",
    "start_date": "data początku",
    "end_date": "data końca",
    "week_labels": "tygodnie",
    "exceptions": "wyjątki",
    "classes": "zajęcia",
}


def _field_path(loc: tuple) -> str:
    """Ścieżka pola po polsku: `("classes", 0, "form")` -> "zajęcia, pozycja 1, forma".

    Segmenty spoza słownika (np. techniczne oznaczenia typów) są pomijane, żeby
    komunikat nie mieszał języków.
    """
    parts = []
    for part in loc:
        if isinstance(part, int):
            parts.append(f"pozycja {part + 1}")
        elif part in _FIELD_NAMES:
            parts.append(_FIELD_NAMES[part])
    return ", ".join(parts)


_CLASS_FIELDS = (
    "subject",
    "form",
    "weekday",
    "start_time",
    "end_time",
    "room",
    "lecturer",
)
_MERGE_KEY = ("subject", "form", "weekday", "start_time", "end_time", "room")


class DraftUnreadable(Exception):
    """Odpowiedź modelu nie ma struktury planu (HTTP 422)."""

    def __init__(self):
        super().__init__(UNREADABLE_MESSAGE)


class DraftInvalid(Exception):
    """Szkic nie nadaje się do zapisania; `str(e)` to komunikat po polsku."""


# --- normalizacja -----------------------------------------------------------


def _text(value: Any) -> Any:
    if isinstance(value, str):
        return value.strip() or None
    return value


def _time(value: Any) -> Any:
    """`"8:00"` -> `"08:00:00"`; wartości, których nie da się odczytać, bez zmian."""
    if not isinstance(value, str):
        return value
    text = value.strip()
    if len(text) >= 4 and text[1] in ":." and text[0].isdigit():
        text = f"0{text}"
    try:
        return dt.time.fromisoformat(text.replace(".", ":")).isoformat()
    except ValueError:
        return value


def _date(value: Any) -> Any:
    if not isinstance(value, str):
        return value
    text = value.strip()
    if not text:
        return None
    try:
        return dt.date.fromisoformat(text).isoformat()
    except ValueError:
        return value


def _objects(raw: dict, key: str, required: bool = False) -> list[dict]:
    value = raw.get(key)
    if value is None and not required:
        return []
    if not isinstance(value, list) or not all(isinstance(i, dict) for i in value):
        raise DraftUnreadable()
    return value


def _uncertain(item: dict) -> bool:
    return item.get("uncertain") is True


# --- łączenie tygodni -------------------------------------------------------


def merge_classes(week_a: list[dict], week_b: list[dict] | None) -> list[dict]:
    """Łączy zajęcia z planów tygodnia A i B w zajęcia z polem `weeks`.

    Identyczne (przedmiot, forma, dzień, godziny, sala) w obu planach -> `"AB"`,
    tylko w A -> `"A"`, tylko w B -> `"B"`; bez planu B wszystkie -> `"AB"`.
    """
    if week_b is None:
        return [{**item, "weeks": "AB"} for item in week_a]
    remaining = list(week_b)
    merged = []
    for item in week_a:
        key = tuple(item.get(field) for field in _MERGE_KEY)
        twin = next(
            (b for b in remaining if tuple(b.get(f) for f in _MERGE_KEY) == key),
            None,
        )
        if twin is None:
            merged.append({**item, "weeks": "A"})
            continue
        remaining.remove(twin)
        both = {**item, "weeks": "AB"}
        if both.get("lecturer") is None:
            both["lecturer"] = twin.get("lecturer")
        if "uncertain" in item or "uncertain" in twin:
            both["uncertain"] = _uncertain(item) or _uncertain(twin)
        merged.append(both)
    merged += [{**item, "weeks": "B"} for item in remaining]
    return merged


# --- szkic ------------------------------------------------------------------


def _describe(error: ValidationError) -> str:
    messages = []
    for item in error.errors():
        field = _field_path(item.get("loc", ()))
        if item.get("type") == "missing" or (
            "input" in item and item["input"] is None and item.get("loc")
        ):
            text = "brak wartości"
        elif item.get("type") == "value_error":
            text = str(item.get("msg", "")).removeprefix("Value error, ")
        else:
            text = "nieprawidłowa wartość"
        messages.append(f"{field} — {text}" if field else text)
    return "; ".join(messages) or "nieprawidłowe dane"


def _checked(item: dict, schema, label: str, warnings: list[str]) -> dict:
    """Pozycja po walidacji: poprawna w postaci schematu, błędna bez zmian + ⚠."""
    try:
        valid = schema.model_validate(item)
    except ValidationError as e:
        warnings.append(f"{label}: {_describe(e)}")
        return {**item, "uncertain": True}
    return {**valid.model_dump(mode="json"), "uncertain": _uncertain(item)}


def _class_label(item: dict) -> str:
    return f"Zajęcia „{item.get('subject') or 'bez nazwy'}”"


def _semester(raw: dict, warnings: list[str]) -> dict:
    value = raw.get("semester")
    if value is None:
        value = {}
    if not isinstance(value, dict):
        raise DraftUnreadable()
    name = _text(value.get("name"))
    semester = {
        "name": name if isinstance(name, str) else "",
        "start_date": _date(value.get("start_date")),
        "end_date": _date(value.get("end_date")),
    }
    dates = []
    for field in ("start_date", "end_date"):
        try:
            dates.append(dt.date.fromisoformat(semester[field]))
        except (TypeError, ValueError):
            pass
    if len(dates) < 2:
        warnings.append(
            "Uzupełnij daty semestru (początek i koniec) — bez nich planu nie da się "
            "zapisać"
        )
    elif dates[1] < dates[0]:
        warnings.append("Koniec semestru nie może być przed początkiem")
    if not semester["name"]:
        warnings.append("Podaj nazwę semestru")
    return semester


def _in_semester(item: dict, semester: dict) -> bool:
    try:
        day = dt.date.fromisoformat(item["date"])
        start = dt.date.fromisoformat(semester["start_date"])
        end = dt.date.fromisoformat(semester["end_date"])
    except (TypeError, ValueError, KeyError):
        return True  # bez dat semestru nie da się tego sprawdzić
    return start <= day <= end


def build_draft(raw: dict, has_week_b: bool) -> dict:
    """Szkic planu z odpowiedzi modelu.

    Zwraca `{"semester", "week_labels", "exceptions", "classes", "warnings"}`.
    Odpowiedź bez struktury planu (albo bez żadnych zajęć) -> `DraftUnreadable`.
    """
    if not isinstance(raw, dict):
        raise DraftUnreadable()
    classes_a = _objects(raw, "classes_week_a", required=True)
    classes_b = _objects(raw, "classes_week_b") if has_week_b else None
    if not classes_a and not classes_b:
        raise DraftUnreadable()
    raw_weeks = _objects(raw, "week_labels")
    raw_exceptions = _objects(raw, "exceptions")

    warnings: list[str] = []
    semester = _semester(raw, warnings)

    week_labels = []
    for item in raw_weeks:
        week = {"week_start": _date(item.get("week_start")), "label": item.get("label")}
        label = f"Tydzień {week['week_start']}"
        week_labels.append(_checked(week, DraftWeek, label, warnings))

    exceptions = []
    for item in raw_exceptions:
        exception = {
            "date": _date(item.get("date")),
            "kind": item.get("kind"),
            "swap_weekday": item.get("swap_weekday"),
            "swap_week_label": _text(item.get("swap_week_label")),
            "note": _text(item.get("note")),
            "uncertain": _uncertain(item),
        }
        if exception["kind"] == "day_off":
            exception["swap_weekday"] = exception["swap_week_label"] = None
        label = f"Wyjątek {exception['date']}"
        checked = _checked(exception, ExceptionCreate, label, warnings)
        if not checked["uncertain"] and not _in_semester(checked, semester):
            warnings.append(f"{label}: data poza semestrem")
            checked["uncertain"] = True
        exceptions.append(checked)

    def normalized(items: list[dict]) -> list[dict]:
        result = []
        for item in items:
            values = {field: _text(item.get(field)) for field in _CLASS_FIELDS}
            values["start_time"] = _time(values["start_time"])
            values["end_time"] = _time(values["end_time"])
            values["uncertain"] = _uncertain(item)
            result.append(values)
        return result

    merged = merge_classes(
        normalized(classes_a), normalized(classes_b) if has_week_b else None
    )
    classes = [
        _checked(item, ClassCreate, _class_label(item), warnings) for item in merged
    ]
    return {
        "semester": semester,
        "week_labels": week_labels,
        "exceptions": exceptions,
        "classes": classes,
        "warnings": warnings,
    }


def build_prompt(has_week_b: bool, has_calendar: bool) -> str:
    images = ["1. plan zajęć tygodnia A (albo jedynego planu)"]
    if has_week_b:
        images.append(f"{len(images) + 1}. plan zajęć tygodnia B")
    if has_calendar:
        images.append(f"{len(images) + 1}. kalendarz roku akademickiego")
    week_b = (
        "wszystkie zajęcia z planu tygodnia B (z drugiego zdjęcia)."
        if has_week_b
        else "pusta lista (nie ma osobnego planu tygodnia B)."
    )
    calendar = (
        "odczytaj z kalendarza roku akademickiego (nazwa i daty semestru)."
        if has_calendar
        else "brak kalendarza — nazwa pusta, daty null, listy puste."
    )
    return _PROMPT.format(images="\n".join(images), week_b=week_b, calendar=calendar)


def read_timetable(
    model: VisionModel,
    week_a: tuple[bytes, str],
    week_b: tuple[bytes, str] | None = None,
    calendar: tuple[bytes, str] | None = None,
) -> dict:
    """Jedno zapytanie do modelu ze zdjęciami -> szkic planu (`build_draft`).

    Błędy modelu przechodzą jako `ModelError`; nieczytelna odpowiedź ->
    `DraftUnreadable`.
    """
    images = [image for image in (week_a, week_b, calendar) if image is not None]
    prompt = build_prompt(week_b is not None, calendar is not None)
    try:
        raw = model.extract_json(prompt=prompt, images=images, schema=IMPORT_SCHEMA)
    except ModelOutputInvalid as e:
        raise DraftUnreadable() from e
    return build_draft(raw, has_week_b=week_b is not None)


def is_draft(value: Any) -> bool:
    """Czy wartość ma strukturę szkicu z `build_draft` (bez walidacji pozycji)."""
    return (
        isinstance(value, dict)
        and isinstance(value.get("semester"), dict)
        and all(
            isinstance(value.get(key), list)
            for key in ("week_labels", "exceptions", "classes", "warnings")
        )
    )


def summarize(draft: dict) -> str:
    classes = draft.get("classes")
    count = len(classes) if isinstance(classes, list) else 0
    return f"Plan zajęć ze zdjęć · zajęcia: {count}"


# --- zapis ------------------------------------------------------------------


def validate_draft(draft: Any) -> ImportDraft:
    """Pełna walidacja szkicu przed zapisem; błąd -> `DraftInvalid`."""
    if not isinstance(draft, dict):
        raise DraftInvalid("Nieprawidłowy szkic planu zajęć")
    try:
        return ImportDraft.model_validate(draft)
    except ValidationError as e:
        raise DraftInvalid(f"Nieprawidłowy szkic planu zajęć ({_describe(e)})") from e


def replace_timetable(db: Session, draft: dict) -> int:
    """Zastępuje plan zajęć szkicem (flush, bez commitu); zwraca liczbę terminów.

    Usuwa wyjątki, zajęcia cykliczne z ich terminami i tygodnie, zapisuje semestr,
    tygodnie ze szkicu (brakujące domyślnie na przemian), wyjątki i zajęcia, po czym
    przelicza terminy. Ręczne wydarzenia i zadania zostają. Wywołujący trzyma
    `TIMETABLE_LOCK` aż do commitu, więc całość jest jedną transakcją pod blokadą.
    """
    if not TIMETABLE_LOCK.locked():
        raise RuntimeError("replace_timetable wymaga TIMETABLE_LOCK")
    valid = validate_draft(draft)

    db.execute(delete(Event).where(Event.series_id.is_not(None)))
    db.execute(delete(CalendarException))
    db.execute(delete(ClassSeries))
    db.execute(delete(SemesterWeek))

    semester = db.scalars(select(Semester).order_by(Semester.id)).first()
    if semester is None:
        semester = Semester(**valid.semester.model_dump())
        db.add(semester)
    else:
        for field, value in valid.semester.model_dump().items():
            setattr(semester, field, value)
    db.flush()

    for week in valid.week_labels:
        db.add(SemesterWeek(semester_id=semester.id, **week.model_dump()))
    db.flush()
    sync_week_labels(db, semester)
    for item in valid.exceptions:
        db.add(CalendarException(semester_id=semester.id, **item.model_dump()))
    for item in valid.classes:
        db.add(ClassSeries(semester_id=semester.id, **item.model_dump()))
    db.flush()
    return regenerate_occurrences(db)
