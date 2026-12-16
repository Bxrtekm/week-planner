"""Tura rozmowy z asystentem: kontekst, pętla narzędzi i zapis odpowiedzi.

Asystent niczego nie zmienia w planie: narzędzia `propose_*` tworzą propozycje
`pending`, które zatwierdza dopiero użytkownik (`apply_proposal`).
"""

import logging
from collections.abc import Callable, Generator, Iterator
from datetime import date, datetime, time, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ChatMessage, Conversation, Event, Proposal, SemesterWeek, Task
from app.schemas.events import EventRead
from app.schemas.proposals import ProposalRead
from app.schemas.tasks import TaskRead
from app.services import plan_changes, planning
from app.services.llm import (
    ChatModel,
    ModelError,
    ModelUnavailable,
    TextDelta,
    ToolCall,
    ToolSpec,
)
from app.services.proposals import ProposalError, create_proposal
from app.services.timetable import monday_of

logger = logging.getLogger(__name__)

MAX_HISTORY = 20
MAX_ROUNDS = 5
MAX_RANGE_DAYS = 31
INTERRUPTED_SUFFIX = "\n\n(Odpowiedź przerwana.)"
LOOP_LIMIT_TEXT = "Nie udało mi się dokończyć — spróbuj sformułować prośbę inaczej."
EMPTY_REPLY_TEXT = (
    "Asystent nie zwrócił odpowiedzi. Spróbuj sformułować prośbę inaczej."
)

WEEKDAYS = (
    "poniedziałek",
    "wtorek",
    "środa",
    "czwartek",
    "piątek",
    "sobota",
    "niedziela",
)
_SHORT_DAYS = ("pon", "wt", "śr", "czw", "pt", "sob", "nd")
_WEEK_LABELS = {"A": "tydzień A", "B": "tydzień B", "off": "tydzień wolny od zajęć"}
_EVENT_KINDS = {
    "class": "zajęcia",
    "exam": "egzamin",
    "meeting": "spotkanie",
    "work": "praca",
    "other": "inne",
}
_PRIORITIES = {"low": "niski", "medium": "średni", "high": "wysoki"}
_OUTCOMES = {
    "applied": "zatwierdzona",
    "rejected": "odrzucona",
    "failed": "nieudana",
    "pending": "oczekuje",
}

SYSTEM_RULES = """\
Jesteś asystentem planowania tygodnia dla studenta w aplikacji Week Planner. \
Odpowiadasz zawsze po polsku, krótko i konkretnie.

Zasady:
- Nigdy nie twierdź, że zmieniłeś plan — nie możesz niczego zmienić sam. Każdą \
zmianę (nowe zadanie lub wydarzenie, zmiana, przesunięcie, zaplanowanie, oznaczenie \
jako zrobione, usunięcie) zgłaszasz narzędziem propose_*, a w odpowiedzi piszesz, \
że propozycja czeka na zatwierdzenie przez użytkownika.
- Gdy brakuje daty, godziny albo szacowanego czasu zadania, dopytaj zamiast zgadywać.
- Daty i godziny w narzędziach podawaj w formacie YYYY-MM-DDTHH:MM:SS w czasie \
lokalnym, bez strefy czasowej; same daty w formacie YYYY-MM-DD.
- Tydzień zaczyna się w poniedziałek. Dni tygodnia sprawdzaj w kalendarzu z kontekstu.
- Plan zajęć (semestr, tygodnie A/B, wyjątki, zajęcia cykliczne) zmienia się tylko \
na ekranie „Plan zajęć”; nie proponuj zmian tych reguł. Możesz zaproponować zmianę \
pojedynczego terminu zajęć, a usunięcie terminu zajęć oznacza odwołanie tego terminu.
- „Dzisiaj”, „jutro” i „wczoraj” bierz zawsze z kontekstu, nie z dni, o których była \
mowa wcześniej w rozmowie.
- W narzędziach wskazuj zadania i wydarzenia przez ich id z kontekstu albo z wyników \
list_events i list_tasks; nie wymyślaj id. W odpowiedziach dla użytkownika nie podawaj \
id, tylko nazwy. Starsze i dalsze dane doczytaj tymi \
narzędziami.
- Gdy użytkownik prosi o zaplanowanie dnia, użyj propose_day_plan; gdy mówi, że \
nie zdążył zrobić zaplanowanych zadań, użyj propose_catch_up. Nie układaj takiego \
planu samodzielnie z pojedynczych propose_update_task.
- Gdy narzędzie zwróci błąd, popraw dane albo dopytaj użytkownika.
- W historii rozmowy przy Twoich odpowiedziach jest dopisany wynik propozycji, \
np. „[propozycja: … — zatwierdzona]”; „oczekuje” znaczy, że użytkownik jeszcze \
nie zdecydował.\
"""


# --- narzędzia --------------------------------------------------------------


def _datetime_field(description: str) -> dict:
    return {
        "type": "string",
        "description": f"{description}; format YYYY-MM-DDTHH:MM:SS, czas lokalny",
    }


def _params(properties: dict, required: tuple[str, ...] = ()) -> dict:
    schema = {"type": "object", "properties": properties}
    if required:
        schema["required"] = list(required)
    return schema


def _pick(fields: dict, names: tuple[str, ...]) -> dict:
    return {name: fields[name] for name in names}


_TASK_FIELDS = {
    "title": {"type": "string", "description": "Tytuł zadania"},
    "description": {"type": "string", "description": "Opis zadania"},
    "deadline": _datetime_field("Termin wykonania"),
    "priority": {
        "type": "string",
        "enum": ["low", "medium", "high"],
        "description": "Priorytet: low = niski, medium = średni, high = wysoki",
    },
    "estimated_minutes": {
        "type": "integer",
        "description": "Szacowany czas w minutach, większy od zera",
    },
    "status": {
        "type": "string",
        "enum": ["todo", "done"],
        "description": "todo = do zrobienia, done = zrobione",
    },
    "scheduled_start": _datetime_field(
        "Początek zaplanowanej pracy (razem z scheduled_end)"
    ),
    "scheduled_end": _datetime_field(
        "Koniec zaplanowanej pracy (razem z scheduled_start)"
    ),
}
_EVENT_FIELDS = {
    "title": {"type": "string", "description": "Tytuł wydarzenia"},
    "description": {"type": "string", "description": "Opis wydarzenia"},
    "location": {"type": "string", "description": "Miejsce, np. sala"},
    "start": _datetime_field("Początek"),
    "end": _datetime_field("Koniec, po początku"),
    "kind": {
        "type": "string",
        "enum": ["class", "exam", "meeting", "work", "other"],
        "description": (
            "Rodzaj: class = zajęcia, exam = egzamin, meeting = spotkanie, "
            "work = praca, other = inne"
        ),
    },
}
_TASK_ID = {"task_id": {"type": "integer", "description": "id zadania"}}
_EVENT_ID = {"event_id": {"type": "integer", "description": "id wydarzenia"}}
_DATE = {"type": "string", "description": "Data YYYY-MM-DD"}

TOOLS: list[ToolSpec] = [
    ToolSpec(
        "list_events",
        "Lista wydarzeń (bez odwołanych) z id w zakresie dat włącznie, "
        f"najwyżej {MAX_RANGE_DAYS} dni.",
        _params({"start_date": _DATE, "end_date": _DATE}, ("start_date", "end_date")),
    ),
    ToolSpec(
        "list_tasks",
        "Lista zadań z id; opcjonalnie tylko o podanym statusie.",
        _params(_pick(_TASK_FIELDS, ("status",))),
    ),
    ToolSpec(
        "propose_create_task",
        "Proponuje nowe zadanie. Zmiana czeka na zatwierdzenie przez użytkownika.",
        _params(
            _pick(
                _TASK_FIELDS,
                (
                    "title",
                    "estimated_minutes",
                    "deadline",
                    "priority",
                    "description",
                    "scheduled_start",
                    "scheduled_end",
                ),
            ),
            ("title", "estimated_minutes"),
        ),
    ),
    ToolSpec(
        "propose_update_task",
        "Proponuje zmianę zadania — podaj tylko zmieniane pola. Także zaplanowanie "
        "lub przesunięcie (scheduled_start i scheduled_end) i oznaczenie jako "
        "zrobione (status done). Czeka na zatwierdzenie przez użytkownika.",
        _params({**_TASK_ID, **_TASK_FIELDS}, ("task_id",)),
    ),
    ToolSpec(
        "propose_delete_task",
        "Proponuje usunięcie zadania. Czeka na zatwierdzenie przez użytkownika.",
        _params(_TASK_ID, ("task_id",)),
    ),
    ToolSpec(
        "propose_create_event",
        "Proponuje nowe wydarzenie. Czeka na zatwierdzenie przez użytkownika.",
        _params(
            _pick(
                _EVENT_FIELDS,
                ("title", "start", "end", "kind", "location", "description"),
            ),
            ("title", "start", "end"),
        ),
    ),
    ToolSpec(
        "propose_update_event",
        "Proponuje zmianę lub przesunięcie wydarzenia — podaj tylko zmieniane pola. "
        "Dla terminu zajęć dotyczy tylko tego jednego terminu. Czeka na "
        "zatwierdzenie przez użytkownika.",
        _params({**_EVENT_ID, **_EVENT_FIELDS}, ("event_id",)),
    ),
    ToolSpec(
        "propose_delete_event",
        "Proponuje usunięcie wydarzenia; dla terminu zajęć oznacza odwołanie tego "
        "terminu. Czeka na zatwierdzenie przez użytkownika.",
        _params(_EVENT_ID, ("event_id",)),
    ),
    ToolSpec(
        "propose_day_plan",
        "Układa plan dnia: niezaplanowane zadania w wolnych oknach między zajęciami "
        "i wydarzeniami, w godzinach nauki użytkownika. Tworzy jedną kartę planu do "
        "zatwierdzenia. Bez daty — dziś.",
        _params({"date": _DATE}),
    ),
    ToolSpec(
        "propose_catch_up",
        "Przenosi niewykonane zadania, których blok w kalendarzu już minął, na "
        "najbliższe wolne okna (do 7 dni). Tworzy jedną kartę do zatwierdzenia.",
        _params({}),
    ),
]

_PLAN_TOOLS = {"propose_day_plan", "propose_catch_up"}

_PROPOSAL_KINDS = {
    spec.name: spec.name.removeprefix("propose_")
    for spec in TOOLS
    if spec.name.startswith("propose_") and spec.name not in _PLAN_TOOLS
}


def _task_data(task: Task) -> dict:
    return TaskRead.model_validate(task).model_dump(mode="json")


def _event_data(event: Event) -> dict:
    return EventRead.model_validate(event).model_dump(
        mode="json", exclude={"occurrence_date", "is_detached"}
    )


def _list_tasks(db: Session, args: dict) -> dict:
    status = args.get("status")
    if status not in (None, "todo", "done"):
        return {"error": "status musi mieć wartość todo albo done"}
    return {"tasks": [_task_data(t) for t in plan_changes.list_tasks(db, status)]}


def _list_events(db: Session, args: dict) -> dict:
    try:
        start = date.fromisoformat(args["start_date"])
        end = date.fromisoformat(args["end_date"])
    except (KeyError, TypeError, ValueError):
        return {"error": "Podaj start_date i end_date w formacie YYYY-MM-DD"}
    if end < start:
        return {"error": "end_date nie może być wcześniej niż start_date"}
    if (end - start).days >= MAX_RANGE_DAYS:
        return {"error": f"Zakres może obejmować najwyżej {MAX_RANGE_DAYS} dni"}
    try:
        events = plan_changes.list_events(db, start, end)
    except OverflowError:
        return {"error": "Data poza obsługiwanym zakresem"}
    return {"events": [_event_data(e) for e in events]}


_READ_TOOLS: dict[str, Callable[[Session, dict], dict]] = {
    "list_tasks": _list_tasks,
    "list_events": _list_events,
}


def _plan(db: Session, call: ToolCall, now: datetime) -> dict:
    """Plan z algorytmu dla narzędzi planowania; błąd -> wyjątek z komunikatem."""
    args = call.args if isinstance(call.args, dict) else {}
    if call.name == "propose_catch_up":
        return planning.build_catch_up_plan(db, now)
    raw = args.get("date")
    try:
        day = date.fromisoformat(raw) if raw else now.date()
    except (TypeError, ValueError) as e:
        raise ProposalError("Podaj datę w formacie YYYY-MM-DD") from e
    return planning.build_day_plan(db, day, now)


def _execute(
    db: Session,
    call: ToolCall,
    conversation_id: int,
    message_id: int,
    now: datetime,
) -> tuple[dict, Proposal | None]:
    """Wykonuje wywołanie narzędzia; zwraca wynik dla modelu i ewentualną propozycję."""
    reader = _READ_TOOLS.get(call.name)
    if reader is not None:
        args = call.args if isinstance(call.args, dict) else {}
        return reader(db, args), None
    try:
        if call.name in _PLAN_TOOLS:
            try:
                payload = _plan(db, call, now)
            except (planning.NothingToPlan, planning.PastDay) as e:
                db.commit()  # domyślne preferencje mogły zostać utworzone
                return {"error": str(e)}, None
            proposal = planning.create_plan_proposal(
                db,
                payload,
                conversation_id=conversation_id,
                message_id=message_id,
            )
        else:
            kind = _PROPOSAL_KINDS.get(call.name)
            if kind is None:
                return {"error": f"Nieznane narzędzie: {call.name}"}, None
            proposal = create_proposal(
                db,
                conversation_id=conversation_id,
                message_id=message_id,
                kind=kind,
                args=call.args,
            )
    except ProposalError as e:
        return {"error": str(e)}, None
    result = {
        "proposal_id": proposal.id,
        "summary": proposal.summary,
        "status": "pending",
        "note": "Propozycja czeka na zatwierdzenie przez użytkownika; "
        "plan jeszcze się nie zmienił.",
    }
    return result, proposal


# --- kontekst ---------------------------------------------------------------


def _moment(value: datetime) -> str:
    return f"{_SHORT_DAYS[value.weekday()]} {value:%Y-%m-%d %H:%M}"


def _span(start: datetime, end: datetime) -> str:
    if start.date() == end.date():
        return f"{_moment(start)}–{end:%H:%M}"
    return f"{_moment(start)} – {_moment(end)}"


def _days(monday: date) -> str:
    return ", ".join(
        f"{_SHORT_DAYS[i]} {(monday + timedelta(days=i)).isoformat()}" for i in range(7)
    )


def _week_label(db: Session, monday: date) -> str:
    label = db.scalars(
        select(SemesterWeek.label)
        .where(SemesterWeek.week_start == monday)
        .order_by(SemesterWeek.id)
    ).first()
    return _WEEK_LABELS.get(label, "poza semestrem (bez etykiety A/B)")


def _event_line(event: Event) -> str:
    details = [_span(event.start, event.end), _EVENT_KINDS.get(event.kind, "inne")]
    if event.series_id is not None:
        details.append("termin z planu zajęć")
    if event.location:
        details.append(f"miejsce: {event.location}")
    return f"- id {event.id}: {event.title} — {', '.join(details)}"


def _task_line(task: Task) -> str:
    details = []
    if task.scheduled_start is not None and task.scheduled_end is not None:
        details.append(_span(task.scheduled_start, task.scheduled_end))
    details.append(f"szacowany czas {task.estimated_minutes} min")
    details.append(f"priorytet {_PRIORITIES.get(task.priority, task.priority)}")
    if task.deadline is not None:
        details.append(f"termin {_moment(task.deadline)}")
    else:
        details.append("bez terminu")
    return f"- id {task.id}: {task.title} — {', '.join(details)}"


def _section(title: str, lines: list[str]) -> list[str]:
    return ["", title, *(lines or ["- brak"])]


def _weekday_date(day: date) -> str:
    return f"{WEEKDAYS[day.weekday()]}, {day.isoformat()}"


def build_context(db: Session, now: datetime) -> str:
    """Stan planu dla modelu: data, etykieta tygodnia, wydarzenia i zadania z id."""
    today = now.date()
    monday = monday_of(today)
    sunday = monday + timedelta(days=6)
    week_start = datetime.combine(monday, time.min)
    week_end = week_start + timedelta(days=7)

    events = plan_changes.list_events(db, monday, sunday)
    scheduled = db.scalars(
        select(Task)
        .where(
            Task.status == "todo",
            Task.scheduled_start < week_end,
            Task.scheduled_end > week_start,
        )
        .order_by(Task.scheduled_start, Task.id)
    ).all()
    unscheduled = db.scalars(
        select(Task)
        .where(Task.status == "todo", Task.scheduled_start.is_(None))
        .order_by(Task.deadline.is_(None), Task.deadline, Task.id)
    ).all()

    lines = [
        "Kontekst (stan planu w chwili tej wiadomości):",
        f"Dzisiaj: {_weekday_date(today)}, " f"godzina {now:%H:%M}.",
        f"Wczoraj: {_weekday_date(today - timedelta(days=1))}. "
        f"Jutro: {_weekday_date(today + timedelta(days=1))}.",
        f"Bieżący tydzień: {monday.isoformat()} – {sunday.isoformat()}, "
        f"{_week_label(db, monday)}.",
        f"Dni tego tygodnia: {_days(monday)}.",
        f"Dni następnego tygodnia: {_days(monday + timedelta(days=7))}.",
        *_section(
            "Wydarzenia w tym tygodniu (bez odwołanych):",
            [_event_line(e) for e in events],
        ),
        *_section(
            "Zadania do zrobienia zaplanowane w tym tygodniu:",
            [_task_line(t) for t in scheduled],
        ),
        *_section(
            "Zadania do zrobienia niezaplanowane:",
            [_task_line(t) for t in unscheduled],
        ),
    ]
    return "\n".join(lines)


# --- rozmowa ----------------------------------------------------------------


def _add(db: Session, row):
    db.add(row)
    db.commit()
    return row


def current_conversation(db: Session) -> Conversation:
    """Bieżąca rozmowa = ostatnio utworzona; gdy brak, tworzy pierwszą."""
    conversation = db.scalars(
        select(Conversation).order_by(Conversation.id.desc())
    ).first()
    return conversation if conversation is not None else _add(db, Conversation())


def _history(db: Session, conversation_id: int) -> list[dict]:
    """Ostatnie `MAX_HISTORY` wiadomości z dopiskami wyników propozycji."""
    rows = db.scalars(
        select(ChatMessage)
        .where(ChatMessage.conversation_id == conversation_id)
        .order_by(ChatMessage.id.desc())
        .limit(MAX_HISTORY)
    ).all()
    rows = list(reversed(rows))
    notes: dict[int, list[str]] = {}
    proposals = db.scalars(
        select(Proposal)
        .where(Proposal.message_id.in_([row.id for row in rows]))
        .order_by(Proposal.id)
    ).all()
    for proposal in proposals:
        outcome = _OUTCOMES.get(proposal.status, proposal.status)
        notes.setdefault(proposal.message_id, []).append(
            f"[propozycja: {proposal.summary} — {outcome}]"
        )
    history = []
    for row in rows:
        lines = [row.content] if row.content else []
        lines += notes.get(row.id, [])
        if lines:
            history.append({"role": row.role, "text": "\n".join(lines)})
    return history


class _Reply:
    """Tekst odpowiedzi widoczny dla użytkownika, sklejany ze wszystkich obrotów."""

    def __init__(self):
        self.parts: list[str] = []

    def add(self, text: str, first_in_round: bool) -> str:
        """Dopisuje fragment; pierwszy fragment kolejnego obrotu od nowego akapitu."""
        if first_in_round and self.parts:
            text = f"\n\n{text}"
        self.parts.append(text)
        return text

    @property
    def text(self) -> str:
        return "".join(self.parts)


def _round(
    model: ChatModel, system: str, messages: list[dict], reply: _Reply
) -> Generator[dict, None, list[ToolCall]]:
    """Jeden obrót modelu; dopisuje odpowiedź do `messages`, zwraca wywołania."""
    texts: list[str] = []
    calls: list[ToolCall] = []
    for item in model.stream(system=system, messages=messages, tools=TOOLS):
        if isinstance(item, ToolCall):
            calls.append(item)
        elif isinstance(item, TextDelta) and item.text:
            yield {"type": "text", "text": reply.add(item.text, not texts)}
            texts.append(item.text)
    message: dict = {"role": "assistant"}
    if texts:
        message["text"] = "".join(texts)
    if calls:
        message["tool_calls"] = calls
    if len(message) > 1:
        messages.append(message)
    return calls


def _turn(
    db: Session,
    model: ChatModel,
    system: str,
    messages: list[dict],
    reply: _Reply,
    conversation_id: int,
    message_id: int,
    now: datetime,
) -> Iterator[dict]:
    proposed = False
    for _ in range(MAX_ROUNDS):
        calls = yield from _round(model, system, messages, reply)
        if not calls:
            # Sama propozycja bez tekstu jest pełną odpowiedzią.
            if not reply.text.strip() and not proposed:
                yield {"type": "text", "text": reply.add(EMPTY_REPLY_TEXT, False)}
            return
        for call in calls:
            result, proposal = _execute(db, call, conversation_id, message_id, now)
            messages.append(
                {"role": "tool", "id": call.id, "name": call.name, "result": result}
            )
            if proposal is not None:
                proposed = True
                yield {
                    "type": "proposal",
                    "proposal": ProposalRead.model_validate(proposal),
                }
    yield {"type": "text", "text": reply.add(LOOP_LIMIT_TEXT, True)}


def run_turn(
    db: Session, model: ChatModel, user_text: str, now: datetime
) -> Iterator[dict]:
    """Jedna wiadomość użytkownika i odpowiedź asystenta jako strumień zdarzeń.

    Zdarzenia: `{"type": "text", "text"}`, `{"type": "proposal", "proposal":
    ProposalRead}`, a na końcu dokładnie jedno z `{"type": "done", "message_id"}`
    albo `{"type": "error", "message"}` (komunikat po polsku).

    Wiadomość użytkownika jest zapisywana na starcie. Wiadomość asystenta powstaje
    przed pierwszym wywołaniem modelu (pusta), bo propozycje wskazują ją przez
    `message_id`; jej treść jest zapisywana na końcu — także przy błędzie, wtedy
    z dopiskiem o przerwaniu.
    """
    conversation = current_conversation(db)
    _add(
        db, ChatMessage(conversation_id=conversation.id, role="user", content=user_text)
    )
    messages = _history(db, conversation.id)
    assistant_message = _add(
        db, ChatMessage(conversation_id=conversation.id, role="assistant", content="")
    )
    system = f"{SYSTEM_RULES}\n\n{build_context(db, now)}"
    reply = _Reply()
    try:
        yield from _turn(
            db,
            model,
            system,
            messages,
            reply,
            conversation.id,
            assistant_message.id,
            now,
        )
    except ModelError as e:
        error = str(e)
    except Exception:
        logger.exception("Tura asystenta przerwana nieoczekiwanym błędem")
        db.rollback()
        error = str(ModelUnavailable())
    else:
        assistant_message.content = reply.text
        db.commit()
        yield {"type": "done", "message_id": assistant_message.id}
        return
    text = reply.text
    assistant_message.content = (
        f"{text}{INTERRUPTED_SUFFIX}" if text else INTERRUPTED_SUFFIX.strip()
    )
    db.commit()
    yield {"type": "error", "message": error}
