"""Plan dnia i przeplanowanie („nie zdążyłem”) jako propozycja `schedule_plan`.

Dane z bazy zbiera ta usługa; okna i ułożenie liczy `services/scheduling.py`.
Plan trafia do użytkownika jako jedna propozycja, którą `apply` zapisuje w całości
albo wcale (`apply_plan`).
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Event, Proposal, Task
from app.services import proposals
from app.services.preferences import get_preferences
from app.services.scheduling import (
    Interval,
    PlanTask,
    free_slots,
    place_tasks,
    round_up_5,
    study_window,
)

SCHEDULE_KIND = "schedule_plan"
CATCH_UP_DAYS = 7

NO_TASKS = "Nie ma zadań do zaplanowania."
NOTHING_FITS_TODAY = "Żadne zadanie nie mieści się dziś w godzinach nauki."
NOTHING_FITS_WEEK = (
    "Żadne zadanie nie mieści się w najbliższych 7 dniach w godzinach nauki."
)
NO_MISSED = "Nie ma niewykonanych zadań do przeniesienia."
PAST_DAY = "Nie można planować dnia, który już minął."


class NothingToPlan(Exception):
    """Brak propozycji; komunikat dla użytkownika w `str(e)`."""


class PastDay(Exception):
    def __init__(self) -> None:
        super().__init__(PAST_DAY)


def _day_bounds(day: date) -> Interval:
    start = datetime.combine(day, time.min)
    return start, start + timedelta(days=1)


def _busy(db: Session, day: date, skip_task_ids: set[int]) -> list[Interval]:
    """Zajęte przedziały dnia: nieodwołane wydarzenia i bloki zadań, przycięte."""
    day_start, day_end = _day_bounds(day)
    events = db.scalars(
        select(Event).where(
            Event.is_cancelled.is_(False),
            Event.start < day_end,
            Event.end > day_start,
        )
    )
    tasks = db.scalars(
        select(Task).where(
            Task.scheduled_start.is_not(None),
            Task.scheduled_start < day_end,
            Task.scheduled_end > day_start,
        )
    )
    intervals = [(e.start, e.end) for e in events]
    intervals += [
        (t.scheduled_start, t.scheduled_end) for t in tasks if t.id not in skip_task_ids
    ]
    return [(max(s, day_start), min(e, day_end)) for s, e in intervals]


def _day_slots(
    db: Session, day: date, now: datetime, prefs, skip_task_ids: set[int]
) -> list[Interval]:
    not_before = round_up_5(now) if day == now.date() else None
    return free_slots(
        study_window(day, prefs),
        _busy(db, day, skip_task_ids),
        prefs.break_minutes,
        not_before,
    )


def _plan_task(task: Task) -> PlanTask:
    return PlanTask(
        id=task.id,
        title=task.title,
        minutes=task.estimated_minutes,
        priority=task.priority,
        deadline=task.deadline,
    )


def _payload(
    mode: str,
    tasks: list[Task],
    slots: list[Interval],
    break_minutes: int,
    reference: datetime,
    reason: str,
) -> dict:
    by_id = {task.id: task for task in tasks}
    placed, unplaced = place_tasks(
        [_plan_task(t) for t in tasks], slots, break_minutes, reference
    )
    if not placed:
        raise NothingToPlan(NOTHING_FITS_TODAY if mode == "day" else NOTHING_FITS_WEEK)
    return {
        "mode": mode,
        "items": [
            {
                "task_id": p.task_id,
                "title": by_id[p.task_id].title,
                "start": p.start.isoformat(),
                "end": p.end.isoformat(),
                "after_deadline": p.after_deadline,
                proposals.FINGERPRINT_KEY: proposals.fingerprint(by_id[p.task_id]),
            }
            for p in placed
        ],
        "unplaced": [
            {
                "task_id": u.task_id,
                "title": u.title,
                "reason": reason.format(minutes=u.minutes),
            }
            for u in unplaced
        ],
    }


def build_day_plan(db: Session, day: date, now: datetime) -> dict:
    """Plan dnia: zadania `todo` bez bloku w kalendarzu w wolnych oknach `day`."""
    if day < now.date():
        raise PastDay()
    tasks = list(
        db.scalars(
            select(Task)
            .where(Task.status == "todo", Task.scheduled_start.is_(None))
            .order_by(Task.id)
        )
    )
    if not tasks:
        raise NothingToPlan(NO_TASKS)
    prefs = get_preferences(db)
    slots = _day_slots(db, day, now, prefs, set())
    payload = _payload(
        "day",
        tasks,
        slots,
        prefs.break_minutes,
        datetime.combine(day, time.min),
        "nie mieści się dziś ({minutes} min)",
    )
    return {"mode": "day", "date": day.isoformat(), **payload}


def build_catch_up_plan(db: Session, now: datetime) -> dict:
    """Przeplanowanie: zadania `todo` z minionym blokiem na najbliższe 7 dni."""
    tasks = list(
        db.scalars(
            select(Task)
            .where(Task.status == "todo", Task.scheduled_end < now)
            .order_by(Task.id)
        )
    )
    if not tasks:
        raise NothingToPlan(NO_MISSED)
    prefs = get_preferences(db)
    skip = {task.id for task in tasks}
    slots: list[Interval] = []
    for offset in range(CATCH_UP_DAYS):
        day = now.date() + timedelta(days=offset)
        slots += _day_slots(db, day, now, prefs, skip)
    return _payload(
        "catch_up",
        tasks,
        slots,
        prefs.break_minutes,
        now,
        "nie mieści się w najbliższych 7 dniach ({minutes} min)",
    )


def _count(n: int) -> str:
    if n == 1:
        return "1 zadanie"
    if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14):
        return f"{n} zadania"
    return f"{n} zadań"


def summarize_plan(payload: dict) -> str:
    text = _count(len(payload["items"]))
    if payload["mode"] == "day":
        day = date.fromisoformat(payload["date"])
        text = f"Plan dnia · {proposals.day_label(day)}: {text}"
    else:
        text = f"Przeplanowanie: {text}"
    missing = len(payload.get("unplaced", []))
    return f"{text}, {missing} nie mieści się" if missing else text


def is_plan(value: Any) -> bool:
    return (
        isinstance(value, dict)
        and value.get("mode") in ("day", "catch_up")
        and isinstance(value.get("items"), list)
        and len(value["items"]) > 0
        and isinstance(value.get("unplaced", []), list)
    )


def create_plan_proposal(
    db: Session,
    payload: dict,
    *,
    conversation_id: int | None,
    message_id: int | None,
) -> Proposal:
    return proposals.create_proposal(
        db,
        conversation_id=conversation_id,
        message_id=message_id,
        kind=SCHEDULE_KIND,
        args=payload,
    )


# --- zatwierdzenie -----------------------------------------------------------


def _stale(reason: str) -> proposals.ProposalError:
    return proposals.ProposalError(
        f"Plan jest nieaktualny: {reason}. Ułóż go ponownie."
    )


def _overlapping(db: Session, start: datetime, end: datetime, skip: set[int]):
    event = db.scalars(
        select(Event).where(
            Event.is_cancelled.is_(False), Event.start < end, Event.end > start
        )
    ).first()
    if event is not None:
        return event.title
    task = db.scalars(
        select(Task).where(
            Task.scheduled_start < end,
            Task.scheduled_end > start,
            Task.id.not_in(skip),
        )
    ).first()
    return task.title if task is not None else None


def apply_plan(db: Session, payload: dict, now: datetime) -> None:
    """Sprawdza cały plan w aktualnym stanie i zapisuje bloki (flush, bez commitu).

    Każdy problem -> `ProposalError` z „Plan jest nieaktualny: …”; wywołujący
    wycofuje transakcję, więc nic nie zostaje zapisane.
    """
    prefs = get_preferences(db)
    plan_ids = {item["task_id"] for item in payload["items"]}
    blocks = []
    for item in payload["items"]:
        title = item["title"]
        task = db.get(Task, item["task_id"])
        if task is None:
            raise _stale(f"{title} zostało usunięte")
        if task.status != "todo":
            raise _stale(f"{task.title} jest już zrobione")
        expected = item.get(proposals.FINGERPRINT_KEY)
        if expected is not None and expected != proposals.fingerprint(task):
            raise _stale(f"{task.title} zmieniło się od czasu propozycji")
        start = datetime.fromisoformat(item["start"])
        end = datetime.fromisoformat(item["end"])
        # Odcisk nie obejmuje szacunku czasu, więc długość bloku sprawdzamy osobno.
        if end - start != timedelta(minutes=task.estimated_minutes):
            raise _stale(f"{task.title} zmieniło się od czasu propozycji")
        if start < now:
            raise _stale(f"{task.title} zaczyna się w przeszłości")
        window_start, window_end = study_window(start.date(), prefs)
        if not (window_start <= start < end <= window_end):
            raise _stale(f"{task.title} wychodzi poza godziny nauki")
        other = _overlapping(db, start, end, plan_ids)
        if other is not None:
            raise _stale(f"{task.title} nakłada się na {other}")
        for other_title, other_start, other_end in blocks:
            if other_start < end and start < other_end:
                raise _stale(f"{task.title} nakłada się na {other_title}")
        blocks.append((task.title, start, end))
    for item in payload["items"]:
        task = db.get(Task, item["task_id"])
        task.scheduled_start = datetime.fromisoformat(item["start"])
        task.scheduled_end = datetime.fromisoformat(item["end"])
    db.flush()
