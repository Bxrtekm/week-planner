"""Propozycje zmian planu proponowane przez asystenta.

Nic nie zmienia planu użytkownika poza `apply_proposal`. `build_proposal` zamienia
dowolnie złe dane od modelu na `ProposalError` z polskim komunikatem.
"""

import json
from contextlib import nullcontext
from datetime import date, datetime
from typing import Any

from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError
from sqlalchemy import update
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.models import Event, Proposal, Task
from app.schemas import merge_patch
from app.schemas.events import EventCreate, EventRead, EventUpdate
from app.schemas.tasks import TaskCreate, TaskRead, TaskUpdate
from app.services import plan_changes, planning, timetable_import
from app.services.regeneration import TIMETABLE_LOCK

ALREADY_RESOLVED = "Ta propozycja została już rozpatrzona"
TARGET_CHANGED = "Ten element zmienił się od czasu propozycji."
IMPORT_SAVE_FAILED = "Nie udało się zapisać planu zajęć. Spróbuj ponownie."
IMPORT_KIND = "import_timetable"
SCHEDULE_KIND = "schedule_plan"
# Klucz payloadu z odciskiem celu propozycji zmiany/usunięcia. Nie jest polem do
# zmiany: `_execute` go zdejmuje, a API nie zwraca go klientowi.
FINGERPRINT_KEY = "_target"
_TARGETED_KINDS = {
    "update_task": Task,
    "delete_task": Task,
    "update_event": Event,
    "delete_event": Event,
}

_DAYS = ("pon", "wt", "śr", "czw", "pt", "sob", "nd")
_PRIORITIES = {"low": "niski", "medium": "średni", "high": "wysoki"}

# Polskie nazwy pól do podsumowania zmiany; pola o tej samej nazwie łączą się w jedno.
_FIELD_LABELS = {
    "title": "tytuł",
    "description": "opis",
    "deadline": "termin",
    "priority": "priorytet",
    "estimated_minutes": "szacowany czas",
    "status": "status",
    "scheduled_start": "planowanie",
    "scheduled_end": "planowanie",
    "location": "miejsce",
    "start": "czas",
    "end": "czas",
    "kind": "rodzaj",
}


class ProposalError(Exception):
    """Błąd propozycji; `str(e)` to komunikat po polsku."""


class ProposalConflict(ProposalError):
    """Propozycja została już rozpatrzona (HTTP 409)."""


class ProposalRetryable(ProposalError):
    """Zapis się nie udał, propozycja zostaje `pending` do ponowienia (HTTP 503)."""


# --- formatowanie -----------------------------------------------------------


def _as_dt(value: Any) -> datetime:
    return value if isinstance(value, datetime) else datetime.fromisoformat(value)


def day_label(value: date | datetime) -> str:
    """Krótki polski opis dnia, np. „śr 9.12”."""
    return f"{_DAYS[value.weekday()]} {value.day}.{value.month}"


def _moment(value: datetime) -> str:
    return f"{day_label(value)} {value:%H:%M}"


def _range(start: datetime, end: datetime) -> str:
    if start.date() == end.date():
        return f"{day_label(start)}, {start:%H:%M}–{end:%H:%M}"
    return f"{day_label(start)}, {start:%H:%M}–{_moment(end)}"


def _task_time(values: dict) -> str | None:
    start, end = values.get("scheduled_start"), values.get("scheduled_end")
    if start is not None and end is not None:
        return _range(_as_dt(start), _as_dt(end))
    if values.get("deadline") is not None:
        return f"termin {_moment(_as_dt(values['deadline']))}"
    return None


def _task_values(task: Task) -> dict:
    return {
        "scheduled_start": task.scheduled_start,
        "scheduled_end": task.scheduled_end,
        "deadline": task.deadline,
    }


def _changed_fields(payload: dict) -> str:
    labels: list[str] = []
    for field in payload:
        label = _FIELD_LABELS.get(field, field)
        if label not in labels:
            labels.append(label)
    return ", ".join(labels)


def _other_changes(payload: dict, *shown: str) -> str:
    """Zmiany spoza pokazanego czasu; użytkownik ma widzieć wszystko, co zatwierdza."""
    rest = {field: value for field, value in payload.items() if field not in shown}
    return f" · zmiana: {_changed_fields(rest)}" if rest else ""


def _move(old: tuple[datetime, datetime], start: datetime, end: datetime) -> str:
    """Przesunięcie; przy zmianie długości także nowy koniec."""
    same_length = end - start == old[1] - old[0]
    new = _moment(start) if same_length else _range(start, end)
    return f"{_moment(old[0])} → {new}"


def summarize(kind: str, payload: dict, target: Task | Event | None) -> str:
    """Jednowierszowy opis propozycji dla użytkownika."""
    if kind == "create_task":
        parts = [payload["title"]]
        when = _task_time(payload)
        if when:
            parts.append(when)
        if payload.get("scheduled_start") is not None:
            parts.append(_PRIORITIES[payload.get("priority", "medium")])
        else:
            parts.append(f"{payload['estimated_minutes']} min")
        return " · ".join(parts)
    if kind == "create_event":
        start, end = _as_dt(payload["start"]), _as_dt(payload["end"])
        return f"{payload['title']} · {_range(start, end)}"
    if target is None:
        raise ProposalError("Brak obiektu, którego dotyczy propozycja")
    if kind == "delete_task":
        when = _task_time(_task_values(target))
        return f"{target.title} · {when}" if when else target.title
    if kind == "delete_event":
        return f"{target.title} · {_range(target.start, target.end)}"
    if kind == "update_task":
        old, new = target.scheduled_start, payload.get("scheduled_start")
        if old is not None and new is not None and _as_dt(new) != old:
            end = _as_dt(payload.get("scheduled_end") or target.scheduled_end)
            move = _move((old, target.scheduled_end), _as_dt(new), end)
            others = _other_changes(payload, "scheduled_start", "scheduled_end")
            return f"{target.title}: {move}{others}"
        if old is None and new is not None:
            # Pierwsze zaplanowanie: użytkownik musi widzieć, na kiedy.
            when = _range(_as_dt(new), _as_dt(payload["scheduled_end"]))
            others = _other_changes(payload, "scheduled_start", "scheduled_end")
            return f"{target.title} → {when}{others}"
        return f"{target.title}: {_changed_fields(payload)}"
    if kind == "update_event":
        new = payload.get("start")
        if new is not None and _as_dt(new) != target.start:
            end = _as_dt(payload.get("end") or target.end)
            move = _move((target.start, target.end), _as_dt(new), end)
            return f"{target.title}: {move}{_other_changes(payload, 'start', 'end')}"
        return f"{target.title}: {_changed_fields(payload)}"
    raise ProposalError(f"Nieznany rodzaj propozycji: {kind}")


# --- walidacja --------------------------------------------------------------


def _describe_errors(errors: list) -> str:
    messages = []
    for item in errors:
        field = ".".join(str(part) for part in item.get("loc", ()) if part != "body")
        if item.get("type") == "missing":
            text = "pole jest wymagane"
        elif item.get("type") == "value_error":
            text = str(item.get("msg", "")).removeprefix("Value error, ")
        else:
            text = "nieprawidłowa wartość"
        messages.append(f"{field}: {text}" if field else text)
    return "; ".join(messages) or "nieprawidłowe dane"


def _validation_message(error: ValidationError | RequestValidationError) -> str:
    return f"Nieprawidłowe dane propozycji ({_describe_errors(error.errors())})"


def _check_fields(args: dict, schema) -> None:
    unknown = sorted(set(args) - set(schema.model_fields))
    if unknown:
        raise ProposalError(f"Nieznane pola: {', '.join(unknown)}")


def _target_id(args: dict, key: str) -> int:
    value = args.get(key)
    if isinstance(value, bool) or not isinstance(value, int) or not (0 < value < 2**63):
        raise ProposalError(f"Podaj poprawny numer w polu {key}")
    return value


def _find_task(db: Session, task_id: int | None) -> Task:
    task = db.get(Task, task_id) if task_id is not None else None
    if task is None:
        raise ProposalError(f"Zadanie o numerze {task_id} nie istnieje")
    return task


def _find_event(db: Session, event_id: int | None) -> Event:
    event = db.get(Event, event_id) if event_id is not None else None
    if event is None or event.is_cancelled:
        raise ProposalError(f"Wydarzenie o numerze {event_id} nie istnieje")
    return event


def _iso(value: Any) -> str | None:
    return value.isoformat() if value is not None else None


def fingerprint(target: Task | Event) -> dict:
    """Odcisk celu propozycji; inny przy apply -> cel się zmienił.

    SQLite używa ponownie numerów usuniętych wierszy (np. po imporcie planu), więc
    sam `target_id` może wskazywać już inny element.
    """
    if isinstance(target, Event):
        return {
            "title": target.title,
            "start": _iso(target.start),
            "series_id": target.series_id,
            "occurrence_date": _iso(target.occurrence_date),
        }
    return {
        "title": target.title,
        "scheduled_start": _iso(target.scheduled_start),
        "deadline": _iso(target.deadline),
    }


def _check_fingerprint(expected: Any, target: Task | Event) -> None:
    # Propozycje sprzed wprowadzenia odcisku nie mają go i nie są sprawdzane.
    if expected is not None and expected != fingerprint(target):
        raise ProposalError(TARGET_CHANGED)


def _real_changes(fields: dict, schema, target) -> Any:
    """Patch bez pól równych bieżącym wartościom celu; pusty -> błąd."""
    patch = schema.model_validate(fields)
    same = [
        f for f in patch.model_fields_set if getattr(patch, f) == getattr(target, f)
    ]
    remaining = {f: v for f, v in fields.items() if f not in same}
    if not remaining:
        raise ProposalError("Ta zmiana niczego nie zmienia")
    return schema.model_validate(remaining)


def _build(db: Session, kind: str, args: Any) -> tuple[dict, int | None, str]:
    if not isinstance(args, dict):
        raise ProposalError("Argumenty propozycji muszą być obiektem")
    if kind == IMPORT_KIND:
        # Szkic z kodu odczytu zdjęć; pełna walidacja dopiero przy zatwierdzeniu,
        # bo szkic może mieć pozycje do poprawienia przez użytkownika.
        if not timetable_import.is_draft(args):
            raise ProposalError("Nieprawidłowy szkic planu zajęć")
        return args, None, timetable_import.summarize(args)
    if kind == SCHEDULE_KIND:
        # Plan ułożony przez kod (`services/planning.py`); walidacja przy apply.
        if not planning.is_plan(args):
            raise ProposalError("Nieprawidłowy plan dnia")
        return args, None, planning.summarize_plan(args)
    if kind == "create_task":
        _check_fields(args, TaskCreate)
        payload = TaskCreate.model_validate(args).model_dump(mode="json")
        return payload, None, summarize(kind, payload, None)
    if kind == "create_event":
        _check_fields(args, EventCreate)
        payload = EventCreate.model_validate(args).model_dump(mode="json")
        return payload, None, summarize(kind, payload, None)
    if kind == "delete_task":
        task = _find_task(db, _target_id(args, "task_id"))
        return {}, task.id, summarize(kind, {}, task)
    if kind == "delete_event":
        event = _find_event(db, _target_id(args, "event_id"))
        # `series_id` oznacza termin zajęć (usunięcie to jego odwołanie); apply
        # go ignoruje, służy tylko do wyświetlenia propozycji.
        payload = {"series_id": event.series_id} if event.series_id else {}
        return payload, event.id, summarize(kind, {}, event)
    if kind == "update_task":
        task = _find_task(db, _target_id(args, "task_id"))
        fields = {k: v for k, v in args.items() if k != "task_id"}
        _check_fields(fields, TaskUpdate)
        if not fields:
            raise ProposalError("Nie podano żadnych zmian")
        patch = _real_changes(fields, TaskUpdate, task)
        merge_patch(TaskCreate, TaskRead.model_validate(task), patch)
        payload = patch.model_dump(exclude_unset=True, mode="json")
        return payload, task.id, summarize(kind, payload, task)
    if kind == "update_event":
        event = _find_event(db, _target_id(args, "event_id"))
        fields = {k: v for k, v in args.items() if k != "event_id"}
        _check_fields(fields, EventUpdate)
        if not fields:
            raise ProposalError("Nie podano żadnych zmian")
        patch = _real_changes(fields, EventUpdate, event)
        merge_patch(EventCreate, EventRead.model_validate(event), patch)
        payload = patch.model_dump(exclude_unset=True, mode="json")
        return payload, event.id, summarize(kind, payload, event)
    raise ProposalError(f"Nieznany rodzaj propozycji: {kind}")


def build_proposal(db: Session, kind: str, args: Any) -> tuple[dict, int | None, str]:
    """Waliduje propozycję i zwraca `(payload, target_id, summary)`.

    Każdy błąd danych od modelu kończy się `ProposalError`.
    """
    try:
        return _build(db, kind, args)
    except ProposalError:
        raise
    except (ValidationError, RequestValidationError) as e:
        raise ProposalError(_validation_message(e)) from e
    except (TypeError, ValueError, KeyError, ArithmeticError) as e:
        raise ProposalError("Nieprawidłowe dane propozycji") from e


# --- cykl życia -------------------------------------------------------------


def create_proposal(
    db: Session,
    *,
    conversation_id: int | None,
    message_id: int | None,
    kind: str,
    args: Any,
) -> Proposal:
    """Zapisuje propozycję `pending` (commit); plan użytkownika się nie zmienia."""
    payload, target_id, summary = build_proposal(db, kind, args)
    if kind in _TARGETED_KINDS:
        target = db.get(_TARGETED_KINDS[kind], target_id)
        payload = {**payload, FINGERPRINT_KEY: fingerprint(target)}
    proposal = Proposal(
        conversation_id=conversation_id,
        message_id=message_id,
        kind=kind,
        target_id=target_id,
        payload=json.dumps(payload, ensure_ascii=False),
        summary=summary,
        status="pending",
    )
    db.add(proposal)
    db.commit()
    return proposal


def _claim(db: Session, proposal: Proposal, status: str) -> None:
    """Atomowo przejmuje propozycję `pending` w bieżącej transakcji.

    `UPDATE … WHERE status='pending'` zajmuje blokadę zapisu, więc równoległe
    zatwierdzenie czeka na commit i widzi rowcount 0 (409) zamiast wykonać zmianę
    drugi raz. Wycofanie transakcji przywraca `pending`.
    """
    result = db.execute(
        update(Proposal)
        .where(Proposal.id == proposal.id, Proposal.status == "pending")
        .values(status=status, error=None, resolved_at=datetime.now())
    )
    if result.rowcount != 1:
        db.rollback()
        db.refresh(proposal)
        raise ProposalConflict(ALREADY_RESOLVED)
    db.refresh(proposal)


def _execute(
    db: Session, proposal: Proposal, draft: dict | None, now: datetime
) -> int | None:
    """Wykonuje zmianę na aktualnym stanie (flush, bez commitu).

    Dla importu planu zajęć zwraca liczbę terminów zajęć, dla pozostałych `None`.
    """
    kind, payload = proposal.kind, json.loads(proposal.payload)
    expected = payload.pop(FINGERPRINT_KEY, None)
    if kind == IMPORT_KIND:
        if draft is not None:  # poprawiony szkic zastępuje odczytany
            proposal.payload = json.dumps(draft, ensure_ascii=False)
            proposal.summary = timetable_import.summarize(draft)
            payload = draft
        return timetable_import.replace_timetable(db, payload)
    if kind == SCHEDULE_KIND:
        planning.apply_plan(db, payload, now)
    elif kind == "create_task":
        plan_changes.create_task(db, TaskCreate.model_validate(payload))
    elif kind == "update_task":
        task = _find_task(db, proposal.target_id)
        _check_fingerprint(expected, task)
        plan_changes.update_task(db, task, TaskUpdate.model_validate(payload))
    elif kind == "delete_task":
        task = _find_task(db, proposal.target_id)
        _check_fingerprint(expected, task)
        plan_changes.delete_task(db, task)
    elif kind == "create_event":
        plan_changes.create_event(db, EventCreate.model_validate(payload))
    elif kind == "update_event":
        event = _find_event(db, proposal.target_id)
        _check_fingerprint(expected, event)
        plan_changes.update_event(db, event, EventUpdate.model_validate(payload))
    elif kind == "delete_event":
        event = _find_event(db, proposal.target_id)
        _check_fingerprint(expected, event)
        plan_changes.delete_event(db, event)
    else:
        raise ProposalError(f"Nieobsługiwany rodzaj propozycji: {kind}")
    return None


def apply_proposal(
    db: Session,
    proposal: Proposal,
    override_payload: dict | None = None,
    now: datetime | None = None,
) -> Proposal:
    """Zatwierdza propozycję w jednej transakcji i robi commit.

    Błąd w aktualnym stanie (np. usunięte zadanie) nie jest wyjątkiem: transakcja
    jest wycofywana, a propozycja dostaje `status="failed"` i polski `error`.
    Propozycja nie-`pending` -> `ProposalConflict`.

    `override_payload` (poprawiony szkic) przyjmuje tylko `import_timetable`. Szkic
    importu jest walidowany przed przejęciem propozycji: błąd -> `ProposalError`,
    a propozycja zostaje `pending` do poprawienia. Import wykonuje się pod
    `TIMETABLE_LOCK` aż do commitu; liczba terminów trafia do
    `proposal.occurrences`. Błąd zapisu importu (np. bazy) wycofuje transakcję
    i zgłasza `ProposalRetryable`: propozycja zostaje `pending`, więc ten sam
    szkic można zatwierdzić ponownie.

    `now` (domyślnie bieżący czas) sprawdza, czy bloki planu nie są już w przeszłości.
    """
    if proposal.status != "pending":
        raise ProposalConflict(ALREADY_RESOLVED)
    lock = nullcontext()
    if proposal.kind == IMPORT_KIND:
        draft = override_payload
        if draft is None:
            draft = json.loads(proposal.payload)
        try:
            timetable_import.validate_draft(draft)
        except timetable_import.DraftInvalid as e:
            raise ProposalError(str(e)) from e
        lock = TIMETABLE_LOCK
    elif override_payload is not None:
        raise ProposalError(
            "Poprawiona treść jest dozwolona tylko dla importu planu zajęć"
        )
    proposal_id, kind = proposal.id, proposal.kind
    with lock:
        _claim(db, proposal, "applied")
        try:
            occurrences = _execute(
                db, proposal, override_payload, now or datetime.now()
            )
        except (ProposalError, timetable_import.DraftInvalid) as e:
            error = str(e)
        except (ValidationError, RequestValidationError) as e:
            error = _validation_message(e)
        except (SQLAlchemyError, ValueError, TypeError, ArithmeticError) as e:
            if kind == IMPORT_KIND:
                db.rollback()  # przywraca `pending` i poprzedni plan zajęć
                raise ProposalRetryable(IMPORT_SAVE_FAILED) from e
            error = "Nie udało się zastosować zmiany"
        else:
            db.commit()
            # Atrybut tylko w pamięci (nie kolumna) dla odpowiedzi `apply`.
            proposal.occurrences = occurrences
            return proposal
        db.rollback()
        proposal = db.get(Proposal, proposal_id)
        proposal.status = "failed"
        proposal.error = error
        proposal.resolved_at = datetime.now()
        db.commit()
        return proposal


def reject_proposal(db: Session, proposal: Proposal) -> Proposal:
    _claim(db, proposal, "rejected")
    db.commit()
    return proposal
