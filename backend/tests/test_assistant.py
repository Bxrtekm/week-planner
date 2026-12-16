import json
from datetime import date, datetime

from sqlalchemy import func, select

from app.models import (
    ChatMessage,
    Conversation,
    Event,
    Proposal,
    Semester,
    SemesterWeek,
    Task,
)
from app.schemas.events import EventCreate, EventUpdate
from app.schemas.proposals import ProposalRead
from app.schemas.tasks import TaskUpdate
from app.services.assistant import (
    SYSTEM_RULES,
    TOOLS,
    build_context,
    current_conversation,
    run_turn,
)
from app.services.llm import (
    ModelRateLimited,
    ModelUnavailable,
    TextDelta,
    ToolCall,
)
from tests.fakes import FakeChatModel

NOW = datetime(2026, 12, 2, 12, 0)
LIMIT_TEXT = "Nie udało mi się dokończyć — spróbuj sformułować prośbę inaczej."
RATE_LIMIT_TEXT = (
    "Przekroczono limit zapytań darmowego planu Gemini. Spróbuj ponownie za chwilę."
)
UNAVAILABLE_TEXT = "Asystent jest chwilowo niedostępny. Spróbuj ponownie."

NEW_TASK = {
    "title": "Algebra – powtórka",
    "estimated_minutes": 90,
    "priority": "high",
    "scheduled_start": "2026-12-02T16:00:00",
    "scheduled_end": "2026-12-02T17:30:00",
}


def _run(db, script, text="Cześć"):
    model = FakeChatModel(script)
    events = list(run_turn(db, model, text, NOW))
    return events, model


def _messages(db):
    return db.scalars(select(ChatMessage).order_by(ChatMessage.id)).all()


def _count(db, model):
    return db.scalar(select(func.count()).select_from(model))


def _texts(events):
    return "".join(e["text"] for e in events if e["type"] == "text")


def test_text_only_turn_streams_and_saves_reply(db):
    events, model = _run(
        db, [[TextDelta("Cześć"), TextDelta("! W czym pomóc?")]], text="Hej"
    )

    saved = _messages(db)
    assert [(m.role, m.content) for m in saved] == [
        ("user", "Hej"),
        ("assistant", "Cześć! W czym pomóc?"),
    ]
    assert events == [
        {"type": "text", "text": "Cześć"},
        {"type": "text", "text": "! W czym pomóc?"},
        {"type": "done", "message_id": saved[1].id},
    ]
    assert len(model.calls) == 1
    call = model.calls[0]
    assert call["messages"] == [{"role": "user", "text": "Hej"}]
    assert call["tools"] == TOOLS
    assert call["system"].startswith(SYSTEM_RULES)
    assert "2026-12-02" in call["system"]
    conversation = current_conversation(db)
    assert {m.conversation_id for m in saved} == {conversation.id}


def test_propose_tool_creates_proposal_event(db):
    call = ToolCall("c1", "propose_create_task", dict(NEW_TASK))
    events, model = _run(
        db,
        [
            [TextDelta("Proponuję:"), call],
            [TextDelta("Czeka na zatwierdzenie.")],
        ],
    )

    proposal = db.scalars(select(Proposal)).one()
    reply = _messages(db)[-1]
    assert proposal.status == "pending"
    assert proposal.kind == "create_task"
    assert proposal.message_id == reply.id
    assert proposal.conversation_id == reply.conversation_id
    assert [e["type"] for e in events] == ["text", "proposal", "text", "done"]
    card = events[1]["proposal"]
    assert isinstance(card, ProposalRead)
    assert card.id == proposal.id and card.status == "pending"
    assert card.summary == "Algebra – powtórka · śr 2.12, 16:00–17:30 · wysoki"
    assert events[-1] == {"type": "done", "message_id": reply.id}
    assert reply.content == "Proponuję:\n\nCzeka na zatwierdzenie."
    assert _texts(events) == reply.content

    second = model.calls[1]["messages"]
    assert second[-2] == {
        "role": "assistant",
        "text": "Proponuję:",
        "tool_calls": [call],
    }
    tool_message = second[-1]
    assert tool_message["role"] == "tool"
    assert tool_message["id"] == "c1"
    assert tool_message["name"] == "propose_create_task"
    assert tool_message["result"]["proposal_id"] == proposal.id
    assert tool_message["result"]["status"] == "pending"
    assert _count(db, Task) == 0


def test_invalid_proposal_returns_error_to_model(db):
    bad = {"title": "Algebra", "estimated_minutes": "90 minut"}
    events, model = _run(
        db,
        [
            [ToolCall("c1", "propose_create_task", bad)],
            [TextDelta("Podaj czas w minutach.")],
        ],
    )

    result = model.calls[1]["messages"][-1]["result"]
    assert set(result) == {"error"}
    assert "estimated_minutes" in result["error"]
    assert _count(db, Proposal) == 0
    assert [e["type"] for e in events] == ["text", "done"]


def test_unknown_tool_returns_error_to_model(db):
    events, model = _run(
        db,
        [
            [ToolCall("c1", "drop_database", {})],
            [TextDelta("Nie mogę tego zrobić.")],
        ],
    )

    assert model.calls[1]["messages"][-1] == {
        "role": "tool",
        "id": "c1",
        "name": "drop_database",
        "result": {"error": "Nieznane narzędzie: drop_database"},
    }
    assert _count(db, Proposal) == 0
    assert events[-1]["type"] == "done"


def test_read_tools_return_plan_data(db):
    done = Task(title="Sprawozdanie", estimated_minutes=60, status="done")
    todo = Task(
        title="Algebra",
        estimated_minutes=90,
        scheduled_start=datetime(2026, 12, 2, 16, 0),
        scheduled_end=datetime(2026, 12, 2, 17, 30),
    )
    visible = Event(
        title="Kolokwium",
        start=datetime(2026, 12, 3, 10, 0),
        end=datetime(2026, 12, 3, 11, 30),
        kind="exam",
    )
    cancelled = Event(
        title="Odwołane",
        start=datetime(2026, 12, 3, 12, 0),
        end=datetime(2026, 12, 3, 13, 0),
        is_cancelled=True,
    )
    db.add_all([done, todo, visible, cancelled])
    db.commit()

    events, model = _run(
        db,
        [
            [
                ToolCall("c1", "list_tasks", {}),
                ToolCall("c2", "list_tasks", {"status": "todo"}),
                ToolCall(
                    "c3",
                    "list_events",
                    {"start_date": "2026-12-03", "end_date": "2026-12-03"},
                ),
            ],
            [TextDelta("Masz kolokwium w czwartek.")],
        ],
    )

    results = [m["result"] for m in model.calls[1]["messages"] if m["role"] == "tool"]
    all_tasks, todo_tasks, listed_events = results
    assert [t["id"] for t in all_tasks["tasks"]] == [done.id, todo.id]
    assert todo_tasks["tasks"] == [
        {
            "id": todo.id,
            "title": "Algebra",
            "description": None,
            "deadline": None,
            "priority": "medium",
            "estimated_minutes": 90,
            "status": "todo",
            "scheduled_start": "2026-12-02T16:00:00",
            "scheduled_end": "2026-12-02T17:30:00",
        }
    ]
    assert [e["id"] for e in listed_events["events"]] == [visible.id]
    first = listed_events["events"][0]
    assert first["start"] == "2026-12-03T10:00:00"
    assert first["title"] == "Kolokwium" and first["kind"] == "exam"
    json.dumps(results)  # wyniki muszą dać się przesłać jako JSON
    assert events[-1]["type"] == "done"


def test_read_tools_report_bad_arguments(db):
    events, model = _run(
        db,
        [
            [
                ToolCall("c1", "list_tasks", {"status": "zrobione"}),
                ToolCall("c2", "list_events", {"start_date": "jutro"}),
                ToolCall(
                    "c3",
                    "list_events",
                    {"start_date": "2026-12-10", "end_date": "2026-12-01"},
                ),
                ToolCall(
                    "c4",
                    "list_events",
                    {"start_date": "2026-01-01", "end_date": "2026-12-31"},
                ),
            ],
            [TextDelta("Ok.")],
        ],
    )

    results = [m["result"] for m in model.calls[1]["messages"] if m["role"] == "tool"]
    assert len(results) == 4
    assert all(set(r) == {"error"} and r["error"] for r in results)
    assert events[-1]["type"] == "done"


def test_tool_only_turn_saves_message_with_proposals(db):
    events, model = _run(
        db,
        [[ToolCall("c1", "propose_create_task", dict(NEW_TASK))], []],
    )

    reply = _messages(db)[-1]
    proposal = db.scalars(select(Proposal)).one()
    assert reply.role == "assistant" and reply.content == ""
    assert proposal.message_id == reply.id
    assert [e["type"] for e in events] == ["proposal", "done"]
    assert events[-1] == {"type": "done", "message_id": reply.id}
    assert len(model.calls) == 2


def test_empty_reply_is_explained_and_saved(db):
    events, _ = _run(db, [[ToolCall("c1", "list_tasks", {})], []])

    text = "Asystent nie zwrócił odpowiedzi. Spróbuj sformułować prośbę inaczej."
    reply = _messages(db)[-1]
    assert reply.content == text
    assert events == [
        {"type": "text", "text": text},
        {"type": "done", "message_id": reply.id},
    ]


def test_loop_stops_after_five_rounds(db):
    script = [[ToolCall(f"c{i}", "list_tasks", {})] for i in range(6)]
    events, model = _run(db, script)

    assert len(model.calls) == 5
    reply = _messages(db)[-1]
    assert reply.content == LIMIT_TEXT
    assert events[-2] == {"type": "text", "text": LIMIT_TEXT}
    assert events[-1] == {"type": "done", "message_id": reply.id}


def test_loop_limit_text_is_separated_from_earlier_text(db):
    script = [[TextDelta("Sprawdzam."), ToolCall("c0", "list_tasks", {})]] + [
        [ToolCall(f"c{i}", "list_tasks", {})] for i in range(1, 5)
    ]
    events, _ = _run(db, script)

    assert _messages(db)[-1].content == f"Sprawdzam.\n\n{LIMIT_TEXT}"
    assert _texts(events) == _messages(db)[-1].content


def test_rate_limit_mid_stream_saves_partial_reply(db):
    events, _ = _run(
        db, [[TextDelta("Zaraz sprawdzę"), ModelRateLimited()]], text="Co mam jutro?"
    )

    assert events == [
        {"type": "text", "text": "Zaraz sprawdzę"},
        {"type": "error", "message": RATE_LIMIT_TEXT},
    ]
    assert [(m.role, m.content) for m in _messages(db)] == [
        ("user", "Co mam jutro?"),
        ("assistant", "Zaraz sprawdzę\n\n(Odpowiedź przerwana.)"),
    ]


def test_model_error_before_any_text_saves_interrupted_reply(db):
    events, _ = _run(db, [[ModelUnavailable()]])

    assert events == [{"type": "error", "message": UNAVAILABLE_TEXT}]
    assert _messages(db)[-1].content == "(Odpowiedź przerwana.)"


def test_unexpected_error_is_reported_as_unavailable(db):
    events, _ = _run(db, [[TextDelta("Hm"), RuntimeError("awaria")]])

    assert events[-1] == {"type": "error", "message": UNAVAILABLE_TEXT}
    assert _messages(db)[-1].content == "Hm\n\n(Odpowiedź przerwana.)"


def test_history_is_limited_to_20_messages_with_proposal_outcomes(db):
    conversation = Conversation()
    db.add(conversation)
    db.commit()
    messages = []
    for i in range(11):
        messages.append(
            ChatMessage(
                conversation_id=conversation.id, role="user", content=f"pytanie {i}"
            )
        )
        messages.append(
            ChatMessage(
                conversation_id=conversation.id,
                role="assistant",
                content=f"odpowiedź {i}",
            )
        )
    db.add_all(messages)
    db.commit()
    for message, outcomes in [
        (messages[1], ["applied"]),  # poza oknem 20 wiadomości
        (messages[-1], ["applied", "rejected", "failed", "pending"]),
    ]:
        for status in outcomes:
            db.add(
                Proposal(
                    conversation_id=conversation.id,
                    message_id=message.id,
                    kind="create_task",
                    payload="{}",
                    summary=f"Zadanie {status}",
                    status=status,
                )
            )
    db.commit()

    _, model = _run(db, [[TextDelta("Ok.")]], text="nowe pytanie")

    sent = model.calls[0]["messages"]
    assert len(sent) == 20
    assert sent[0] == {"role": "assistant", "text": "odpowiedź 1"}
    assert sent[-1] == {"role": "user", "text": "nowe pytanie"}
    assert sent[-2] == {
        "role": "assistant",
        "text": "odpowiedź 10\n"
        "[propozycja: Zadanie applied — zatwierdzona]\n"
        "[propozycja: Zadanie rejected — odrzucona]\n"
        "[propozycja: Zadanie failed — nieudana]\n"
        "[propozycja: Zadanie pending — oczekuje]",
    }
    assert sent[-3] == {"role": "user", "text": "pytanie 10"}


def test_history_includes_only_current_conversation(db):
    old = Conversation()
    db.add(old)
    db.commit()
    db.add(ChatMessage(conversation_id=old.id, role="user", content="stare"))
    current = Conversation()
    db.add(current)
    db.commit()

    _, model = _run(db, [[TextDelta("Ok.")]], text="nowe")

    assert model.calls[0]["messages"] == [{"role": "user", "text": "nowe"}]
    assert current_conversation(db).id == current.id
    assert {m.conversation_id for m in _messages(db)[1:]} == {current.id}


def test_context_contains_date_week_label_and_ids(db):
    semester = Semester(
        name="Zimowy", start_date=date(2026, 10, 1), end_date=date(2027, 1, 31)
    )
    db.add(semester)
    db.commit()
    db.add(
        SemesterWeek(semester_id=semester.id, week_start=date(2026, 11, 30), label="B")
    )
    scheduled = Task(
        title="Algebra – powtórka",
        estimated_minutes=90,
        priority="high",
        scheduled_start=datetime(2026, 12, 4, 16, 0),
        scheduled_end=datetime(2026, 12, 4, 17, 30),
    )
    unscheduled = Task(
        title="Przeczytać rozdział 3",
        estimated_minutes=45,
        deadline=datetime(2026, 12, 10, 12, 0),
    )
    done = Task(
        title="Oddane sprawozdanie",
        estimated_minutes=30,
        status="done",
        scheduled_start=datetime(2026, 12, 1, 9, 0),
        scheduled_end=datetime(2026, 12, 1, 10, 0),
    )
    done_unscheduled = Task(title="Stara notatka", estimated_minutes=10, status="done")
    next_week = Task(
        title="Projekt na przyszły tydzień",
        estimated_minutes=60,
        scheduled_start=datetime(2026, 12, 8, 10, 0),
        scheduled_end=datetime(2026, 12, 8, 11, 0),
    )
    lecture = Event(
        title="Analiza",
        start=datetime(2026, 12, 3, 10, 0),
        end=datetime(2026, 12, 3, 11, 30),
        kind="class",
        location="204",
    )
    cancelled = Event(
        title="Odwołany wykład",
        start=datetime(2026, 12, 1, 8, 0),
        end=datetime(2026, 12, 1, 9, 30),
        is_cancelled=True,
    )
    db.add_all(
        [scheduled, unscheduled, done, done_unscheduled, next_week, lecture, cancelled]
    )
    db.commit()

    context = build_context(db, NOW)

    assert "2026-12-02" in context
    assert "środa" in context
    assert "12:00" in context
    assert "tydzień B" in context
    assert f"id {scheduled.id}: Algebra – powtórka" in context
    assert f"id {unscheduled.id}: Przeczytać rozdział 3" in context
    assert "45 min" in context and "2026-12-10" in context
    assert f"id {lecture.id}: Analiza" in context
    assert "Odwołany wykład" not in context
    assert "Oddane sprawozdanie" not in context
    assert "Stara notatka" not in context
    assert "Projekt na przyszły tydzień" not in context


def test_context_without_semester_says_so(db):
    context = build_context(db, NOW)

    assert "poza semestrem" in context
    assert "tydzień A" not in context and "tydzień B" not in context


def test_tools_match_schemas():
    names = [tool.name for tool in TOOLS]
    assert names == [
        "list_events",
        "list_tasks",
        "propose_create_task",
        "propose_update_task",
        "propose_delete_task",
        "propose_create_event",
        "propose_update_event",
        "propose_delete_event",
        "propose_day_plan",
        "propose_catch_up",
    ]
    params = {tool.name: tool.parameters for tool in TOOLS}
    for spec in params.values():
        assert spec["type"] == "object"
        assert set(spec.get("required", [])) <= set(spec["properties"])
    update_task = set(params["propose_update_task"]["properties"])
    assert update_task == {"task_id", *TaskUpdate.model_fields}
    update_event = set(params["propose_update_event"]["properties"])
    assert update_event == {"event_id", *EventUpdate.model_fields}
    create_event = params["propose_create_event"]
    assert set(create_event["properties"]) == set(EventCreate.model_fields)
    assert set(create_event["required"]) == {"title", "start", "end"}
    create_task = params["propose_create_task"]
    assert set(create_task["required"]) == {"title", "estimated_minutes"}
    assert params["propose_delete_task"]["required"] == ["task_id"]
    assert params["propose_delete_event"]["required"] == ["event_id"]


def test_assistant_tool_propose_day_plan_creates_proposal(db):
    db.add(Task(title="Algebra – powtórka", estimated_minutes=60))
    db.commit()
    call = ToolCall("c1", "propose_day_plan", {"date": "2026-12-03"})
    events, model = _run(db, [[call], [TextDelta("Czeka na zatwierdzenie.")]])
    proposal = db.scalars(select(Proposal)).one()
    assert proposal.kind == "schedule_plan"
    assert proposal.message_id == _messages(db)[-1].id
    assert proposal.summary == "Plan dnia · czw 3.12: 1 zadanie"
    assert [e["type"] for e in events] == ["proposal", "text", "done"]
    result = model.calls[1]["messages"][-1]["result"]
    assert result["proposal_id"] == proposal.id


def test_assistant_tool_day_plan_nothing_to_plan_returns_message_to_model(db):
    call = ToolCall("c1", "propose_day_plan", {})
    _, model = _run(db, [[call], [TextDelta("Nie ma czego planować.")]])
    assert _count(db, Proposal) == 0
    result = model.calls[1]["messages"][-1]["result"]
    assert result == {"error": "Nie ma zadań do zaplanowania."}


def test_assistant_tool_catch_up_and_rules_mention_tools(db):
    call = ToolCall("c1", "propose_catch_up", {})
    _, model = _run(db, [[call], [TextDelta("Nic do przeniesienia.")]])
    result = model.calls[1]["messages"][-1]["result"]
    assert result == {"error": "Nie ma niewykonanych zadań do przeniesienia."}
    assert "propose_day_plan" in SYSTEM_RULES and "propose_catch_up" in SYSTEM_RULES


def test_context_names_yesterday_and_tomorrow(db):
    # Bez tego model liczył „jutro” od dnia z wcześniejszych wiadomości.
    context = build_context(db, datetime(2026, 12, 31, 14, 0))
    assert "Dzisiaj: czwartek, 2026-12-31" in context
    assert "Wczoraj: środa, 2026-12-30. Jutro: piątek, 2027-01-01." in context
