"""Wyznaczanie wolnych okien i układanie zadań — czyste funkcje.

Bez bazy i bez zegara: czas „teraz” przychodzi parametrem. Każde zadanie trafia w
całości do jednego okna (bez dzielenia na bloki).
"""

from dataclasses import dataclass
from datetime import date, datetime, timedelta

Interval = tuple[datetime, datetime]

_PRIORITY_RANK = {"high": 0, "medium": 1, "low": 2}


@dataclass(frozen=True)
class PlanTask:
    id: int
    title: str
    minutes: int
    priority: str
    deadline: datetime | None


@dataclass(frozen=True)
class Placement:
    task_id: int
    start: datetime
    end: datetime
    after_deadline: bool


@dataclass(frozen=True)
class Unplaced:
    task_id: int
    title: str
    minutes: int


def study_window(day: date, prefs) -> Interval:
    """Godziny nauki danego dnia: sobota i niedziela → weekend, reszta → dni robocze."""
    if day.weekday() >= 5:
        start, end = prefs.weekend_start, prefs.weekend_end
    else:
        start, end = prefs.weekday_start, prefs.weekday_end
    return datetime.combine(day, start), datetime.combine(day, end)


def round_up_5(moment: datetime) -> datetime:
    """Zaokrąglenie w górę do pełnych 5 minut (sekundy zerowane)."""
    base = moment.replace(second=0, microsecond=0)
    if base != moment:
        base += timedelta(minutes=1)
    return base + timedelta(minutes=(-base.minute) % 5)


def free_slots(
    window: Interval,
    busy: list[Interval],
    break_minutes: int,
    not_before: datetime | None,
) -> list[Interval]:
    """Wolne okna w `window` po odjęciu zajętych przedziałów poszerzonych o przerwę.

    Granice okna nauki nie wymagają przerwy; `not_before` przycina początek.
    """
    start, end = window
    if not_before is not None:
        start = max(start, not_before)
    if start >= end:
        return []
    pad = timedelta(minutes=break_minutes)
    blocked = sorted(
        (busy_start - pad, busy_end + pad)
        for busy_start, busy_end in busy
        if busy_end > busy_start
    )
    slots: list[Interval] = []
    cursor = start
    for block_start, block_end in blocked:
        if block_end <= cursor:
            continue
        if block_start >= end:
            break
        if block_start > cursor:
            slots.append((cursor, block_start))
        cursor = max(cursor, block_end)
    if cursor < end:
        slots.append((cursor, end))
    return slots


def order_tasks(tasks: list[PlanTask], reference: datetime) -> list[PlanTask]:
    """Kolejność: po terminie, termin rosnąco (bez terminu na końcu), priorytet,
    dłuższe najpierw, `id`."""

    def key(task: PlanTask):
        overdue = task.deadline is not None and task.deadline < reference
        return (
            0 if overdue else 1,
            task.deadline is None,
            task.deadline or datetime.max,
            _PRIORITY_RANK.get(task.priority, 1),
            -task.minutes,
            task.id,
        )

    return sorted(tasks, key=key)


def place_tasks(
    tasks: list[PlanTask],
    slots: list[Interval],
    break_minutes: int,
    reference: datetime,
) -> tuple[list[Placement], list[Unplaced]]:
    """Każde zadanie na początku najwcześniejszego okna, w którym mieści się w całości.

    Po umieszczeniu okno zaczyna się od końca bloku plus przerwa.
    """
    free = list(slots)
    placed: list[Placement] = []
    unplaced: list[Unplaced] = []
    pad = timedelta(minutes=break_minutes)
    for task in order_tasks(tasks, reference):
        length = timedelta(minutes=task.minutes)
        for index, (slot_start, slot_end) in enumerate(free):
            if slot_start + length <= slot_end:
                end = slot_start + length
                placed.append(
                    Placement(
                        task_id=task.id,
                        start=slot_start,
                        end=end,
                        after_deadline=task.deadline is not None
                        and end > task.deadline,
                    )
                )
                free[index] = (end + pad, slot_end)
                break
        else:
            unplaced.append(Unplaced(task.id, task.title, task.minutes))
    return placed, unplaced
