import json
from datetime import date, datetime, time

import pytest

from app.models import Event, Task
from app.services.planning import (
    NothingToPlan,
    PastDay,
    build_catch_up_plan,
    build_day_plan,
    create_plan_proposal,
    summarize_plan,
)
from app.services.proposals import apply_proposal

DAY = date(2026, 12, 9)  # środa


def at(hour: int, minute: int = 0, day: date = DAY) -> datetime:
    return datetime.combine(day, time(hour, minute))


def add_task(db, title, minutes, **fields):
    task = Task(title=title, estimated_minutes=minutes, **fields)
    db.add(task)
    db.commit()
    return task


def add_event(db, title, start, end, **fields):
    event = Event(title=title, start=start, end=end, **fields)
    db.add(event)
    db.commit()
    return event


def items(payload):
    return [(i["title"], i["start"], i["end"]) for i in payload["items"]]


def test_plan_day_places_unscheduled_tasks_around_events(db):
    add_event(db, "Wykład z analizy", at(8), at(10))
    add_task(db, "Sprawozdanie z fizyki", 90, priority="high")
    add_task(db, "Algebra – powtórka", 45)
    payload = build_day_plan(db, DAY, now=at(7))
    assert payload["mode"] == "day"
    assert payload["date"] == "2026-12-09"
    assert items(payload) == [
        ("Sprawozdanie z fizyki", "2026-12-09T10:15:00", "2026-12-09T11:45:00"),
        ("Algebra – powtórka", "2026-12-09T12:00:00", "2026-12-09T12:45:00"),
    ]
    assert payload["unplaced"] == []
    assert all("_target" in i for i in payload["items"])


def test_plan_day_ignores_cancelled_and_counts_scheduled_task_blocks(db):
    add_event(db, "Odwołane", at(8), at(12), is_cancelled=True)
    add_task(
        db,
        "Już zaplanowane",
        60,
        scheduled_start=at(8),
        scheduled_end=at(9),
        status="done",
    )
    add_task(db, "Nowe", 30)
    payload = build_day_plan(db, DAY, now=at(7))
    assert items(payload) == [("Nowe", "2026-12-09T09:15:00", "2026-12-09T09:45:00")]


def test_plan_day_today_starts_from_now_rounded(db):
    add_task(db, "Nowe", 30)
    payload = build_day_plan(db, DAY, now=datetime(2026, 12, 9, 12, 7, 30))
    assert items(payload)[0][1] == "2026-12-09T12:10:00"


def test_plan_day_past_day_raises(db):
    add_task(db, "Nowe", 30)
    with pytest.raises(PastDay):
        build_day_plan(db, date(2026, 12, 8), now=at(7))


def test_plan_day_no_tasks_returns_message(db):
    with pytest.raises(NothingToPlan, match="Nie ma zadań do zaplanowania."):
        build_day_plan(db, DAY, now=at(7))


def test_plan_day_nothing_fits_returns_message(db):
    add_task(db, "Nowe", 30)
    with pytest.raises(
        NothingToPlan,
        match="Żadne zadanie nie mieści się dziś w godzinach nauki.",
    ):
        build_day_plan(db, DAY, now=at(20, 30))


def test_plan_day_unplaced_reason(db):
    add_task(db, "Projekt z baz danych", 900)
    add_task(db, "Krótkie", 30)
    payload = build_day_plan(db, DAY, now=at(7))
    assert payload["unplaced"] == [
        {
            "task_id": payload["unplaced"][0]["task_id"],
            "title": "Projekt z baz danych",
            "reason": "nie mieści się dziś (900 min)",
        }
    ]


def test_plan_day_weekend_uses_weekend_hours(db):
    add_task(db, "Nowe", 30)
    saturday = date(2026, 12, 12)
    payload = build_day_plan(db, saturday, now=at(7))
    assert items(payload)[0][1] == "2026-12-12T10:00:00"


def test_catch_up_moves_missed_tasks_to_next_days(db):
    yesterday = date(2026, 12, 8)
    add_task(
        db,
        "Zaległe",
        60,
        scheduled_start=at(10, day=yesterday),
        scheduled_end=at(11, day=yesterday),
    )
    add_task(db, "Nie ruszać", 60)  # niezaplanowane — nie należy do przeplanowania
    payload = build_catch_up_plan(db, now=at(20, 30))
    assert payload["mode"] == "catch_up"
    assert "date" not in payload
    assert items(payload) == [("Zaległe", "2026-12-10T08:00:00", "2026-12-10T09:00:00")]


def test_catch_up_nothing_missed(db):
    with pytest.raises(
        NothingToPlan, match="Nie ma niewykonanych zadań do przeniesienia."
    ):
        build_catch_up_plan(db, now=at(12))


def test_catch_up_unplaced_reason_seven_days(db):
    yesterday = date(2026, 12, 8)
    add_task(
        db,
        "Ogromne",
        2000,
        scheduled_start=at(10, day=yesterday),
        scheduled_end=at(11, day=yesterday),
    )
    add_task(
        db,
        "Małe",
        30,
        scheduled_start=at(12, day=yesterday),
        scheduled_end=at(13, day=yesterday),
    )
    payload = build_catch_up_plan(db, now=at(12))
    assert payload["unplaced"][0]["reason"] == (
        "nie mieści się w najbliższych 7 dniach (2000 min)"
    )


def test_catch_up_nothing_fits_message(db):
    yesterday = date(2026, 12, 8)
    add_task(
        db,
        "Ogromne",
        2000,
        scheduled_start=at(10, day=yesterday),
        scheduled_end=at(11, day=yesterday),
    )
    with pytest.raises(
        NothingToPlan,
        match="Żadne zadanie nie mieści się w najbliższych 7 dniach w godzinach nauki.",
    ):
        build_catch_up_plan(db, now=at(12))


def test_summarize_plan_polish_plural():
    def plan(n, unplaced=0, mode="day"):
        payload = {
            "mode": mode,
            "items": [{}] * n,
            "unplaced": [{}] * unplaced,
        }
        if mode == "day":
            payload["date"] = "2026-12-09"
        return payload

    assert summarize_plan(plan(1)) == "Plan dnia · śr 9.12: 1 zadanie"
    assert (
        summarize_plan(plan(2, 1)) == "Plan dnia · śr 9.12: 2 zadania, 1 nie mieści się"
    )
    assert summarize_plan(plan(5)) == "Plan dnia · śr 9.12: 5 zadań"
    assert summarize_plan(plan(12)) == "Plan dnia · śr 9.12: 12 zadań"
    assert summarize_plan(plan(22)) == "Plan dnia · śr 9.12: 22 zadania"
    assert summarize_plan(plan(3, mode="catch_up")) == "Przeplanowanie: 3 zadania"


def proposal_for(db, payload):
    return create_plan_proposal(db, payload, conversation_id=None, message_id=None)


def test_apply_plan_saves_all_blocks(db):
    first = add_task(db, "Pierwsze", 60)
    second = add_task(db, "Drugie", 30)
    proposal = proposal_for(db, build_day_plan(db, DAY, now=at(7)))
    assert proposal.kind == "schedule_plan"
    result = apply_proposal(db, proposal, now=at(7))
    assert result.status == "applied"
    db.refresh(first)
    db.refresh(second)
    assert (first.scheduled_start, first.scheduled_end) == (at(8), at(9))
    assert (second.scheduled_start, second.scheduled_end) == (at(9, 15), at(9, 45))


def test_apply_plan_conflict_with_new_event_fails_atomically(db):
    first = add_task(db, "Pierwsze", 60)
    second = add_task(db, "Sprawozdanie z fizyki", 30)
    proposal = proposal_for(db, build_day_plan(db, DAY, now=at(7)))
    add_event(db, "Wykład z analizy", at(9, 15), at(10))
    result = apply_proposal(db, proposal, now=at(7))
    assert result.status == "failed"
    assert result.error.startswith("Plan jest nieaktualny:")
    assert "Sprawozdanie z fizyki nakłada się na Wykład z analizy" in result.error
    assert result.error.endswith("Ułóż go ponownie.")
    db.refresh(first)
    db.refresh(second)
    assert first.scheduled_start is None and second.scheduled_start is None


def test_apply_plan_task_done_meanwhile_fails(db):
    task = add_task(db, "Pierwsze", 60)
    proposal = proposal_for(db, build_day_plan(db, DAY, now=at(7)))
    task.status = "done"
    db.commit()
    result = apply_proposal(db, proposal, now=at(7))
    assert result.status == "failed"
    assert "Pierwsze jest już zrobione" in result.error
    db.refresh(task)
    assert task.scheduled_start is None


def test_apply_plan_outside_new_study_hours_fails(db, client):
    add_task(db, "Pierwsze", 60)
    proposal = proposal_for(db, build_day_plan(db, DAY, now=at(7)))
    client.put(
        "/api/preferences",
        json={
            "weekday_start": "09:00:00",
            "weekday_end": "20:00:00",
            "weekend_start": "10:00:00",
            "weekend_end": "18:00:00",
            "break_minutes": 15,
        },
    )
    db.expire_all()
    result = apply_proposal(db, proposal, now=at(7))
    assert result.status == "failed"
    assert "Pierwsze wychodzi poza godziny nauki" in result.error


def test_schedule_plan_payload_hides_item_targets(db, client):
    add_task(db, "Pierwsze", 60)
    proposal = proposal_for(db, build_day_plan(db, DAY, now=at(7)))
    assert "_target" in json.loads(proposal.payload)["items"][0]
    response = client.post(f"/api/proposals/{proposal.id}/reject")
    assert response.status_code == 200
    body = response.json()
    assert all("_target" not in item for item in body["payload"]["items"])


def test_apply_plan_estimate_changed_meanwhile_fails(db):
    task = add_task(db, "Pierwsze", 60)
    proposal = proposal_for(db, build_day_plan(db, DAY, now=at(7)))
    task.estimated_minutes = 120
    db.commit()
    result = apply_proposal(db, proposal, now=at(7))
    assert result.status == "failed"
    assert "Pierwsze zmieniło się od czasu propozycji" in result.error
    db.refresh(task)
    assert task.scheduled_start is None


def test_apply_plan_block_already_started_fails(db):
    first = add_task(db, "Pierwsze", 60)
    second = add_task(db, "Drugie", 30)
    proposal = proposal_for(db, build_day_plan(db, DAY, now=at(7)))
    result = apply_proposal(db, proposal, now=at(9, 5))
    assert result.status == "failed"
    assert "Pierwsze zaczyna się w przeszłości" in result.error
    db.refresh(first)
    db.refresh(second)
    assert first.scheduled_start is None and second.scheduled_start is None


def test_apply_plan_task_deleted_meanwhile_fails(db):
    first = add_task(db, "Pierwsze", 60)
    second = add_task(db, "Drugie", 30)
    proposal = proposal_for(db, build_day_plan(db, DAY, now=at(7)))
    db.delete(second)
    db.commit()
    result = apply_proposal(db, proposal, now=at(7))
    assert result.status == "failed"
    assert "Drugie zostało usunięte" in result.error
    db.refresh(first)
    assert first.scheduled_start is None


def test_apply_plan_task_renamed_meanwhile_fails(db):
    task = add_task(db, "Pierwsze", 60)
    proposal = proposal_for(db, build_day_plan(db, DAY, now=at(7)))
    task.title = "Inne zadanie"
    db.commit()
    result = apply_proposal(db, proposal, now=at(7))
    assert result.status == "failed"
    assert "Inne zadanie zmieniło się od czasu propozycji" in result.error
    db.refresh(task)
    assert task.scheduled_start is None


def test_apply_plan_with_overlapping_blocks_fails(db):
    first = add_task(db, "Pierwsze", 60)
    second = add_task(db, "Drugie", 60)
    payload = build_day_plan(db, DAY, now=at(7))
    payload["items"][1]["start"] = at(8, 30).isoformat()
    payload["items"][1]["end"] = at(9, 30).isoformat()
    result = apply_proposal(db, proposal_for(db, payload), now=at(7))
    assert result.status == "failed"
    assert "nakłada się na" in result.error
    db.refresh(first)
    db.refresh(second)
    assert first.scheduled_start is None and second.scheduled_start is None


def test_event_over_midnight_blocks_both_days(db):
    next_day = date(2026, 12, 10)
    add_event(db, "Nocny wyjazd", at(18), at(10, day=next_day))
    add_task(db, "Nauka", 60)
    add_event(db, "Zajęcia", at(8), at(17))
    with pytest.raises(NothingToPlan):  # zostaje 17:15–17:45
        build_day_plan(db, DAY, now=at(7))
    payload = build_day_plan(db, next_day, now=at(7))
    assert items(payload) == [
        ("Nauka", "2026-12-10T10:15:00", "2026-12-10T11:15:00"),
    ]


def test_apply_plan_ignores_event_cancelled_meanwhile_and_keeps_others(db):
    event = add_event(db, "Wykład", at(8), at(10))
    task = add_task(db, "Nauka", 60)
    proposal = proposal_for(db, build_day_plan(db, DAY, now=at(7)))
    event.is_cancelled = True
    db.commit()
    assert apply_proposal(db, proposal, now=at(7)).status == "applied"
    db.refresh(task)
    assert task.scheduled_start == at(10, 15)
    # Odwołane wydarzenie nie zajmuje już czasu w kolejnym planie.
    add_task(db, "Projekt", 60)
    assert items(build_day_plan(db, DAY, now=at(7))) == [
        ("Projekt", "2026-12-09T08:00:00", "2026-12-09T09:00:00"),
    ]
