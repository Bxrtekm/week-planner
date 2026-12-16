import json
import threading
from datetime import datetime

import pytest
from sqlalchemy import event as sa_event
from sqlalchemy import func, select

from app import database
from app.models import Event, Proposal, Task
from app.services.proposals import (
    ProposalConflict,
    ProposalError,
    apply_proposal,
    build_proposal,
    create_proposal,
    reject_proposal,
)


def _propose(db, kind, **args):
    return create_proposal(
        db, conversation_id=None, message_id=None, kind=kind, args=args
    )


def _count(db, model):
    return db.scalar(select(func.count()).select_from(model))


def test_build_task_proposal_creates_pending_row_and_summary(db):
    scheduled = _propose(
        db,
        "create_task",
        title="Algebra – powtórka",
        estimated_minutes=90,
        priority="high",
        scheduled_start="2026-12-02T16:00:00",
        scheduled_end="2026-12-02T17:30:00",
    )
    assert scheduled.status == "pending" and scheduled.target_id is None
    assert scheduled.summary == "Algebra – powtórka · śr 2.12, 16:00–17:30 · wysoki"
    assert json.loads(scheduled.payload)["title"] == "Algebra – powtórka"

    unscheduled = _propose(
        db,
        "create_task",
        title="Przeczytać rozdział 3",
        estimated_minutes=45,
        deadline="2026-12-05T12:00:00",
    )
    assert unscheduled.summary == (
        "Przeczytać rozdział 3 · termin sob 5.12 12:00 · 45 min"
    )
    bare = _propose(db, "create_task", title="Zakupy", estimated_minutes=45)
    assert bare.summary == "Zakupy · 45 min"

    event = _propose(
        db,
        "create_event",
        title="Kolokwium",
        start="2026-12-03T10:00:00",
        end="2026-12-03T11:30:00",
    )
    assert event.summary == "Kolokwium · czw 3.12, 10:00–11:30"


@pytest.mark.parametrize(
    "kind, args",
    [
        ("create_task", {"title": "A", "estimated_minutes": "90 minut"}),
        ("create_task", {"estimated_minutes": 30}),
        ("create_task", {"title": "A", "estimated_minutes": 30, "kolor": "red"}),
        (
            "create_task",
            {
                "title": "A",
                "estimated_minutes": 30,
                "deadline": "2026-12-05T12:00:00Z",
            },
        ),
        (
            "create_event",
            {
                "title": "A",
                "start": "2026-12-03T11:00:00",
                "end": "2026-12-03T10:00:00",
            },
        ),
        ("create_event", "nie słownik"),
        ("fly_to_moon", {}),
        ("import_timetable", {}),
    ],
)
def test_build_proposal_rejects_bad_arguments(db, kind, args):
    with pytest.raises(ProposalError) as error:
        create_proposal(db, conversation_id=None, message_id=None, kind=kind, args=args)
    assert str(error.value)
    assert _count(db, Proposal) == 0


@pytest.mark.parametrize(
    "kind, args",
    [
        ("update_task", {"task_id": 999, "title": "X"}),
        ("delete_task", {"task_id": 999}),
        ("update_event", {"event_id": 999, "title": "X"}),
        ("delete_event", {"event_id": 999}),
        ("update_task", {"title": "X"}),
        ("update_task", {"task_id": "abc", "title": "X"}),
    ],
)
def test_update_proposal_for_missing_task_is_rejected(db, kind, args):
    with pytest.raises(ProposalError):
        build_proposal(db, kind, args)
    assert _count(db, Proposal) == 0


def test_update_and_delete_proposals_validate_and_summarize(db):
    task = Task(title="Sprawozdanie z fizyki", estimated_minutes=60)
    db.add(task)
    db.commit()
    lone_start = {"task_id": task.id, "scheduled_start": "2026-12-04T14:00:00"}
    with pytest.raises(ProposalError):
        build_proposal(db, "update_task", lone_start)
    with pytest.raises(ProposalError):
        build_proposal(db, "update_task", {"task_id": task.id})
    payload, target_id, summary = build_proposal(
        db,
        "update_task",
        {**lone_start, "scheduled_end": "2026-12-04T15:00:00"},
    )
    assert target_id == task.id
    assert set(payload) == {"scheduled_start", "scheduled_end"}
    assert summary == "Sprawozdanie z fizyki → pt 4.12, 14:00–15:00"

    task.scheduled_start = datetime(2026, 12, 4, 14, 0)
    task.scheduled_end = datetime(2026, 12, 4, 15, 0)
    db.commit()
    move = build_proposal(
        db,
        "update_task",
        {
            "task_id": task.id,
            "scheduled_start": "2026-12-03T18:00:00",
            "scheduled_end": "2026-12-03T19:00:00",
        },
    )[2]
    assert move == "Sprawozdanie z fizyki: pt 4.12 14:00 → czw 3.12 18:00"
    fields = build_proposal(
        db, "update_task", {"task_id": task.id, "priority": "high", "status": "done"}
    )[2]
    assert fields == "Sprawozdanie z fizyki: priorytet, status"
    deleted = build_proposal(db, "delete_task", {"task_id": task.id})[2]
    assert deleted == "Sprawozdanie z fizyki · pt 4.12, 14:00–15:00"


def test_summary_shows_every_change_made_with_new_time(db):
    task = Task(title="Projekt", estimated_minutes=60)
    event = Event(
        title="Spotkanie",
        start=datetime(2026, 12, 4, 14, 0),
        end=datetime(2026, 12, 4, 15, 0),
    )
    db.add_all([task, event])
    db.commit()
    change = {
        "task_id": task.id,
        "scheduled_start": "2026-12-31T23:00:00",
        "scheduled_end": "2027-01-01T01:00:00",
        "priority": "high",
        "status": "done",
    }
    first = build_proposal(db, "update_task", change)[2]
    assert (
        first == "Projekt → czw 31.12, 23:00–pt 1.1 01:00 · zmiana: priorytet, status"
    )

    task.scheduled_start = datetime(2026, 12, 4, 14, 0)
    task.scheduled_end = datetime(2026, 12, 4, 16, 0)
    db.commit()
    move = build_proposal(db, "update_task", change)[2]
    assert move == (
        "Projekt: pt 4.12 14:00 → czw 31.12 23:00 · zmiana: priorytet, status"
    )

    # Inna długość: sam nowy początek ukryłby zmianę końca.
    longer = build_proposal(
        db,
        "update_event",
        {
            "event_id": event.id,
            "start": "2026-12-04T18:00:00",
            "end": "2026-12-04T21:00:00",
            "title": "Narada",
        },
    )[2]
    assert longer == ("Spotkanie: pt 4.12 14:00 → pt 4.12, 18:00–21:00 · zmiana: tytuł")


def test_apply_create_task_creates_task(db):
    proposal = _propose(db, "create_task", title="Zakupy", estimated_minutes=30)
    result = apply_proposal(db, proposal)
    assert result.status == "applied" and result.resolved_at is not None
    assert db.scalars(select(Task.title)).all() == ["Zakupy"]


def test_apply_update_event_detaches_series_occurrence(db, class_occurrence):
    event = db.scalars(select(Event).order_by(Event.start)).first()
    proposal = _propose(db, "update_event", event_id=event.id, location="301")
    assert proposal.target_id == event.id
    assert apply_proposal(db, proposal).status == "applied"
    db.refresh(event)
    assert event.location == "301" and event.is_detached is True


def test_apply_delete_event_cancels_series_occurrence(db, class_occurrence):
    event = db.scalars(select(Event).order_by(Event.start)).first()
    proposal = _propose(db, "delete_event", event_id=event.id)
    assert apply_proposal(db, proposal).status == "applied"
    db.refresh(event)
    assert event.is_cancelled is True


def test_delete_event_payload_marks_series_occurrence(db, class_occurrence):
    event = db.scalars(select(Event).order_by(Event.start)).first()
    proposal = _propose(db, "delete_event", event_id=event.id)
    assert json.loads(proposal.payload)["series_id"] == event.series_id
    assert apply_proposal(db, proposal).status == "applied"
    db.refresh(event)
    assert event.is_cancelled is True


def test_delete_event_payload_has_no_series_for_plain_event(db):
    plain = Event(
        title="Spotkanie",
        kind="meeting",
        start=datetime(2026, 10, 5, 9),
        end=datetime(2026, 10, 5, 10),
    )
    db.add(plain)
    db.commit()
    proposal = _propose(db, "delete_event", event_id=plain.id)
    assert json.loads(proposal.payload).get("series_id") is None
    assert apply_proposal(db, proposal).status == "applied"
    assert db.get(Event, plain.id) is None


def test_apply_twice_returns_409(client, db):
    proposal = _propose(db, "create_task", title="Zakupy", estimated_minutes=30)
    first = client.post(f"/api/proposals/{proposal.id}/apply")
    assert first.status_code == 200
    body = first.json()
    assert body["status"] == "applied" and body["payload"]["title"] == "Zakupy"
    second = client.post(f"/api/proposals/{proposal.id}/apply")
    assert second.status_code == 409
    assert second.json()["detail"] == "Ta propozycja została już rozpatrzona"
    assert client.post(f"/api/proposals/{proposal.id}/reject").status_code == 409
    assert len(client.get("/api/tasks").json()) == 1


def test_apply_after_target_deleted_fails(client, db):
    task = Task(title="Stare", estimated_minutes=30)
    db.add(task)
    db.commit()
    proposal = _propose(db, "update_task", task_id=task.id, title="Nowe")
    assert client.delete(f"/api/tasks/{task.id}").status_code == 204
    r = client.post(f"/api/proposals/{proposal.id}/apply")
    assert r.status_code == 200
    assert r.json()["status"] == "failed"
    assert "nie istnieje" in r.json()["error"]
    assert client.get("/api/tasks").json() == []


def test_apply_fails_when_merged_state_became_invalid(db):
    event = Event(
        title="Spotkanie",
        start=datetime(2026, 12, 3, 10, 0),
        end=datetime(2026, 12, 3, 11, 0),
    )
    db.add(event)
    db.commit()
    proposal = _propose(
        db, "update_event", event_id=event.id, start="2026-12-03T10:30:00"
    )
    # Koniec nie należy do odcisku celu, więc dochodzi do walidacji scalenia.
    event.end = datetime(2026, 12, 3, 10, 15)
    db.commit()
    result = apply_proposal(db, proposal)
    assert result.status == "failed" and result.error
    assert result.error != "Ten element zmienił się od czasu propozycji."
    db.refresh(event)
    assert event.start == datetime(2026, 12, 3, 10, 0)


def test_stale_task_proposal_fails_after_id_reuse(client, db):
    old = Task(title="Referat", estimated_minutes=30)
    db.add(old)
    db.commit()
    proposal = _propose(db, "delete_task", task_id=old.id)
    assert client.delete(f"/api/tasks/{old.id}").status_code == 204
    created = client.post(
        "/api/tasks", json={"title": "Zakupy", "estimated_minutes": 20}
    ).json()
    assert created["id"] == proposal.target_id  # SQLite użył numeru ponownie

    r = client.post(f"/api/proposals/{proposal.id}/apply")
    assert r.status_code == 200
    assert r.json()["status"] == "failed"
    assert r.json()["error"] == "Ten element zmienił się od czasu propozycji."
    assert [t["title"] for t in client.get("/api/tasks").json()] == ["Zakupy"]


def test_fingerprint_is_hidden_and_not_a_change(client, db):
    task = Task(title="Referat", estimated_minutes=30)
    db.add(task)
    db.commit()
    proposal = _propose(
        db,
        "update_task",
        task_id=task.id,
        scheduled_start="2026-12-02T16:00:00",
        scheduled_end="2026-12-02T17:00:00",
    )
    stored = json.loads(proposal.payload)
    assert stored["_target"] == {
        "title": "Referat",
        "scheduled_start": None,
        "deadline": None,
    }
    r = client.post(f"/api/proposals/{proposal.id}/apply")
    body = r.json()
    assert body["status"] == "applied"
    assert set(body["payload"]) == {"scheduled_start", "scheduled_end"}
    db.refresh(task)
    assert task.scheduled_start == datetime(2026, 12, 2, 16, 0)


def test_reject_marks_rejected(client, db):
    proposal = _propose(db, "create_task", title="Zakupy", estimated_minutes=30)
    r = client.post(f"/api/proposals/{proposal.id}/reject")
    assert r.status_code == 200 and r.json()["status"] == "rejected"
    assert client.get("/api/tasks").json() == []
    other = _propose(db, "create_task", title="Inne", estimated_minutes=30)
    assert reject_proposal(db, other).status == "rejected"


def test_proposal_endpoints_unknown_and_body(client, db):
    assert client.post("/api/proposals/999/apply").status_code == 404
    assert client.post("/api/proposals/999/reject").status_code == 404
    proposal = _propose(db, "create_task", title="Zakupy", estimated_minutes=30)
    r = client.post(
        f"/api/proposals/{proposal.id}/apply", json={"payload": {"title": "X"}}
    )
    assert r.status_code == 422
    assert client.post(f"/api/proposals/{proposal.id}/apply").json()["status"] == (
        "applied"
    )


def test_huge_numbers_become_proposal_errors_or_failed_proposals(client, db):
    for kind, args in [
        ("delete_task", {"task_id": 10**20}),
        ("update_event", {"event_id": 10**20, "title": "X"}),
    ]:
        with pytest.raises(ProposalError):
            build_proposal(db, kind, args)
    proposal = _propose(db, "create_task", title="Wielkie", estimated_minutes=10**20)
    r = client.post(f"/api/proposals/{proposal.id}/apply")
    assert r.status_code == 200 and r.json()["status"] == "failed"
    assert r.json()["error"]
    assert client.post(f"/api/proposals/{proposal.id}/apply").status_code == 409
    assert client.get("/api/tasks").json() == []


def test_concurrent_applies_create_only_one_task(client, db):
    """Dwa równoczesne zatwierdzenia tej samej propozycji (podwójne kliknięcie).

    Słuchacz `before_flush` zatrzymuje zapis zadania, aż druga sesja dojdzie do
    tego samego miejsca. Bez atomowego przejęcia propozycji obie tworzą zadanie.
    """
    proposal = _propose(db, "create_task", title="Raz", estimated_minutes=30)
    proposal_id = proposal.id
    barrier = threading.Barrier(2, timeout=1)

    def wait_for_other_apply(session, flush_context, instances):
        if any(isinstance(obj, Task) for obj in session.new):
            try:
                barrier.wait()
            except threading.BrokenBarrierError:
                pass  # druga sesja czeka na swoją kolej, tak ma być

    outcomes = []

    def apply_in_own_session():
        session = database.SessionLocal()
        try:
            apply_proposal(session, session.get(Proposal, proposal_id))
            outcomes.append("applied")
        except ProposalConflict:
            outcomes.append("conflict")
        finally:
            session.close()

    sa_event.listen(database.SessionLocal, "before_flush", wait_for_other_apply)
    try:
        threads = [threading.Thread(target=apply_in_own_session) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
    finally:
        sa_event.remove(database.SessionLocal, "before_flush", wait_for_other_apply)

    assert sorted(outcomes) == ["applied", "conflict"]
    assert len(client.get("/api/tasks").json()) == 1


def test_update_payload_keeps_only_real_changes(db):
    event = Event(
        title="Kolokwium",
        start=datetime(2026, 12, 4, 14, 0),
        end=datetime(2026, 12, 4, 15, 0),
    )
    db.add(event)
    db.commit()
    payload, _, summary = build_proposal(
        db,
        "update_event",
        {
            "event_id": event.id,
            "title": "Kolokwium",
            "start": "2026-12-03T18:00:00",
            "end": "2026-12-03T19:00:00",
        },
    )
    assert set(payload) == {"start", "end"}
    assert summary == "Kolokwium: pt 4.12 14:00 → czw 3.12 18:00"
    task = Task(title="Zadanie", estimated_minutes=30, priority="medium")
    db.add(task)
    db.commit()
    with pytest.raises(ProposalError, match="niczego nie zmienia"):
        build_proposal(
            db,
            "update_task",
            {"task_id": task.id, "title": "Zadanie", "priority": "medium"},
        )
    with pytest.raises(ProposalError, match="niczego nie zmienia"):
        build_proposal(
            db, "update_event", {"event_id": event.id, "start": "2026-12-04T14:00:00"}
        )
