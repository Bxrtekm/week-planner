# Część 1: planer bez AI — plan implementacji

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Student prowadzi plan ręcznie: wpisuje semestr z tygodniami A/B, wyjątkami i zajęciami cyklicznymi, dodaje wydarzenia i zadania oraz ogląda je w widoku dnia, tygodnia i na liście zadań.

**Architecture:** Backend FastAPI + SQLAlchemy 2 + Alembic (SQLite) z migracjami uruchamianymi przy starcie. Terminy zajęć liczy jedna czysta funkcja (`services/timetable.py`), a usługa regeneracji zapisuje je jako zwykłe wydarzenia powiązane z regułą. Frontend React (bez routera) z czystymi funkcjami dat/układu w `src/lib/` testowanymi Vitestem.

**Tech Stack:** Python 3.11, FastAPI, SQLAlchemy 2, Alembic, pytest · React 19, Vite 8, Tailwind 4, lucide-react, Vitest 5, oxlint · npm workspaces · GitHub CLI.

**Spec:** `docs/superpowers/specs/2026-11-18-planer-bez-ai-design.md`

## Global Constraints

- Wszystkie endpointy pod `/api`; frontend woła tylko względne `/api/...` przez `frontend/src/lib/api.js`.
- Jeden lokalny użytkownik: bez kont, JWT, CORS, `user_id`. Jeden bieżący semestr.
- Czasy „naiwne”, lokalne, bez strefy; format API: `YYYY-MM-DD` (daty), `YYYY-MM-DDTHH:MM:SS` (daty z godziną), `HH:MM:SS` (godziny). Tydzień od poniedziałku; dzień tygodnia `0` = poniedziałek … `6` = niedziela.
- Wartości enumów (dokładnie): priorytet `low`/`medium`/`high`; status zadania `todo`/`done`; rodzaj wydarzenia `class`/`exam`/`meeting`/`work`/`other`; forma zajęć `lecture`/`exercises`/`lab`/`seminar`/`other`; etykieta tygodnia `A`/`B`/`off`; tygodnie zajęć `A`/`B`/`AB`; wyjątek `day_off`/`swap`.
- Etykiety w UI: zajęcia, egzamin, spotkanie, praca, inne; wykład, ćwiczenia, laboratorium, seminarium, inne; niski, średni, wysoki.
- black + flake8 (88 znaków), oxlint, npm, LF. Teksty w UI, commity, issues i PR-y po polsku; identyfikatory po angielsku.
- **Bez odwołań do zewnętrznych repozytoriów i innych projektów** w kodzie, komentarzach, dokumentach, commitach, issues i PR-ach.
- Każdy commit kończy się linią `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- Zmiany na `main` tylko przez PR z zielonym CI, squash merge. Push, utworzenie PR-a, merge i zmiany na GitHubie — po zgodzie użytkownika w czacie.
- Narzędzia Pythona wywoływać przez `.venv/Scripts/python -m …` (skróty `.exe` w `.venv` mogą być nieaktualne po przeniesieniu folderu). Katalog roboczy: `D:\.Projekty\5\PE\week-planner`.

## Review Focus

1. **Przesunięcie daty o dzień przez strefę czasową we frontendzie** (`new Date("2026-11-18")` to północ UTC, `toISOString()` wysyła UTC): oczekiwane — daty i godziny wysyłane i pokazywane dokładnie tak, jak wpisano. Test: Task 8, `dates.test.js` (`toLocalDateTimeString`, `parseLocalDate`).
2. **Częściowy PATCH łamiący reguły między polami** (samo `scheduled_start` w niezaplanowanym zadaniu, sam `end` wcześniejszy niż zapisany `start`): oczekiwane — 422, nic nie zapisane. Test: Task 5 `test_patch_rejects_only_start_on_unscheduled_task`, Task 6 `test_patch_event_end_before_existing_start`.
3. **SQLite domyślnie nie egzekwuje kluczy obcych** (bez `PRAGMA foreign_keys=ON` `ON DELETE CASCADE` milczy): oczekiwane — usunięcie zajęć cyklicznych usuwa ich terminy. Test: Task 2 `test_foreign_keys_enabled`, Task 4 `test_deleting_series_removes_all_its_events`.
4. **Tydzień ze zmianą czasu** (25.10.2026): oczekiwane — siatka tygodnia ma 7 kolejnych dni bez przeskoków i duplikatów. Test: Task 8 `addDays`/`startOfWeek` w `dates.test.js`.
5. **Pierwsze uruchomienie: pusta baza, brak semestru**: oczekiwane — główny ekran działa (kafelki 0 / 0 / „—”, powitanie bez „(tydzień …)”), sekcje 2–4 planu zajęć nieaktywne. Test: Task 9 `weekStats` dla pustych danych + ręczna weryfikacja; Task 7 `test_get_semester_returns_null_when_missing`.

## Gałęzie i PR-y

- **PR A — „Model danych i API planera”** (Taski 2–7), gałąź `feature/model-i-api` (zmień nazwę obecnej `feature/planer-bez-ai`, która ma już commit ze specyfikacją; commit planu też tam trafia). Zamyka #1, #2, #3.
- **PR B — „Główny ekran planera”** (Taski 8–10), gałąź `feature/glowny-ekran` od `feature/model-i-api`. Zamyka #4, #5, #6, #7.
- **PR C — „Ekran planu zajęć”** (Task 11), gałąź `feature/plan-zajec` od `feature/glowny-ekran`. Zamyka issue „Plan zajęć” z Tasku 1.
- Po squash merge poprzedniego PR-a: `git rebase --onto origin/main <poprzednia-gałąź> <bieżąca-gałąź>` przed otwarciem kolejnego PR-a.

---

### Task 1: Porządek na GitHubie

**Files:** brak zmian w repo (SCOPE.md i README zmienia Task 11).

**Interfaces:**
- Produces: numer nowego issue „Plan zajęć” (prawdopodobnie #31; sprawdzić) — używany w `Closes #N` w PR C.

- [ ] **Step 1: Utwórz issue „Plan zajęć: semestr, tygodnie A/B, wyjątki, zajęcia cykliczne”**

`gh issue create -R Bxrtekm/week-planner` z etykietami `backend`, `frontend`, milestone „Tydzień 2: rdzeń planera”. Treść w formacie istniejących issues (`## Opis`, `## Kryteria akceptacji`): opis z sekcji 1 specyfikacji; kryteria: model danych i API semestru/tygodni/wyjątków/zajęć cyklicznych; generowanie terminów dla całego semestru z poszanowaniem tygodni A/B, dni wolnych i zamian; ręczne poprawki pojedynczych terminów przetrwają regenerację, dopóki termin wynika z planu; ekran „Plan zajęć” na jednej stronie.

- [ ] **Step 2: Zaktualizuj #23**

Tytuł: „Odczyt planu zajęć ze zdjęć”. Opis: odczyt zdjęć planu tygodnia A, planu tygodnia B i kalendarza akademickiego do struktur planu zajęć (semestr, tygodnie A/B, wyjątki, zajęcia cykliczne), z pokazaniem odczytanych danych i zatwierdzeniem przez użytkownika przed zapisem. Milestone „Tydzień 3: asystent AI”; usuń etykietę `opcjonalne`.

- [ ] **Step 3: Sprawdź**

Run: `gh issue view <N> -R Bxrtekm/week-planner --json title,labels,milestone` i to samo dla 23.
Expected: wartości jak wyżej; w treściach brak odwołań do zewnętrznych repozytoriów.

---

### Task 2: Baza danych, modele i migracje

**Files:**
- Modify: `backend/requirements.in` (+ `sqlalchemy`, `alembic` w sekcji runtime), `backend/requirements.txt` (pip-compile), `backend/app/config.py`, `backend/app/main.py`
- Create: `backend/app/database.py`, `backend/app/models.py`, `backend/alembic.ini`, `backend/alembic/env.py`, `backend/alembic/script.py.mako`, `backend/alembic/versions/0001_initial_schema.py`
- Test: `backend/tests/conftest.py`, `backend/tests/test_migrations.py`

**Interfaces:**
- Produces:
  - `app.config.DATA_DIR: Path` (env `DATA_DIR`, domyślnie katalog `backend/`), `app.config.DATABASE_URL: str` (env `DATABASE_URL`, domyślnie `sqlite:///<DATA_DIR>/week_planner.db`)
  - `app.database.Base` (DeclarativeBase), `app.database.SessionLocal: sessionmaker | None`, `app.database.init_db(url: str) -> None` (tworzy katalog pliku bazy, `alembic upgrade head` na `url`, włącza `PRAGMA foreign_keys=ON` dla każdego połączenia, ustawia `SessionLocal`), `app.database.get_db() -> Iterator[Session]` (zależność FastAPI)
  - modele w `app.models`: `Task`, `Event`, `Semester`, `SemesterWeek`, `CalendarException`, `ClassSeries` — tabele i pola dokładnie jak w sekcji 5 specyfikacji (`events.series_id` FK `ON DELETE CASCADE`; `semester_weeks` unikalne `(semester_id, week_start)`; `calendar_exceptions` unikalne `(semester_id, date)`; bool-e `is_detached`/`is_cancelled` domyślnie `False`)
  - fixtures w `conftest.py`: `db_url(tmp_path) -> str`, `client(db_url) -> TestClient` (wywołuje `init_db(db_url)`, po teście ustawia `database.SessionLocal = None`), `db(client) -> Session`
- `app.main`: lifespan — `if database.SessionLocal is None: database.init_db(config.DATABASE_URL)`.

- [ ] **Step 1: Zależności**

Dopisz `sqlalchemy` i `alembic` do sekcji runtime `requirements.in`, potem w `backend/`:
`.venv/Scripts/python -m piptools compile requirements.in && .venv/Scripts/python -m pip install -r requirements.txt`
Expected: oba pakiety przypięte w `requirements.txt`, instalacja bez błędów.

- [ ] **Step 2: Napisz testy migracji**

`tests/test_migrations.py`:

```python
from sqlalchemy import create_engine, inspect, text

from app import database


def test_migrations_create_all_tables(db_url):
    database.init_db(db_url)
    tables = set(inspect(create_engine(db_url)).get_table_names())
    assert tables == {
        "alembic_version", "tasks", "events", "semesters",
        "semester_weeks", "calendar_exceptions", "class_series",
    }


def test_foreign_keys_enabled(db):
    assert db.execute(text("PRAGMA foreign_keys")).scalar() == 1
```

- [ ] **Step 3: Uruchom — FAIL**

Run: `.venv/Scripts/python -m pytest tests/test_migrations.py -v` (w `backend/`)
Expected: FAIL (`ImportError`/brak `init_db`, brak fixture'ów).

- [ ] **Step 4: Zaimplementuj config, database, models, Alembic, lifespan, conftest**

- `alembic/env.py`: `target_metadata = Base.metadata` (import `app.models`), URL z `config.get_main_option("sqlalchemy.url")`, `render_as_batch=True`; **bez** `fileConfig` (nie nadpisuje logów uvicorn). `init_db` buduje `alembic.config.Config` ze ścieżki `backend/alembic.ini` liczonej od `__file__` i ustawia `sqlalchemy.url`.
- Migracja `0001_initial_schema.py` tworzy wszystkie sześć tabel (napisana ręcznie albo `alembic revision --autogenerate` i przejrzana).
- `create_engine(url, connect_args={"check_same_thread": False})` + listener `connect` wykonujący `PRAGMA foreign_keys=ON`.

- [ ] **Step 5: Uruchom — PASS, cały zestaw**

Run: `.venv/Scripts/python -m pytest -q && .venv/Scripts/python -m black --check app tests && .venv/Scripts/python -m flake8 app tests`
Expected: wszystkie testy przechodzą (w tym istniejące `test_health`, `test_config`), black i flake8 czyste.

- [ ] **Step 6: Start backendu tworzy bazę**

Run: `rm -f week_planner.db; .venv/Scripts/python -c "from fastapi.testclient import TestClient; from app.main import app; c=TestClient(app); c.__enter__(); print(c.get('/api/health').json()); c.__exit__(None,None,None)" && ls week_planner.db`
Expected: `{'status': 'ok', 'app': 'week-planner'}` i plik `week_planner.db` istnieje (ignorowany przez git: `git status --short` go nie pokazuje).

- [ ] **Step 7: Commit**

```bash
git add backend && git commit -m "Dodaj bazę danych SQLite z modelami i migracjami" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 3: Generowanie terminów zajęć (czysta funkcja)

**Files:**
- Create: `backend/app/services/__init__.py`, `backend/app/services/timetable.py`
- Test: `backend/tests/test_timetable.py`

**Interfaces:**
- Produces (w `app.services.timetable`):
  - `@dataclass(frozen=True) class SeriesSpec: id: int; weekday: int; start_time: time; end_time: time; weeks: str`
  - `@dataclass(frozen=True) class ExceptionSpec: date: date; kind: str; swap_weekday: int | None = None; swap_week_label: str | None = None`
  - `@dataclass(frozen=True) class Occurrence: series_id: int; occurrence_date: date; start: datetime; end: datetime`
  - `monday_of(d: date) -> date`
  - `default_week_labels(start_date: date, end_date: date, existing: dict[date, str]) -> dict[date, str]` — klucze: poniedziałki tygodni zawierających choć jeden dzień semestru; istniejące etykiety zachowane; nowe tygodnie na przemian od poprzedniego tygodnia nie-`off` (pierwszy = `A`); tygodnie spoza zakresu pominięte.
  - `generate_occurrences(start_date: date, end_date: date, week_labels: dict[date, str], exceptions: list[ExceptionSpec], series: list[SeriesSpec]) -> list[Occurrence]` — algorytm z sekcji 6 specyfikacji; tydzień bez etykiety w `week_labels` traktowany jak `off`; wynik posortowany po `(occurrence_date, start, series_id)`.

- [ ] **Step 1: Napisz testy**

Wspólne dane: `S = lambda id, wd, weeks: SeriesSpec(id, wd, time(10), time(11, 30), weeks)`; tygodnie `{date(2026,11,2): "A", date(2026,11,9): "B"}`, zakres 2026-11-02 … 2026-11-15. Funkcja pomocnicza w teście `dates(occ)` zwraca listę `(series_id, occurrence_date)`.

| Test | Wejście | Asercja |
|---|---|---|
| `test_monday_of` | `date(2026,10,1)` | `== date(2026,9,28)` |
| `test_series_in_week_a_only_appears_in_a_weeks` | `S(1, 0, "A")` | `[(1, date(2026,11,2))]` |
| `test_series_ab_appears_every_week` | `S(1, 0, "AB")` | `[(1, 2026-11-02), (1, 2026-11-09)]` |
| `test_off_week_has_no_classes` | tydzień 2026-11-09 = `off`, `S(1, 0, "AB")` | `[(1, 2026-11-02)]` |
| `test_day_off_removes_classes` | `ExceptionSpec(date(2026,11,11), "day_off")`, `S(1, 2, "AB")` | `[(1, 2026-11-04)]` |
| `test_swap_uses_other_weekday_and_label` | `ExceptionSpec(date(2026,11,4), "swap", 4, "B")`, `S(1, 4, "B")`, `S(2, 2, "A")` | `(1, 2026-11-04)` i `(1, 2026-11-13)` w wyniku; brak `(2, 2026-11-04)` |
| `test_semester_starting_midweek` | zakres 2026-10-01 … 2026-10-11, tygodnie `{2026-09-28: "A", 2026-10-05: "B"}`, `S(1,0,"AB")`, `S(2,3,"AB")` | `[(2, 2026-10-01), (1, 2026-10-05), (2, 2026-10-08)]` |
| `test_occurrence_times_combine_date_and_rule` | `S(1, 0, "A")` | `start == datetime(2026,11,2,10,0)`, `end == datetime(2026,11,2,11,30)` |
| `test_default_labels_alternate_from_a` | 2026-10-01 … 2026-10-25, `{}` | `{9-28: A, 10-05: B, 10-12: A, 10-19: B}` |
| `test_default_labels_keep_existing_and_continue_after_off` | ten sam zakres, `{9-28: "A", 10-05: "off"}` | `{9-28: A, 10-05: off, 10-12: B, 10-19: A}` |
| `test_default_labels_drop_weeks_outside_range` | ten sam zakres, `{10-26: "A"}` | `date(2026,10,26) not in wynik` |

- [ ] **Step 2: Uruchom — FAIL**

Run: `.venv/Scripts/python -m pytest tests/test_timetable.py -v`
Expected: FAIL (`ModuleNotFoundError: app.services.timetable`).

- [ ] **Step 3: Zaimplementuj `app/services/timetable.py`** (sygnatury z Interfaces; bez dostępu do bazy).

- [ ] **Step 4: Uruchom — PASS** (cały zestaw + black + flake8 jak w Task 2 Step 5).

- [ ] **Step 5: Commit** — „Dodaj generowanie terminów zajęć z planu semestru”.

---

### Task 4: Regeneracja terminów w bazie

**Files:**
- Create: `backend/app/services/regeneration.py`
- Modify: `backend/tests/conftest.py` (fixture `class_occurrence`)
- Test: `backend/tests/test_regeneration.py`

**Interfaces:**
- Consumes: `generate_occurrences`, `default_week_labels`, `SeriesSpec`, `ExceptionSpec` (Task 3); modele (Task 2).
- Produces (w `app.services.regeneration`):
  - `FORM_LABELS = {"lecture": "wykład", "exercises": "ćwiczenia", "lab": "laboratorium", "seminar": "seminarium", "other": "inne"}`
  - `sync_week_labels(db: Session, semester: Semester) -> None` — dopasowuje wiersze `SemesterWeek` do `default_week_labels` (wstawia nowe, usuwa spoza zakresu, zachowuje istniejące).
  - `regenerate_occurrences(db: Session) -> int` — reguły z sekcji 6 specyfikacji (cały semestr; zachowuje `is_detached`/`is_cancelled` pasujące do reguł, usuwa niepasujące); wygenerowane wydarzenie: `kind="class"`, `title=f"{subject} ({FORM_LABELS[form]})"`, `location=room`, `description=lecturer`, `series_id`, `occurrence_date`; commit; zwraca liczbę wydarzeń z `series_id` i `is_cancelled=False`. Bez semestru zwraca `0`.
  - fixture `class_occurrence(db)`: semestr 2026-10-01 … 2026-10-11, zajęcia `Algebra`/`lecture`, czwartek (3) 10:00–11:30, `AB`, sala `204`, prowadzący `dr Nowak`; wywołuje `sync_week_labels` i `regenerate_occurrences`; zwraca `(semester, series)`.

- [ ] **Step 1: Napisz testy**

| Test | Scenariusz | Asercja |
|---|---|---|
| `test_regenerate_creates_events_for_whole_semester` | `class_occurrence` | 2 wydarzenia: 2026-10-01 i 2026-10-08 10:00–11:30, `title == "Algebra (wykład)"`, `location == "204"`, `description == "dr Nowak"`, `kind == "class"`; funkcja zwróciła `2` |
| `test_regenerate_keeps_detached_occurrence_that_still_matches` | termin 10-01: `location="Aula"`, `is_detached=True`; reguła: `room="305"`; regeneracja | 10-01 ma `"Aula"`, 10-08 ma `"305"`; nadal 2 wydarzenia |
| `test_regenerate_keeps_cancelled_occurrence` | termin 10-08 `is_cancelled=True`; regeneracja | zwraca `1`; dla 10-08 istnieje dokładnie jedno wydarzenie i jest `is_cancelled` |
| `test_regenerate_removes_detached_when_rule_no_longer_produces_it` | 10-01 `is_detached`; reguła `weekday=4`; regeneracja | brak wydarzeń z `occurrence_date` 10-01; są 10-02 i 10-09 |
| `test_regenerate_removes_detached_when_day_becomes_day_off` | 10-08 `is_detached`; dodaj `CalendarException(date=10-08, kind="day_off")`; regeneracja | brak wydarzeń z 10-08 |
| `test_deleting_series_removes_all_its_events` | `db.delete(series); db.commit()` | `db.query(Event).count() == 0` |
| `test_sync_week_labels_preserves_existing_labels` | tydzień 2026-10-05 → `"off"`; zmień `end_date` na 2026-10-25; `sync_week_labels` | etykiety: 9-28 A, 10-05 off, 10-12 B, 10-19 A |
| `test_regenerate_without_semester_returns_zero` | pusta baza | `regenerate_occurrences(db) == 0` |

- [ ] **Step 2: Uruchom — FAIL** (`ModuleNotFoundError`).
- [ ] **Step 3: Zaimplementuj `app/services/regeneration.py`.**
- [ ] **Step 4: Uruchom — PASS** (cały zestaw + black + flake8).
- [ ] **Step 5: Commit** — „Dodaj regenerację terminów zajęć z zachowaniem ręcznych poprawek”.

---

### Task 5: API zadań (#2)

**Files:**
- Create: `backend/app/schemas/__init__.py`, `backend/app/schemas/tasks.py`, `backend/app/routers/tasks.py`
- Modify: `backend/app/main.py` (router pod `/api`)
- Test: `backend/tests/test_tasks_api.py`

**Interfaces:**
- Produces: `TaskCreate`, `TaskUpdate` (wszystkie pola opcjonalne), `TaskRead` (Pydantic, pola z tabeli `tasks`); endpointy `GET /api/tasks?status=`, `POST /api/tasks` (201), `PATCH /api/tasks/{id}` (200), `DELETE /api/tasks/{id}` (204), 404 dla nieistniejących. Walidacja: tytuł niepusty po `strip()`, `estimated_minutes > 0`, enumy, `scheduled_*` oba albo żadne, koniec po początku.
- Reguła PATCH (dla wszystkich zasobów w Taskach 5–7): scal zapisane wartości z przesłanymi (`exclude_unset`), zwaliduj wynik schematem *Create*; błąd → `RequestValidationError(e.errors())` (422), nic nie zapisane.

- [ ] **Step 1: Napisz testy** (fixture `client`)

```python
def test_create_task_with_defaults(client):
    r = client.post("/api/tasks", json={"title": "Sprawozdanie", "estimated_minutes": 90})
    assert r.status_code == 201
    body = r.json()
    assert body["priority"] == "medium" and body["status"] == "todo"
    assert body["scheduled_start"] is None and body["deadline"] is None
```

Dalej (każdy z asercją kodu statusu, a dla sukcesów — pól):
`test_create_task_rejects_blank_title` (`"   "` → 422), `test_create_task_rejects_non_positive_estimate` (`0` → 422), `test_create_task_requires_both_schedule_fields` (tylko `scheduled_start` → 422), `test_create_task_rejects_schedule_end_before_start` (→ 422), `test_list_tasks_filters_by_status` (dwa zadania, jedno `done`; `?status=todo` zwraca jedno), `test_patch_task_partial_update` (`{"status": "done"}` → reszta pól bez zmian), `test_patch_rejects_only_start_on_unscheduled_task` (→ 422, `GET` pokazuje `scheduled_start is None`), `test_patch_can_unschedule_with_both_null` (oba `None` → 200), `test_delete_task` (204, potem nie ma go na liście), `test_missing_task_returns_404` (PATCH i DELETE id 999 → 404).

- [ ] **Step 2: Uruchom — FAIL** (404 na `/api/tasks`).
- [ ] **Step 3: Zaimplementuj schematy i router.**
- [ ] **Step 4: Uruchom — PASS** (cały zestaw + black + flake8).
- [ ] **Step 5: Commit** — „Dodaj API zadań” (treść: `Część #2`).

---

### Task 6: API wydarzeń (#3)

**Files:**
- Create: `backend/app/schemas/events.py`, `backend/app/routers/events.py`
- Modify: `backend/app/main.py`
- Test: `backend/tests/test_events_api.py`

**Interfaces:**
- Consumes: fixture `class_occurrence` (Task 4), reguła PATCH (Task 5).
- Produces: `EventCreate` (`title`, `description`, `location`, `start`, `end`, `kind`), `EventUpdate`, `EventRead` (+ `id`, `series_id`, `occurrence_date`, `is_detached`); `GET /api/events?start=YYYY-MM-DD&end=YYYY-MM-DD` — wydarzenia nakładające się na dni `[start 00:00, end+1 dzień 00:00)`, bez `is_cancelled`, posortowane po `start`; `POST` (201), `PATCH /{id}` (z `series_id` → `is_detached=True`), `DELETE /{id}` (z `series_id` → `is_cancelled=True`, inaczej usunięcie; zawsze 204).

- [ ] **Step 1: Napisz testy**

`test_create_and_list_event_in_range` (egzamin 2026-11-18 10:00–11:30; zakres 2026-11-16…2026-11-22 zawiera, 2026-11-23…2026-11-29 nie), `test_event_end_must_be_after_start` (422), `test_invalid_kind_rejected` (`"party"` → 422), `test_patch_event_end_before_existing_start` (wydarzenie 10:00–11:30; PATCH `{"end": "…T09:00:00"}` → 422), `test_patch_series_occurrence_marks_detached` (`class_occurrence`; PATCH `location` → `is_detached is True`), `test_delete_series_occurrence_cancels_instead_of_deleting` (204; brak w `GET`; w bazie `is_cancelled`), `test_delete_plain_event_removes_it` (204; brak wiersza w bazie), `test_missing_event_returns_404`.

- [ ] **Step 2: FAIL → Step 3: implementacja → Step 4: PASS** (cały zestaw + black + flake8).
- [ ] **Step 5: Commit** — „Dodaj API wydarzeń”.

---

### Task 7: API semestru, tygodni, wyjątków i zajęć cyklicznych

**Files:**
- Create: `backend/app/schemas/semester.py`, `backend/app/routers/semester.py`
- Modify: `backend/app/main.py`
- Test: `backend/tests/test_semester_api.py`

**Interfaces:**
- Consumes: `sync_week_labels`, `regenerate_occurrences` (Task 4), reguła PATCH (Task 5).
- Produces:
  - `GET /api/semester` → 200, obiekt albo `null`; `PUT /api/semester` (`name`, `start_date`, `end_date`; koniec ≥ początek) → `{"item": SemesterRead, "occurrences": N}`
  - `GET /api/semester/weeks` → `[{"week_start", "label"}]`; `PATCH /api/semester/weeks/{week_start}` (`{"label"}`) → `{"item", "occurrences"}`; nieznany tydzień → 404
  - `GET/POST /api/semester/exceptions`, `PATCH/DELETE /api/semester/exceptions/{id}`; data spoza semestru → 422; `swap_weekday` i `swap_week_label` wymagane dokładnie dla `swap` → 422; duplikat daty → 409
  - `GET/POST /api/semester/classes`, `PATCH/DELETE /api/semester/classes/{id}`; koniec po początku, enumy → 422
  - mutacje zwracają `{"item": …, "occurrences": N}`, `DELETE` zwraca 200 `{"occurrences": N}`; operacje na tygodniach/wyjątkach/zajęciach bez semestru → 409
  - każda mutacja: `sync_week_labels` (gdy zmienił się semestr) + `regenerate_occurrences`

- [ ] **Step 1: Napisz testy**

`test_get_semester_returns_null_when_missing` (200, `json() is None`), `test_put_semester_creates_weeks` (2026-10-01…2026-10-25 → `occurrences == 0`; tygodnie `[("2026-09-28","A"),("2026-10-05","B"),("2026-10-12","A"),("2026-10-19","B")]`), `test_put_semester_rejects_end_before_start` (422), `test_add_class_series_generates_occurrences` (czwartek 10:00–11:30 `AB` → `occurrences == 4`), `test_patch_week_label_regenerates` (w samym teście: semestr jak wyżej + zajęcia czwartek 10:00–11:30 `AB`; tydzień 2026-10-05 → `off` → `occurrences == 3`), `test_patch_unknown_week_returns_404`, `test_class_series_requires_semester` (409), `test_exception_outside_semester_rejected` (422), `test_swap_exception_requires_swap_fields` (422) i `test_day_off_rejects_swap_fields` (422), `test_duplicate_exception_date_returns_409`, `test_adding_day_off_reduces_occurrences` (w samym teście: semestr + zajęcia czwartek `AB` → 4; dzień wolny 2026-10-15 → 3), `test_delete_class_series_removes_occurrences` (200, `occurrences == 0`, `GET /api/events` w zakresie semestru pusty), `test_patch_class_series_validates_times` (koniec przed początkiem → 422).

- [ ] **Step 2: FAIL → Step 3: implementacja → Step 4: PASS** (cały zestaw + black + flake8).
- [ ] **Step 5: Commit** — „Dodaj API planu zajęć”.
- [ ] **Step 6: PR A (po zgodzie użytkownika)**

`git branch -m feature/planer-bez-ai feature/model-i-api`, push, `gh pr create` (szablon PR; `Closes #1`, `Closes #2`, `Closes #3`; opis bez odwołań do zewnętrznych repozytoriów), CI zielone, merge squash po zgodzie.

---

### Task 8: Fundament frontendu: API, daty, styl, nawigacja, Vitest

**Files:**
- Modify: `frontend/package.json` (devDependency `vitest`, skrypt `"test": "vitest run"`), `package.json` (skrypt `"test": "npm run test -w frontend"`), `.github/workflows/ci.yml` (krok `npm test` po `npm run lint` w jobie `frontend`), `frontend/src/lib/api.js`, `frontend/src/styles.css`, `frontend/src/App.jsx`
- Create: `frontend/src/lib/dates.js`, `frontend/src/lib/dates.test.js`, `frontend/src/components/ui.jsx`, `frontend/src/components/Header.jsx`, `frontend/src/pages/SettingsPage.jsx`
- Modify: `README.md` (sekcja „Testy i lint”: `npm test`), `CLAUDE.md` (polecenie `npm test`)

**Interfaces:**
- Produces:
  - `api.js`: `class ApiError extends Error { status }`; `apiGet(path)`, `apiPost(path, body)`, `apiPut(path, body)`, `apiPatch(path, body)`, `apiDelete(path)` — JSON, `null` dla 204; komunikat błędu z `detail` odpowiedzi (string albo `msg` pierwszego błędu walidacji), w przeciwnym razie `HTTP <status>`.
  - `dates.js`: `parseLocalDate("YYYY-MM-DD") -> Date`, `parseLocalDateTime("YYYY-MM-DDTHH:MM[:SS]") -> Date`, `toLocalDateString(Date) -> "YYYY-MM-DD"`, `toLocalDateTimeString(Date) -> "YYYY-MM-DDTHH:MM:00"`, `addDays(Date, n) -> Date` (kalendarzowo, przez `setDate`), `startOfWeek(Date) -> Date` (poniedziałek 00:00), `weekDays(Date) -> Date[7]`, `isSameDay(a, b)`, `formatTime(Date) -> "08:15"`, `formatWeekRange(Date) -> string`, `formatDayTitle(Date) -> string`, `WEEKDAY_NAMES` (pon … nd, pełne i skrócone).
  - `ui.jsx`: `Button` (`variant`: `primary` gradient / `outline` / `ghost` / `danger`), `Card`, `Modal` (`open`, `title`, `onClose`, `children`), `Field` (etykieta + kontrolka), `ConfirmDialog` (`open`, `title`, `description`, `confirmLabel`, `onConfirm`, `onCancel`, `pending`, `error`).
  - `App.jsx`: stan `screen` ∈ `"plan" | "timetable" | "settings"`; `Header` z logo „Week Planner” i przyciskami „Plan zajęć” / „Ustawienia” (na ekranach innych niż plan: „‹ Wróć do planu”); `SettingsPage`: „Ustawienia pojawią się w kolejnej wersji aplikacji.” Do Tasku 9/11 ekrany `plan`/`timetable` mogą pokazywać tymczasowy tekst.
  - `styles.css`: tokeny Tailwind 4 `@theme`: `--color-primary: #5b4bdb`, `--color-primary-2: #8b5cf6`, `--color-background: #fbfaff`, `--color-foreground: #1e1b3a`, `--color-muted: #6b6889`, `--color-secondary: #f1eefc`, `--color-border: #e7e4f5`.

- [ ] **Step 1: Zainstaluj Vitest** — `npm install -D -w frontend vitest@latest`; dodaj skrypty.

- [ ] **Step 2: Napisz `dates.test.js`**

```js
import { describe, expect, it } from 'vitest'
import { addDays, formatDayTitle, formatWeekRange, parseLocalDate, startOfWeek,
  toLocalDateString, toLocalDateTimeString, weekDays } from './dates.js'

describe('dates', () => {
  it('serializes local time without UTC shift', () => {
    expect(toLocalDateTimeString(new Date(2026, 10, 18, 23, 30))).toBe('2026-11-18T23:30:00')
  })
  it('parses a date as local midnight', () => {
    const d = parseLocalDate('2026-11-18')
    expect([d.getFullYear(), d.getMonth(), d.getDate(), d.getHours()]).toEqual([2026, 10, 18, 0])
  })
  it('adds calendar days across the DST change', () => {
    expect(toLocalDateString(addDays(new Date(2026, 9, 24), 1))).toBe('2026-10-25')
    expect(toLocalDateString(addDays(new Date(2026, 9, 24), 2))).toBe('2026-10-26')
  })
  it('starts the week on Monday', () => {
    expect(toLocalDateString(startOfWeek(new Date(2026, 10, 18, 12)))).toBe('2026-11-16')
    expect(toLocalDateString(startOfWeek(new Date(2026, 10, 22)))).toBe('2026-11-16')
  })
  it('lists seven consecutive days in the DST week', () => {
    expect(weekDays(new Date(2026, 9, 21)).map(toLocalDateString)).toEqual([
      '2026-10-19', '2026-10-20', '2026-10-21', '2026-10-22', '2026-10-23', '2026-10-24', '2026-10-25'])
  })
  it('formats week ranges in Polish', () => {
    expect(formatWeekRange(new Date(2026, 10, 18))).toBe('16 – 22 listopada 2026')
    expect(formatWeekRange(new Date(2026, 11, 2))).toBe('30 listopada – 6 grudnia 2026')
    expect(formatWeekRange(new Date(2026, 11, 30))).toBe('28 grudnia 2026 – 3 stycznia 2027')
  })
  it('formats a day title in Polish', () => {
    expect(formatDayTitle(new Date(2026, 10, 18))).toBe('Środa, 18 listopada 2026')
  })
})
```

- [ ] **Step 3: Uruchom — FAIL** — `npm test` → błąd importu `./dates.js`.
- [ ] **Step 4: Zaimplementuj `dates.js`, `api.js`, `ui.jsx`, `Header.jsx`, `SettingsPage.jsx`, `App.jsx`, `styles.css`, CI i dokumentację.**
- [ ] **Step 5: Weryfikacja** — `npm test && npm run lint && npm run build`
Expected: testy przechodzą, lint i build bez błędów.
- [ ] **Step 6: Ręcznie** — `npm run dev`: okno z nagłówkiem w fioletowym stylu; przejścia Plan ↔ Plan zajęć ↔ Ustawienia działają.
- [ ] **Step 7: Commit** — „Dodaj fundament interfejsu: nawigację, styl, funkcje dat i testy”.

---

### Task 9: Główny ekran: kafelki, czat, widoki dnia/tygodnia, lista zadań (#6, #7)

**Files:**
- Create: `frontend/src/lib/labels.js`, `frontend/src/lib/planItems.js`, `frontend/src/lib/planItems.test.js`, `frontend/src/lib/layout.js`, `frontend/src/lib/layout.test.js`, `frontend/src/pages/PlanPage.jsx`, `frontend/src/components/StatTiles.jsx`, `frontend/src/components/ChatCard.jsx`, `frontend/src/components/CalendarCard.jsx`, `frontend/src/components/TimeGrid.jsx` (wspólna siatka dla dnia i tygodnia), `frontend/src/components/TaskList.jsx`
- Modify: `frontend/src/App.jsx`

**Interfaces:**
- Consumes: `api.js`, `dates.js`, `ui.jsx` (Task 8); API z Tasków 5–7.
- Produces:
  - `labels.js`: `EVENT_KINDS` (`class` → „Zajęcia”, `exam` → „Egzamin”, `meeting` → „Spotkanie”, `work` → „Praca”, `other` → „Inne”, każdy z klasami kolorów), `PRIORITIES` (niski/średni/wysoki), `CLASS_FORMS` (wykład…), `WEEK_LABELS`.
  - `planItems.js`: `toPlanItems(events, tasks) -> PlanItem[]` (`{ type: 'event'|'task', id, title, start: Date, end: Date, kind, done, isSeries, source }`; zadania tylko z `scheduled_*`); `weekStats(events, tasks, today: Date) -> { classesThisWeek, todoCount, nextDeadline: { title, deadline: Date } | null }` (zajęcia `kind === 'class'` w tygodniu `today`; `nextDeadline` — `todo` z najbliższym terminem ≥ początek dnia `today`); `sortTasks(tasks) -> tasks` (`todo` po terminie rosnąco, bez terminu na końcu, potem `done`).
  - `layout.js`: `layoutDay(items, day: Date, { startHour = 7, endHour = 21 } = {}) -> Array<{ item, top, height, column, columns, clippedStart, clippedEnd }>` (`top`/`height` w minutach od `startHour`; pozycje nakładające się dzielą szerokość: `columns` = liczba kolumn grupy, `column` = indeks; pozycje całkowicie poza oknem pominięte; przycięte oznaczone flagami).
  - `PlanPage`: powitanie „Cześć! 👋” + „Oto Twój plan na ten tydzień (tydzień A).” (bez nawiasu, gdy brak etykiety lub `off`); `StatTiles` (etykiety: „Zajęcia w tym tygodniu”, „Zadania do zrobienia”, „Najbliższy termin”; brak → „—”); `ChatCard` (nagłówek „Asystent”, podpis „AI · wkrótce”, tekst „Asystent AI pojawi się w kolejnej wersji aplikacji. Na razie plan prowadzisz ręcznie.”, nieaktywne pole „Napisz do asystenta…”); `CalendarCard` (tytuł z `formatWeekRange`/`formatDayTitle`, ‹ Dziś ›, zakładki „Dzień” / „Tydzień” / „Zadania (N)”, stopka „+ Dodaj wydarzenie” / „+ Dodaj zadanie” — w tym tasku jeszcze bez działania); `TaskList` (termin, szacowany czas, priorytet, „do zaplanowania” / „zaplanowane <dzień godzina>”); dane: `GET /api/events` dla widocznego zakresu, `GET /api/tasks`, `GET /api/semester/weeks`; funkcja `refresh()` przekazywana dalej.

- [ ] **Step 1: Napisz testy `planItems.test.js` i `layout.test.js`**

- `weekStats([], [], new Date(2026,10,18))` → `{ classesThisWeek: 0, todoCount: 0, nextDeadline: null }`.
- `weekStats` liczy tylko `kind: 'class'` z tygodnia 16–22.11 (zajęcia z 23.11 nie liczą się); `nextDeadline` pomija `done` i terminy przed `today`.
- `sortTasks`: `[done z terminem, todo bez terminu, todo 20.11, todo 19.11]` → kolejność `todo 19.11, todo 20.11, todo bez terminu, done`.
- `toPlanItems` pomija zadania bez `scheduled_start`; zadanie `done` ma `done: true`; wydarzenie z `series_id` ma `isSeries: true`.
- `layoutDay`: 10:00–11:00 i 10:30–12:00 → `columns: 2`, kolumny `0` i `1`; 8:00–9:00 i 9:00–10:00 → obie `columns: 1`; 6:00–8:00 → `top: 0`, `height: 60`, `clippedStart: true`; wydarzenie z poprzedniego dnia 22:00–01:00 → pominięte; 20:00–22:30 → `height: 60`, `clippedEnd: true`.

- [ ] **Step 2: FAIL** (`npm test` → brak modułów).
- [ ] **Step 3: Zaimplementuj `labels.js`, `planItems.js`, `layout.js` i komponenty.** Kolory: zajęcia niebieskie, egzamin czerwony, spotkanie turkusowe, praca indygo, inne szare; zadania zielone z przerywaną ramką, `done` przekreślone; dzisiejszy dzień wyróżniony tłem.
- [ ] **Step 4: Weryfikacja** — `npm test && npm run lint && npm run build`.
- [ ] **Step 5: Ręcznie (pusta baza — Review Focus 5)** — usuń `backend/week_planner.db`, `npm run dev`: kafelki `0`, `0`, „—”; powitanie bez „(tydzień …)”; siatka tygodnia pusta, bez błędów w oknie.
- [ ] **Step 6: Ręcznie (z danymi)** — przez `curl` z `backend` uruchomionym przez aplikację dodaj egzamin w środę 18.11 10:00–11:30, dwa nakładające się spotkania, zadanie zaplanowane i niezaplanowane; sprawdź widok tygodnia (DST: przejdź do tygodnia 19–25.10), dnia i zakładkę „Zadania (2)”.
- [ ] **Step 7: Commit** — „Dodaj główny ekran z widokiem dnia, tygodnia i listą zadań”.

---

### Task 10: Formularze wydarzeń i zadań (#4, #5)

**Files:**
- Create: `frontend/src/lib/forms.js`, `frontend/src/lib/forms.test.js`, `frontend/src/components/EventFormModal.jsx`, `frontend/src/components/TaskFormModal.jsx`
- Modify: `frontend/src/components/CalendarCard.jsx`, `frontend/src/components/TimeGrid.jsx`, `frontend/src/components/TaskList.jsx`, `frontend/src/pages/PlanPage.jsx`

**Interfaces:**
- Consumes: `api.js`, `dates.js`, `ui.jsx`, `labels.js`, `refresh()` (Taski 8–9).
- Produces:
  - `forms.js`: `validateEventForm(form) -> string[]` i `eventFormToPayload(form) -> EventCreate`; `validateTaskForm(form) -> string[]` i `taskFormToPayload(form) -> TaskCreate` (godzina końca zaplanowania domyślnie = początek + `estimated_minutes`, jeśli pole końca puste; daty przez `toLocalDateTimeString`). Komunikaty: „Tytuł jest wymagany”, „Koniec musi być po początku”, „Szacowany czas musi być większy od zera”.
  - `EventFormModal`: pola tytuł, rodzaj, początek, koniec, miejsce, opis; tryb tworzenia/edycji; dla `isSeries` napis „Zmiana dotyczy tylko tego terminu” i przycisk „Odwołaj ten termin” (potwierdzenie: „Odwołać ten termin zajęć?”); dla zwykłego — „Usuń” („Usunąć wydarzenie? Tej operacji nie można cofnąć.”).
  - `TaskFormModal`: tytuł, opis, termin, priorytet, szacowany czas (min), status, „Zaplanuj na” (data + godzina początku, koniec edytowalny); „Usuń” z potwierdzeniem.
  - Kliknięcie pozycji w `TimeGrid`/`TaskList` otwiera właściwe okno; pole wyboru w `TaskList` przełącza `todo`/`done` (`PATCH`); błędy API: „Nie udało się zapisać: <komunikat>”.

- [ ] **Step 1: Napisz `forms.test.js`** — puste tytuły → `["Tytuł jest wymagany"]`; koniec przed początkiem → zawiera „Koniec musi być po początku”; `estimated_minutes: 0` → zawiera „Szacowany czas musi być większy od zera”; `taskFormToPayload` z początkiem 2026-11-18 14:00, `estimated_minutes: 90`, pustym końcem → `scheduled_end === '2026-11-18T15:30:00'`; bez „Zaplanuj na” → oba `scheduled_*` `null`; `eventFormToPayload` daje `start` `'2026-11-18T10:00:00'` (bez `Z`).
- [ ] **Step 2: FAIL → Step 3: implementacja → Step 4:** `npm test && npm run lint && npm run build`.
- [ ] **Step 5: Ręcznie** — `npm run dev`: dodanie, edycja i usunięcie wydarzenia; dodanie zadania z zaplanowaniem i bez; odhaczenie „zrobione” (przekreślenie w siatce); zamknięcie i ponowne uruchomienie aplikacji — dane zostają.
- [ ] **Step 6: Commit** — „Dodaj formularze wydarzeń i zadań”.
- [ ] **Step 7: PR B (po zgodzie użytkownika)** — rebase na `main` po merge PR A, push `feature/glowny-ekran`, `gh pr create` (`Closes #4`…`#7`), CI zielone (w tym nowy krok `npm test`), merge squash po zgodzie.

---

### Task 11: Ekran „Plan zajęć” + zakres projektu

**Files:**
- Create: `frontend/src/lib/timetable.js`, `frontend/src/lib/timetable.test.js`, `frontend/src/pages/TimetablePage.jsx`, `frontend/src/components/timetable/SemesterSection.jsx`, `WeeksSection.jsx`, `ExceptionsSection.jsx`, `ExceptionFormModal.jsx`, `ClassesSection.jsx`, `ClassFormModal.jsx` (w `frontend/src/components/timetable/`)
- Modify: `frontend/src/App.jsx`, `SCOPE.md`, `README.md`

**Interfaces:**
- Consumes: API semestru (Task 7), `ui.jsx`, `dates.js`, `labels.js`.
- Produces:
  - `timetable.js`: `nextWeekLabel(label)` (`A` → `B` → `off` → `A`); `describeException(exc)` (`day_off` → „dzień wolny”; `swap` → „zajęcia jak w piątek, tydzień B”); `formatOccurrences(n, endDate)` → „W kalendarzu jest 58 terminów zajęć do 29.01.2027”.
  - `TimetablePage` zgodnie z sekcją 8 specyfikacji: „📷 Wczytaj ze zdjęć (wkrótce)” nieaktywny; sekcje 1–4; sekcje 2–4 nieaktywne bez semestru; po każdej mutacji komunikat z `formatOccurrences`; błędy API w sekcji, której dotyczą.
  - `SCOPE.md`: w „Zakres IN” punkt „Plan zajęć: semestr, tygodnie A/B, wyjątki z kalendarza akademickiego i zajęcia cykliczne — wpisywane ręcznie lub odczytywane ze zdjęć”; usuń z „Jeśli starczy czasu” punkt o zdjęciu planu zajęć. `README.md` „Główne funkcje”: ten sam punkt.

- [ ] **Step 1: Napisz `timetable.test.js`** — `nextWeekLabel` dla trzech wartości; `describeException({kind:'swap', swap_weekday:4, swap_week_label:'B'})` → `'zajęcia jak w piątek, tydzień B'`; `describeException({kind:'day_off'})` → `'dzień wolny'`; `formatOccurrences(58, '2027-01-29')` → `'W kalendarzu jest 58 terminów zajęć do 29.01.2027'`.
- [ ] **Step 2: FAIL → Step 3: implementacja → Step 4:** `npm test && npm run lint && npm run build`.
- [ ] **Step 5: Ręcznie (scenariusz ze specyfikacji, sekcja 10)** — w `npm run dev`: semestr 01.10.2026–29.01.2027; Algebra wykład pon 10:00–11:30 A, Algebra ćwiczenia pon 10:00–11:30 B, Fizyka wykład czw 8:15–9:45 AB, Programowanie lab pt 12:15–13:45 B; wyjątki: 11.11 dzień wolny, 18.11 zamiana „piątek, tydzień B”; tygodnie 21.12 i 28.12 → wolne. Sprawdź w widoku tygodnia: 9–15.11 bez zajęć w środę 11.11; 16–22.11 w środę 18.11 Programowanie; poniedziałki A/B na przemian; brak zajęć w tygodniach świątecznych; tygodnie przed dziś wypełnione. Zmień salę w jednym terminie Fizyki, potem salę w regule — zmieniony termin zachowuje swoją salę.
- [ ] **Step 6: Commit** — „Dodaj ekran planu zajęć i uzupełnij zakres projektu”.
- [ ] **Step 7: PR C (po zgodzie użytkownika)** — rebase po merge PR B, push `feature/plan-zajec`, `gh pr create` (`Closes #<issue z Tasku 1>`), CI zielone, merge squash po zgodzie. Po merge: sprawdź, że #1–#7 i issue planu zajęć są zamknięte.
