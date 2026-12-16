"""Odczyt planu zajęć ze zdjęć: łączenie tygodni, szkic, endpoint i zatwierdzenie."""

from datetime import datetime

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError

from app import config
from app.main import app
from app.models import CalendarException, ClassSeries, Event, Proposal, Task
from app.routers.timetable_import import get_vision_model_dependency
from app.services.llm import (
    NOT_CONFIGURED_MESSAGE,
    RATE_LIMITED_MESSAGE,
    ModelOutputInvalid,
    ModelRateLimited,
)
from app.services import timetable_import
from app.services.proposals import create_proposal
from app.services.timetable_import import IMPORT_SCHEMA, build_draft, merge_classes
from tests.fakes import FakeVisionModel

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 32
WEBP = b"RIFF\x00\x00\x00\x00WEBPVP8 " + b"\x00" * 32
UNREADABLE = "Nie udało się odczytać planu ze zdjęć. Spróbuj wyraźniejszego zdjęcia."


def _class(subject, weekday=0, start="08:00", end="09:30", room="101", **extra):
    item = {
        "subject": subject,
        "form": "lecture",
        "weekday": weekday,
        "start_time": start,
        "end_time": end,
        "room": room,
        "lecturer": "dr Kowalski",
        "uncertain": False,
    }
    item.update(extra)
    return item


def _raw(classes_a, classes_b=None, **extra):
    raw = {
        "semester": {"name": "", "start_date": None, "end_date": None},
        "week_labels": [],
        "exceptions": [],
        "classes_week_a": classes_a,
        "classes_week_b": classes_b or [],
    }
    raw.update(extra)
    return raw


def _post(client, model, files):
    app.dependency_overrides[get_vision_model_dependency] = lambda: model
    try:
        return client.post("/api/timetable-import", files=files)
    finally:
        app.dependency_overrides.clear()


def _count(db, model, *where):
    return db.scalar(select(func.count()).select_from(model).where(*where))


# --- łączenie i szkic -------------------------------------------------------


def test_merge_classes_marks_ab_a_and_b():
    both = _class("Algebra")
    only_a = _class("Fizyka", weekday=1)
    only_b = _class("Chemia", weekday=2)
    other_room = _class("Algebra", room="102")
    merged = merge_classes([both, only_a], [dict(both), only_b, other_room])
    weeks = {(c["subject"], c["room"]): c["weeks"] for c in merged}
    assert weeks == {
        ("Algebra", "101"): "AB",
        ("Fizyka", "101"): "A",
        ("Chemia", "101"): "B",
        ("Algebra", "102"): "B",
    }
    assert len(merged) == 4


def test_merge_without_week_b_marks_all_ab():
    merged = merge_classes([_class("Algebra"), _class("Fizyka", weekday=1)], None)
    assert [c["weeks"] for c in merged] == ["AB", "AB"]


def test_build_draft_keeps_invalid_items_with_warning():
    raw = _raw(
        [
            _class("Algebra", start="8:00", end="9:30"),
            _class("Fizyka", weekday=9),
            _class("Chemia", start="12:00", end="11:00"),
            _class("Biologia", form="warsztaty"),
        ],
        semester={"name": "Zimowy", "start_date": "2026-10-01", "end_date": None},
        exceptions=[
            {"date": "2026-11-11", "kind": "day_off", "note": "Święto"},
            {"date": "2026-11-12", "kind": "swap", "swap_weekday": None},
        ],
        week_labels=[{"week_start": "2026-10-05", "label": "C"}],
    )
    draft = build_draft(raw, has_week_b=False)
    assert set(draft) == {
        "semester",
        "week_labels",
        "exceptions",
        "classes",
        "warnings",
    }
    assert draft["semester"] == {
        "name": "Zimowy",
        "start_date": "2026-10-01",
        "end_date": None,
    }
    classes = {c["subject"]: c for c in draft["classes"]}
    assert len(classes) == 4
    assert classes["Algebra"]["uncertain"] is False
    assert classes["Algebra"]["start_time"] == "08:00:00"
    assert classes["Algebra"]["weeks"] == "AB"
    for subject in ("Fizyka", "Chemia", "Biologia"):
        assert classes[subject]["uncertain"] is True
    assert classes["Fizyka"]["weekday"] == 9
    assert draft["exceptions"][0]["uncertain"] is False
    assert draft["exceptions"][1]["uncertain"] is True
    assert draft["week_labels"][0]["uncertain"] is True
    warnings = " ".join(draft["warnings"])
    for fragment in ("Fizyka", "Chemia", "Biologia", "2026-11-12", "2026-10-05"):
        assert fragment in warnings
    assert "daty semestru" in warnings


# --- endpoint ---------------------------------------------------------------


def test_import_creates_pending_proposal_with_draft(client, db):
    raw = _raw([_class("Algebra"), _class("Fizyka", weekday=1)], [_class("Algebra")])
    model = FakeVisionModel(raw)
    files = {
        "week_a": ("a.png", PNG, "image/png"),
        "week_b": ("b.jpg", JPEG, "image/jpeg"),
        "calendar": ("c.webp", WEBP, "image/webp"),
    }
    response = _post(client, model, files)
    assert response.status_code == 201
    body = response.json()
    proposal = db.get(Proposal, body["proposal_id"])
    assert proposal.kind == "import_timetable" and proposal.status == "pending"
    assert proposal.message_id is None and proposal.conversation_id is None
    weeks = {c["subject"]: c["weeks"] for c in body["draft"]["classes"]}
    assert weeks == {"Algebra": "AB", "Fizyka": "A"}
    call = model.calls[0]
    assert call["images"] == [
        (PNG, "image/png"),
        (JPEG, "image/jpeg"),
        (WEBP, "image/webp"),
    ]
    assert call["schema"] == IMPORT_SCHEMA
    # Import nie zmienia planu, dopóki propozycja nie zostanie zatwierdzona.
    assert _count(db, ClassSeries) == 0


def test_import_rejects_wrong_type_and_size(client, db):
    model = FakeVisionModel(_raw([_class("Algebra")]))
    wrong = _post(client, model, {"week_a": ("a.gif", b"GIF89a" + PNG, "image/gif")})
    assert wrong.status_code == 415
    assert wrong.json()["detail"] == "Dozwolone formaty: JPG, PNG, WebP"
    big = PNG + b"\x00" * (5 * 1024 * 1024)
    files = {
        "week_a": ("a.png", PNG, "image/png"),
        "week_b": ("b.png", big, "image/png"),
    }
    too_big = _post(client, model, files)
    assert too_big.status_code == 413
    assert too_big.json()["detail"] == "Zdjęcie jest większe niż 5 MB"
    assert model.calls == []
    assert _count(db, Proposal) == 0


@pytest.mark.parametrize(
    "result",
    [
        ModelOutputInvalid(),
        {"semester": "zima", "classes_week_a": "brak"},
        _raw([]),
        _raw(["Algebra"]),
    ],
)
def test_import_rejects_malformed_model_output(client, db, result):
    response = _post(
        client, FakeVisionModel(result), {"week_a": ("a.png", PNG, "image/png")}
    )
    assert response.status_code == 422
    assert response.json()["detail"] == UNREADABLE
    assert _count(db, Proposal) == 0


def test_import_without_key_returns_503(client, monkeypatch):
    monkeypatch.setattr(config, "GEMINI_API_KEY", None)
    response = client.post(
        "/api/timetable-import", files={"week_a": ("a.png", PNG, "image/png")}
    )
    assert response.status_code == 503
    assert response.json()["detail"] == NOT_CONFIGURED_MESSAGE


def test_import_rate_limited_returns_429(client):
    response = _post(
        client,
        FakeVisionModel(ModelRateLimited()),
        {"week_a": ("a.png", PNG, "image/png")},
    )
    assert response.status_code == 429
    assert response.json()["detail"] == RATE_LIMITED_MESSAGE


# --- zatwierdzenie ----------------------------------------------------------


def _import(client):
    response = _post(
        client,
        FakeVisionModel(_raw([_class("Szkic")])),
        {"week_a": ("a.png", PNG, "image/png")},
    )
    assert response.status_code == 201
    return response.json()


def test_apply_import_replaces_timetable_and_keeps_manual_items(
    client, db, class_occurrence
):
    semester, _ = class_occurrence
    db.add(
        CalendarException(
            semester_id=semester.id, date=semester.start_date, kind="day_off"
        )
    )
    manual = Event(
        title="Dentysta", start=datetime(2026, 10, 6, 9), end=datetime(2026, 10, 6, 10)
    )
    task = Task(title="Referat", estimated_minutes=60)
    db.add_all([manual, task])
    db.commit()
    imported = _import(client)

    draft = dict(imported["draft"])
    draft["semester"] = {
        "name": "Zimowy 2026/27",
        "start_date": "2026-10-05",
        "end_date": "2026-10-18",
    }
    draft["week_labels"] = [
        {"week_start": "2026-10-05", "label": "A", "uncertain": False}
    ]
    draft["exceptions"] = [
        {
            "date": "2026-10-14",
            "kind": "day_off",
            "note": "Rektorskie",
            "uncertain": False,
        }
    ]
    draft["classes"] = [
        _class("Fizyka", weekday=0, weeks="A"),
        _class("Chemia", weekday=2, start="10:00", end="11:30", weeks="AB"),
    ]
    response = client.post(
        f"/api/proposals/{imported['proposal_id']}/apply", json={"payload": draft}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "applied"
    # Fizyka: tydzień A (5.10); Chemia: 7.10 i 14.10, ale 14.10 to dzień wolny.
    assert body["occurrences"] == 2
    assert body["payload"]["semester"]["name"] == "Zimowy 2026/27"

    db.expire_all()
    subjects = sorted(s.subject for s in db.scalars(select(ClassSeries)))
    assert subjects == ["Chemia", "Fizyka"]
    titles = sorted(e.title for e in db.scalars(select(Event)))
    assert titles == ["Chemia (wykład)", "Dentysta", "Fizyka (wykład)"]
    assert db.get(Task, task.id) is not None
    exceptions = list(db.scalars(select(CalendarException)))
    assert [(e.date.isoformat(), e.note) for e in exceptions] == [
        ("2026-10-14", "Rektorskie")
    ]
    weeks = client.get("/api/semester/weeks").json()
    assert [(w["week_start"], w["label"]) for w in weeks] == [
        ("2026-10-05", "A"),
        ("2026-10-12", "B"),
    ]
    assert client.get("/api/semester").json()["start_date"] == "2026-10-05"
    again = client.post(f"/api/proposals/{imported['proposal_id']}/apply")
    assert again.status_code == 409


def _valid_draft(imported, *classes):
    draft = dict(imported["draft"])
    draft["semester"] = {
        "name": "Zimowy",
        "start_date": "2026-10-05",
        "end_date": "2026-10-11",
    }
    draft["classes"] = list(classes)
    return draft


def test_stale_event_proposal_fails_after_import(client, db, class_occurrence):
    old = db.scalars(select(Event).order_by(Event.id)).first()
    old_id = old.id
    proposal = create_proposal(
        db,
        conversation_id=None,
        message_id=None,
        kind="delete_event",
        args={"event_id": old_id},
    )
    imported = _import(client)
    draft = _valid_draft(imported, _class("Fizyka", weekday=2))
    applied = client.post(
        f"/api/proposals/{imported['proposal_id']}/apply", json={"payload": draft}
    )
    assert applied.json()["status"] == "applied"
    db.expire_all()
    reused = db.get(Event, old_id)
    assert reused is not None and reused.title == "Fizyka (wykład)"

    response = client.post(f"/api/proposals/{proposal.id}/apply")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "failed"
    assert body["error"] == "Ten element zmienił się od czasu propozycji."
    assert "_target" not in body["payload"]
    db.expire_all()
    assert db.get(Event, old_id).is_cancelled is False


def test_import_save_error_keeps_proposal_pending_for_retry(
    client, db, class_occurrence, monkeypatch
):
    imported = _import(client)
    url = f"/api/proposals/{imported['proposal_id']}/apply"
    draft = _valid_draft(imported, _class("Fizyka", weekday=2))
    original = timetable_import.replace_timetable

    def failing(session, payload):
        original(session, payload)  # częściowy zapis musi zostać wycofany
        raise SQLAlchemyError("dysk pełny")

    monkeypatch.setattr(timetable_import, "replace_timetable", failing)
    response = client.post(url, json={"payload": draft})
    assert response.status_code == 503
    assert response.json()["detail"] == (
        "Nie udało się zapisać planu zajęć. Spróbuj ponownie."
    )
    db.expire_all()
    stored = db.get(Proposal, imported["proposal_id"])
    assert stored.status == "pending" and stored.error is None
    assert [s.subject for s in db.scalars(select(ClassSeries))] == ["Algebra"]

    monkeypatch.setattr(timetable_import, "replace_timetable", original)
    retry = client.post(url, json={"payload": draft})
    assert retry.status_code == 200
    assert retry.json()["status"] == "applied"
    db.expire_all()
    assert [s.subject for s in db.scalars(select(ClassSeries))] == ["Fizyka"]


def test_apply_import_requires_semester_dates(client, db):
    imported = _import(client)
    url = f"/api/proposals/{imported['proposal_id']}/apply"
    # Szkic z odczytu nie ma dat semestru (brak zdjęcia kalendarza).
    response = client.post(url)
    assert response.status_code == 422
    detail = response.json()["detail"]
    assert "semestr, data początku — brak wartości" in detail
    assert "semestr, data końca — brak wartości" in detail
    draft = dict(imported["draft"])
    draft["semester"] = {"name": "Zimowy", "start_date": "2026-10-05", "end_date": None}
    response = client.post(url, json={"payload": draft})
    assert response.status_code == 422
    assert "semestr, data końca — brak wartości" in response.json()["detail"]
    draft["semester"]["end_date"] = "2026-10-18"
    draft["classes"] = [_class("Algebra"), _class("Fizyka", form="warsztaty")]
    response = client.post(url, json={"payload": draft})
    assert response.status_code == 422
    detail = response.json()["detail"]
    assert "zajęcia, pozycja 2, forma — nieprawidłowa wartość" in detail
    for english in ("semester", "start_date", "classes", "form —", "."):
        assert english not in detail.removeprefix("Nieprawidłowy szkic")
    db.expire_all()
    assert db.get(Proposal, imported["proposal_id"]).status == "pending"
    assert _count(db, ClassSeries) == 0


def test_import_treats_empty_optional_files_as_absent(client):
    model = FakeVisionModel(_raw([_class("Algebra")]))
    files = {
        "week_a": ("a.png", PNG, "image/png"),
        "week_b": ("", b"", "application/octet-stream"),
        "calendar": ("pusty.png", b"", "image/png"),
    }
    response = _post(client, model, files)
    assert response.status_code == 201
    assert model.calls[0]["images"] == [(PNG, "image/png")]
    assert "tygodnia B" not in model.calls[0]["prompt"].split("Zasady:")[0]


@pytest.mark.parametrize(
    "files",
    [
        {"week_a": ("", b"", "application/octet-stream")},
        {"week_a": ("a.png", b"", "image/png")},
        {"week_b": ("b.png", PNG, "image/png")},
    ],
)
def test_import_requires_week_a(client, db, files):
    model = FakeVisionModel(_raw([_class("Algebra")]))
    response = _post(client, model, files)
    assert response.status_code == 422
    assert response.json()["detail"] == "Dodaj zdjęcie planu tygodnia A"
    assert model.calls == []
    assert _count(db, Proposal) == 0


# --- błędne dane odczytane ze zdjęć -------------------------------------------

SEMESTER = {"name": "Zimowy", "start_date": "2026-10-01", "end_date": "2027-01-31"}


def test_draft_keeps_unreadable_values_with_warnings():
    raw = _raw(
        [_class("Algebra", start="ok. 8", end="9.30")],
        semester={"name": "Zimowy", "start_date": "1 października", "end_date": ""},
        exceptions=[{"date": "jutro", "kind": "day_off"}],
        week_labels=[{"week_start": "2026-10-06", "label": "A"}],  # wtorek
    )
    draft = build_draft(raw, has_week_b=False)
    algebra = draft["classes"][0]
    assert algebra["start_time"] == "ok. 8"
    assert algebra["end_time"] == "09:30:00"
    assert algebra["uncertain"] is True
    assert draft["exceptions"][0]["uncertain"] is True
    assert draft["week_labels"][0]["uncertain"] is True
    text = "\n".join(draft["warnings"])
    assert "Uzupełnij daty semestru" in text
    assert "Algebra" in text and "Wyjątek jutro" in text
    assert "Tydzień musi zaczynać się w poniedziałek" in text


def test_draft_warns_about_reversed_semester_and_exception_outside():
    reversed_dates = {**SEMESTER, "start_date": "2027-02-28"}
    draft = build_draft(_raw([_class("A")], semester=reversed_dates), False)
    assert "Koniec semestru nie może być przed początkiem" in draft["warnings"]

    outside = [{"date": "2027-05-03", "kind": "day_off", "uncertain": False}]
    raw = _raw([_class("A")], semester=SEMESTER, exceptions=outside)
    draft = build_draft(raw, False)
    assert "Wyjątek 2027-05-03: data poza semestrem" in draft["warnings"]
    assert draft["exceptions"][0]["uncertain"] is True


@pytest.mark.parametrize(
    "raw",
    [
        [],
        {"classes_week_a": "brak"},
        {"classes_week_a": ["Algebra"]},
        _raw([_class("A")], semester="Zimowy"),
    ],
)
def test_draft_without_timetable_structure_is_unreadable(raw):
    with pytest.raises(timetable_import.DraftUnreadable):
        build_draft(raw, has_week_b=False)


@pytest.mark.parametrize(
    "change, message",
    [
        (
            {"week_labels": [{"week_start": "2026-10-06", "label": "A"}]},
            "Tydzień musi zaczynać się w poniedziałek",
        ),
        (
            {"week_labels": [{"week_start": "2027-03-01", "label": "A"}]},
            "Tydzień poza semestrem",
        ),
        (
            {"week_labels": [{"week_start": "2026-10-05", "label": "A"}] * 2},
            "Ten sam tydzień podano kilka razy",
        ),
        (
            {"exceptions": [{"date": "2027-05-03", "kind": "day_off"}]},
            "Data wyjątku poza semestrem",
        ),
        (
            {"exceptions": [{"date": "2026-11-11", "kind": "day_off"}] * 2},
            "Na jeden dzień podano kilka wyjątków",
        ),
        ({"semester": None}, "Nieprawidłowy szkic planu zajęć"),
    ],
)
def test_invalid_draft_is_rejected_and_timetable_kept(client, db, change, message):
    client.put("/api/semester", json=SEMESTER)
    item = {**_class("Stare zajęcia"), "weeks": "AB"}
    client.post("/api/semester/classes", json=item)
    before = _count(db, Event)
    draft = {
        "semester": SEMESTER,
        "week_labels": [],
        "exceptions": [],
        "classes": [{**_class("Nowe"), "weeks": "AB"}],
        "warnings": [],
    }
    proposal = create_proposal(
        db,
        conversation_id=None,
        message_id=None,
        kind="import_timetable",
        args=draft,
    )
    body = {"payload": {**draft, **change}}
    response = client.post(f"/api/proposals/{proposal.id}/apply", json=body)
    assert message in str(response.json())
    assert response.json().get("status") != "applied"
    db.expire_all()
    assert _count(db, Event) == before > 0
    assert db.scalars(select(ClassSeries.subject)).all() == ["Stare zajęcia"]
