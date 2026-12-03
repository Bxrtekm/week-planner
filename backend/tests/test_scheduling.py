from datetime import date, datetime, time
from types import SimpleNamespace

from app.services.scheduling import (
    PlanTask,
    Placement,
    Unplaced,
    free_slots,
    order_tasks,
    place_tasks,
    round_up_5,
    study_window,
)

DAY = date(2026, 12, 9)  # środa


def at(hour: int, minute: int = 0, day: date = DAY) -> datetime:
    return datetime.combine(day, time(hour, minute))


WINDOW = (at(8), at(20))
PREFS = SimpleNamespace(
    weekday_start=time(8, 0),
    weekday_end=time(20, 0),
    weekend_start=time(10, 0),
    weekend_end=time(18, 0),
    break_minutes=15,
)


def task(id, minutes, priority="medium", deadline=None, title=None):
    return PlanTask(
        id=id,
        title=title or f"Zadanie {id}",
        minutes=minutes,
        priority=priority,
        deadline=deadline,
    )


def test_study_window_weekday_and_weekend():
    assert study_window(DAY, PREFS) == (at(8), at(20))
    saturday = date(2026, 12, 12)
    assert study_window(saturday, PREFS) == (at(10, day=saturday), at(18, day=saturday))


def test_free_slots_between_events():
    busy = [(at(10), at(11, 30)), (at(14), at(15))]
    assert free_slots(WINDOW, busy, 15, None) == [
        (at(8), at(9, 45)),
        (at(11, 45), at(13, 45)),
        (at(15, 15), at(20)),
    ]


def test_free_slots_not_before_cuts_start():
    slots = free_slots(WINDOW, [(at(14), at(15))], 15, at(12, 10))
    assert slots == [(at(12, 10), at(13, 45)), (at(15, 15), at(20))]


def test_free_slots_after_window_end_is_empty():
    assert free_slots(WINDOW, [], 15, at(20, 30)) == []


def test_free_slots_busy_touching_window_edge():
    slots = free_slots(WINDOW, [(at(7, 30), at(8, 30))], 15, None)
    assert slots == [(at(8, 45), at(20))]


def test_free_slots_overlapping_busy_are_merged():
    busy = [(at(10), at(12)), (at(11), at(13))]
    assert free_slots(WINDOW, busy, 0, None) == [(at(8), at(10)), (at(13), at(20))]


def test_cancelled_event_frees_slot():
    # Odwołane wydarzenia odfiltrowuje usługa; bez nich całe okno jest wolne.
    assert free_slots(WINDOW, [], 15, None) == [WINDOW]


def test_event_over_midnight_blocks_both_days():
    # Wydarzenie 23:00–01:00 przycięte do dni: wieczór i ranek kolejnego dnia.
    late_window = (at(8), datetime.combine(DAY, time(23, 59)))
    assert free_slots(late_window, [(at(23), at(0, day=date(2026, 12, 10)))], 0, None)[
        -1
    ] == (at(8), at(23))
    next_day = date(2026, 12, 10)
    early_window = (at(0, day=next_day), at(8, day=next_day))
    assert free_slots(
        early_window, [(at(0, day=next_day), at(1, day=next_day))], 0, None
    ) == [(at(1, day=next_day), at(8, day=next_day))]


def test_order_tasks_overdue_then_deadline_then_priority_then_length():
    reference = at(8)
    tasks = [
        task(1, 30, "low"),
        task(2, 60, "high"),
        task(3, 30, "low", deadline=at(18, day=date(2026, 12, 11))),
        task(4, 30, "low", deadline=at(12, day=date(2026, 12, 8))),  # po terminie
        task(5, 90, "high"),
        task(6, 30, "medium"),
    ]
    assert [t.id for t in order_tasks(tasks, reference)] == [4, 3, 5, 2, 6, 1]


def test_place_tasks_first_fit_with_break():
    slots = free_slots(WINDOW, [(at(10), at(11, 30)), (at(14), at(15))], 15, None)
    placed, unplaced = place_tasks([task(1, 45), task(2, 90)], slots, 15, at(8))
    assert placed == [
        Placement(task_id=2, start=at(8), end=at(9, 30), after_deadline=False),
        Placement(task_id=1, start=at(11, 45), end=at(12, 30), after_deadline=False),
    ]
    assert unplaced == []


def test_place_tasks_too_long_is_unplaced():
    slots = [(at(8), at(10)), (at(12), at(13))]
    placed, unplaced = place_tasks(
        [task(7, 180, title="Projekt z baz danych")], slots, 15, at(8)
    )
    assert placed == []
    assert unplaced == [Unplaced(task_id=7, title="Projekt z baz danych", minutes=180)]


def test_place_tasks_marks_after_deadline():
    slots = [(at(12), at(20))]
    placed, _ = place_tasks([task(1, 60, deadline=at(12, 30))], slots, 15, at(8))
    assert placed[0].after_deadline is True
    placed, _ = place_tasks([task(1, 60, deadline=at(13))], slots, 15, at(8))
    assert placed[0].after_deadline is False


def test_round_up_5():
    assert round_up_5(datetime(2026, 12, 9, 12, 7, 30)) == at(12, 10)
    assert round_up_5(at(12, 10)) == at(12, 10)
    assert round_up_5(datetime(2026, 12, 9, 12, 10, 1)) == at(12, 15)
    assert round_up_5(datetime(2026, 12, 9, 23, 57)) == at(0, day=date(2026, 12, 10))
