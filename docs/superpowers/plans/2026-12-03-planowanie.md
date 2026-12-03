# Planowanie dnia, przeplanowanie i preferencje — plan implementacji

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** „Zaplanuj dzień” i „Nie zdążyłem” układają niezaplanowane lub niewykonane zadania w wolnych oknach (z preferencjami godzin nauki i przerw) i pokazują wynik jako jedną kartę propozycji do zatwierdzenia.

**Architecture:** Czysty algorytm w `services/scheduling.py` (okna, kolejność, ułożenie), usługa `services/planning.py` zbiera dane z bazy i tworzy propozycję `schedule_plan`, którą `apply_proposal` waliduje i zapisuje w całości. Przyciski na stronie planu i narzędzia asystenta wołają tę samą usługę; karta trafia do bieżącej rozmowy czatu.

**Tech Stack:** FastAPI, SQLAlchemy 2, Alembic, SQLite, pytest; React 19, Vite, Tailwind 4, Vitest.

**Spec:** `docs/superpowers/specs/2026-12-03-planowanie-design.md`

## Global Constraints

- Endpointy pod `/api`; frontend woła tylko względne `/api/...` przez `frontend/src/lib/api.js`.
- Czasy naiwne, lokalne; format `YYYY-MM-DD`, `YYYY-MM-DDTHH:MM:SS`, `HH:MM:SS`. Nigdy `toISOString()` / `new Date('YYYY-MM-DD')` we froncie.
- Model zadania bez zmian: jeden blok (`scheduled_start`, `scheduled_end`), statusy `todo` / `done`. Bez dzielenia zadań.
- Żadna zmiana zadań bez `POST /api/proposals/{id}/apply`; zatwierdzenie `schedule_plan` zapisuje wszystkie bloki albo żaden.
- Rodzaje propozycji: dotychczasowe siedem plus `schedule_plan`; statusy `pending` / `applied` / `rejected` / `failed`.
- Algorytm (`services/scheduling.py`) to czyste funkcje: bez bazy, bez `datetime.now()` (czas „teraz” przychodzi parametrem).
- Domyślne preferencje: dni robocze 08:00–20:00, weekend 10:00–18:00, przerwa 15 min; `break_minutes` 0–120; początek < koniec.
- Komunikaty (dokładnie): „Nie ma zadań do zaplanowania.”; „Żadne zadanie nie mieści się dziś w godzinach nauki.”; „Żadne zadanie nie mieści się w najbliższych 7 dniach w godzinach nauki.”; „Nie ma niewykonanych zadań do przeniesienia.”; „Nie można planować dnia, który już minął.”; powód `unplaced`: „nie mieści się dziś (N min)” / „nie mieści się w najbliższych 7 dniach (N min)”; błąd zatwierdzenia: „Plan jest nieaktualny: <powód>. Ułóż go ponownie.”; zapis preferencji: „Zapisano preferencje.”.
- Planowanie przyciskami działa bez klucza Gemini.
- black + flake8 (88), oxlint, LF; UI, dokumentacja, commity, PR-y po polsku; identyfikatory po angielsku; commit kończy się `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- Bez odwołań do zewnętrznych repozytoriów i innych projektów w kodzie, komentarzach, dokumentach, commitach i PR-ach.
- Narzędzia Pythona: `.venv/Scripts/python -m …` z `backend/`. Testy frontu z katalogu głównego: `npm test`, `npm run lint`, `npm run build`. Push, PR, merge — po zgodzie użytkownika.

## Review Focus

1. **Planowanie dzisiaj wieczorem / po godzinach nauki**: oczekiwane — żadnych okien, komunikat „Żadne zadanie nie mieści się dziś…”, brak karty. Test: Task 2 `test_free_slots_after_window_end_is_empty`, Task 3 `test_plan_day_nothing_fits_returns_message`.
2. **Wydarzenie dodane między propozycją a zatwierdzeniem w zajętym oknie**: oczekiwane — `failed` z „Plan jest nieaktualny: … nakłada się na …”, żadne zadanie nie zapisane. Test: Task 3 `test_apply_plan_conflict_with_new_event_fails_atomically`.
3. **Odwołany termin zajęć i wydarzenie przez północ**: odwołany zwalnia okno; wydarzenie 23:00–01:00 blokuje oba dni. Test: Task 2 `test_cancelled_event_frees_slot`, `test_event_over_midnight_blocks_both_days`.
4. **Zadanie oznaczone jako zrobione albo zmienione po utworzeniu planu**: oczekiwane — `failed`, nic nie zapisane. Test: Task 3 `test_apply_plan_task_done_meanwhile_fails`.
5. **Odcisk w pozycjach planu nie wycieka do API ani do karty**: `_target` w `items` usuwany z odpowiedzi. Test: Task 3 `test_schedule_plan_payload_hides_item_targets`.

---

### Task 1: Preferencje — model, migracja, API

**Files:**
- Create: `backend/migrations/versions/0003_preferences_and_schedule_plan.py` (katalog jak dla `0002`), `backend/app/schemas/preferences.py`, `backend/app/routers/preferences.py`, `backend/tests/test_preferences.py`
- Modify: `backend/app/models.py` (model `Preferences`; `ck_proposals_kind` + `'schedule_plan'`), `backend/app/main.py`

**Interfaces:**
- Produces: model `Preferences` (`id`, `weekday_start`, `weekday_end`, `weekend_start`, `weekend_end`: `time`; `break_minutes: int`); `app/services/preferences.py` z `get_preferences(db) -> Preferences` (tworzy wiersz `id=1` z domyślnymi, gdy go brak); `GET /api/preferences`, `PUT /api/preferences` (cały obiekt, odpowiedź = zapisany obiekt); migracja `0003` dodaje tabelę i rozszerza ograniczenie rodzajów propozycji o `schedule_plan` (SQLite: `batch_alter_table`).

- [ ] **Step 1: Testy** — `test_get_preferences_returns_defaults` (`08:00:00`, `20:00:00`, `10:00:00`, `18:00:00`, `15`); `test_put_preferences_saves_and_returns`; `test_put_preferences_rejects_start_after_end` (422, komunikat po polsku zawiera „godzin”); `test_put_preferences_rejects_break_out_of_range` (−1 i 121 → 422); `test_proposal_kind_schedule_plan_allowed` (wstawienie `Proposal(kind="schedule_plan", …)` nie łamie ograniczenia); test migracji jak dla `0002` (upgrade/downgrade, jeśli projekt taki ma).
- [ ] **Step 2: FAIL → Step 3: implementacja → Step 4: PASS** (cały zestaw + black + flake8).
- [ ] **Step 5: Commit** — „Dodaj preferencje planowania”.

---

### Task 2: Algorytm planowania (czyste funkcje)

**Files:**
- Create: `backend/app/services/scheduling.py`, `backend/tests/test_scheduling.py`

**Interfaces:**
- Produces (dataclassy / typy w `scheduling.py`):
  - `Interval = tuple[datetime, datetime]`
  - `@dataclass(frozen=True) class PlanTask: id: int; title: str; minutes: int; priority: str; deadline: datetime | None`
  - `@dataclass(frozen=True) class Placement: task_id: int; start: datetime; end: datetime; after_deadline: bool`
  - `@dataclass(frozen=True) class Unplaced: task_id: int; title: str; minutes: int`
  - `study_window(day: date, prefs) -> Interval` (prefs: obiekt z polami jak `Preferences`; sob/nd → weekend)
  - `free_slots(window: Interval, busy: list[Interval], break_minutes: int, not_before: datetime | None) -> list[Interval]` — sekcja 6.1 specyfikacji (busy przycinane do okna, poszerzane o przerwę z obu stron, granice okna bez przerwy, `not_before` przycina początek; wynik posortowany, rozłączny, bez pustych).
  - `order_tasks(tasks: list[PlanTask], reference: datetime) -> list[PlanTask]` — kolejność z 6.2 (po terminie względem `reference` najpierw; potem termin rosnąco, bez terminu na końcu; `high` > `medium` > `low`; dłuższe najpierw; `id`).
  - `place_tasks(tasks: list[PlanTask], slots: list[Interval], break_minutes: int, reference: datetime) -> tuple[list[Placement], list[Unplaced]]` — porządkuje `order_tasks`, każde zadanie na początku najwcześniejszego okna, w którym mieści się w całości; okno skracane o blok + przerwę; `after_deadline = deadline is not None and end > deadline`.
  - `round_up_5(moment: datetime) -> datetime` (pełne 5 minut w górę, sekundy zerowane).

- [ ] **Step 1: Testy** (dzień 2026-12-09, środa; okno 08:00–20:00; przerwa 15):
  - `test_free_slots_between_events` — busy 10:00–11:30 i 14:00–15:00 → `[(08:00, 09:45), (11:45, 13:45), (15:15, 20:00)]`
  - `test_free_slots_not_before_cuts_start` — `not_before` 12:07 zaokrąglone wcześniej do 12:10 → pierwsze okno od 12:10
  - `test_free_slots_after_window_end_is_empty` — `not_before` 20:30 → `[]`
  - `test_free_slots_busy_touching_window_edge` — busy 07:30–08:30 → pierwsze okno od 08:45
  - `test_cancelled_event_frees_slot` i `test_event_over_midnight_blocks_both_days` — na poziomie `free_slots` sprawdzają, że wejście `busy` z przyciętym przedziałem 23:00–24:00 / 00:00–01:00 daje poprawne okna (filtrowanie odwołanych i przycinanie do dnia robi Task 3; tu test przycinania busy wychodzącego poza okno)
  - `test_order_tasks_overdue_then_deadline_then_priority_then_length`
  - `test_place_tasks_first_fit_with_break` — zadania 90 i 45 min w oknach z testu 1 → 08:00–09:30 i 11:45–12:30 (45 min nie mieści się w 09:45−(09:30+15) — sprawdza przerwę po bloku)
  - `test_place_tasks_too_long_is_unplaced` — 180 min, najdłuższe okno 120 → `Unplaced(…, minutes=180)`
  - `test_place_tasks_marks_after_deadline`
  - `test_round_up_5` — 12:07:30 → 12:10:00; 12:10:00 → 12:10:00
- [ ] **Step 2: FAIL → Step 3: implementacja → Step 4: PASS** (+ black + flake8).
- [ ] **Step 5: Commit** — „Dodaj algorytm wyznaczania wolnych okien i układania zadań”.

---

### Task 3: Usługa planowania i propozycja `schedule_plan`

**Files:**
- Create: `backend/app/services/planning.py`, `backend/tests/test_planning.py`
- Modify: `backend/app/services/proposals.py` (budowa, `summary`, `_execute` dla `schedule_plan`), `backend/app/schemas/proposals.py` (ukrywanie `_target` także w `items[*]`)

**Interfaces:**
- Consumes: Task 1 `get_preferences`; Task 2 funkcje; `create_proposal`, `fingerprint`, `FINGERPRINT_KEY`, `ProposalError` (część 2).
- Produces:
  - `SCHEDULE_KIND = "schedule_plan"` w `proposals.py`.
  - `class NothingToPlan(Exception)` (komunikat w `str(e)`) i `class PastDay(Exception)` w `planning.py`.
  - `build_day_plan(db, day: date, now: datetime) -> dict` — payload z sekcji 7 specyfikacji (`mode="day"`, `date`, `items` z `task_id`, `title`, `start`, `end`, `after_deadline`, `_target`; `unplaced` z `task_id`, `title`, `reason`). Zadania: `todo`, `scheduled_start IS NULL`. Busy: wydarzenia nieodwołane przecinające dzień + bloki zadań (dowolny status) przecinające dzień, przycięte do dnia. `not_before = round_up_5(now)` dla dziś; dzień < dziś → `PastDay`; brak zadań → `NothingToPlan("Nie ma zadań do zaplanowania.")`; nic się nie mieści → `NothingToPlan("Żadne zadanie nie mieści się dziś w godzinach nauki.")`.
  - `build_catch_up_plan(db, now: datetime) -> dict` — `mode="catch_up"`; zadania `todo` z `scheduled_end < now` (ich stare bloki nie są zajęte); dni od dziś przez 7 dni (dziś + 6 kolejnych), dla każdego dnia wolne okna jak wyżej; każde zadanie (kolejność `order_tasks` z `reference=now`) do najwcześniejszego okna w całym zakresie; aktualizacja okien po umieszczeniu. Komunikaty z Global Constraints.
  - `summarize_plan(payload: dict) -> str` — „Plan dnia · śr 9.12: 2 zadania, 1 nie mieści się” / „Przeplanowanie: 3 zadania” (polska odmiana: 1 zadanie, 2–4 zadania, 5+ zadań; część „, N nie mieści się” tylko gdy N > 0).
  - `create_plan_proposal(db, payload: dict, *, conversation_id: int | None, message_id: int | None) -> Proposal` — przez `create_proposal` z `kind=SCHEDULE_KIND`.
  - `_execute` dla `schedule_plan`: w transakcji `apply` — dla każdej pozycji zadanie istnieje, `todo`, odcisk zgodny; bloki nie nakładają się wzajemnie ani na aktualne nieodwołane wydarzenia i bloki innych zadań (bez przerw); każdy blok w godzinach nauki swojego dnia (aktualne preferencje); potem zapis `scheduled_start`/`scheduled_end`. Błąd → `ProposalError("Plan jest nieaktualny: <powód>. Ułóż go ponownie.")` → `failed`, rollback (zachowanie z części 2). Powody np. „Sprawozdanie z fizyki nakłada się na Wykład z analizy”, „Sprawozdanie z fizyki jest już zrobione”, „Sprawozdanie z fizyki zmieniło się od czasu propozycji”, „Sprawozdanie z fizyki wychodzi poza godziny nauki”.

- [ ] **Step 1: Testy** (czas „teraz” wstrzykiwany parametrem):
  - `test_plan_day_places_unscheduled_tasks_around_events`
  - `test_plan_day_ignores_cancelled_and_counts_scheduled_task_blocks`
  - `test_plan_day_past_day_raises`
  - `test_plan_day_no_tasks_returns_message`, `test_plan_day_nothing_fits_returns_message`
  - `test_plan_day_weekend_uses_weekend_hours`
  - `test_catch_up_moves_missed_tasks_to_next_days` (zadanie z blokiem wczoraj 10:00–11:00, dziś po 20:00 → jutro 08:00)
  - `test_catch_up_unplaced_reason_seven_days`
  - `test_summarize_plan_polish_plural`
  - `test_apply_plan_saves_all_blocks`
  - `test_apply_plan_conflict_with_new_event_fails_atomically` (dwa zadania; wydarzenie dodane na blok drugiego → `failed`, pierwsze też niezapisane, komunikat zaczyna się od „Plan jest nieaktualny:”)
  - `test_apply_plan_task_done_meanwhile_fails`
  - `test_schedule_plan_payload_hides_item_targets` (`ProposalRead` / `GET /api/chat` bez `_target` w `items`)
- [ ] **Step 2: FAIL → Step 3: implementacja → Step 4: PASS** (+ black + flake8).
- [ ] **Step 5: Commit** — „Dodaj układanie planu dnia i przeplanowanie jako propozycję”.

---

### Task 4: Endpointy planowania, wiadomość w czacie, narzędzia asystenta

**Files:**
- Create: `backend/app/routers/planning.py`, `backend/tests/test_planning_api.py`
- Modify: `backend/app/main.py`, `backend/app/services/assistant.py` (narzędzia, `_PROPOSAL_KINDS` albo osobna obsługa, instrukcja systemowa), `backend/tests/test_assistant.py`

**Interfaces:**
- Consumes: Task 3 (`build_day_plan`, `build_catch_up_plan`, `create_plan_proposal`, `NothingToPlan`, `PastDay`); `current_conversation(db)` z `assistant.py`; model `ChatMessage`.
- Produces:
  - `POST /api/planning/day` body `{"date": "YYYY-MM-DD" | null}` (domyślnie dziś) i `POST /api/planning/catch-up` (bez body) → 201 `{"message_id": int, "proposal": ProposalRead}`; `NothingToPlan` → 200 `{"message": "<komunikat>"}`; `PastDay` → 422 „Nie można planować dnia, który już minął.”. Przy 201 w bieżącej rozmowie powstaje wiadomość asystenta „Oto propozycja planu na śr 9.12:” / „Oto propozycja przeniesienia niewykonanych zadań:” z powiązaną propozycją (najpierw wiadomość, potem propozycja z jej `message_id`). Nie wymaga klucza Gemini.
  - Narzędzia asystenta: `propose_day_plan(date?: "YYYY-MM-DD")` i `propose_catch_up()` — tworzą propozycję w bieżącej odpowiedzi (jak inne `propose_*`); `NothingToPlan`/`PastDay` → wynik narzędzia z komunikatem, bez propozycji. Instrukcja systemowa: „Gdy użytkownik prosi o zaplanowanie dnia albo mówi, że nie zdążył, użyj `propose_day_plan` / `propose_catch_up` zamiast układać plan samodzielnie.”

- [ ] **Step 1: Testy** — `test_plan_day_endpoint_creates_message_and_proposal` (bez klucza; `GET /api/chat` pokazuje wiadomość z kartą `schedule_plan`); `test_plan_day_endpoint_nothing_to_plan_returns_200_message`; `test_plan_day_endpoint_past_day_422`; `test_catch_up_endpoint`; `test_assistant_tool_propose_day_plan_creates_proposal` (atrapa modelu z `tests/fakes.py`); `test_assistant_tool_day_plan_nothing_to_plan_returns_message_to_model`.
- [ ] **Step 2: FAIL → Step 3: implementacja → Step 4: PASS** (+ black + flake8).
- [ ] **Step 5: Commit** — „Dodaj przyciski planowania w API i narzędzia asystenta”.

---

### Task 5: Ekran preferencji

**Files:**
- Create: `frontend/src/lib/preferences.js`, `frontend/src/lib/preferences.test.js`
- Modify: `frontend/src/pages/SettingsPage.jsx`

**Interfaces:**
- Consumes: `GET/PUT /api/preferences` (Task 1).
- Produces: `validatePreferences(form) -> string | null` (początek < koniec dla obu par → „Godziny nauki: początek musi być przed końcem.”; przerwa liczba całkowita 0–120 → „Przerwa musi mieć od 0 do 120 minut.”); `toPayload(form)` (`HH:MM` → `HH:MM:SS`, przerwa → int); `fromPreferences(prefs)` (odwrotnie). Ekran: sekcja „Planowanie” z polami „Godziny nauki w dni robocze” (od–do), „Godziny nauki w weekend” (od–do), „Przerwa między blokami (min)”, przycisk „Zapisz”, komunikat „Zapisano preferencje.”, błąd z backendu (`detail`) pod formularzem.

- [ ] **Step 1: Testy** Vitest dla `validatePreferences`, `toPayload`, `fromPreferences`.
- [ ] **Step 2: FAIL → Step 3: implementacja → Step 4:** `npm test && npm run lint && npm run build`.
- [ ] **Step 5: Commit** — „Dodaj ekran preferencji planowania”.

---

### Task 6: Karta „Plan dnia” i przyciski na stronie planu

**Files:**
- Create: `frontend/src/lib/schedulePlan.js`, `frontend/src/lib/schedulePlan.test.js`
- Modify: `frontend/src/lib/proposals.js` (`proposalTitle` dla `schedule_plan`), `frontend/src/components/ProposalCard.jsx` (treść karty planu, przycisk „Zatwierdź plan”), `frontend/src/components/ChatCard.jsx` (prop `reloadKey` → ponowne `GET /api/chat`), `frontend/src/pages/PlanPage.jsx` (przyciski)

**Interfaces:**
- Consumes: `POST /api/planning/day`, `POST /api/planning/catch-up` (Task 4); karta z payloadem z sekcji 7 specyfikacji.
- Produces:
  - `planRows(payload) -> [{time: string, title: string, afterDeadline: bool}]` — `mode=day`: „10:00–11:30”; `mode=catch_up`: „czw 10.12, 10:00–11:30”.
  - `unplacedText(payload) -> string | null` — „Nie mieści się dziś: Projekt z baz danych (180 min) — podziel je na mniejsze zadania” (wiele pozycji po przecinku; reason z payloadu).
  - `proposalTitle('schedule_plan', payload)` → „🗓 Plan dnia · śr 9.12” albo „🔁 Przeplanowanie”.
  - Karta: wiersze planu, ⚠ „po terminie” przy `afterDeadline`, linia `unplacedText`, przyciski „Odrzuć” / „Zatwierdź plan”; statusy jak dotąd; „Zatwierdź wszystkie” obejmuje kartę.
  - PlanPage: przyciski „🗓 Zaplanuj dzień” (dzień zaznaczony w kalendarzu, gdy ≥ dziś, inaczej dziś) i „🔁 Nie zdążyłem” (aktywny, gdy istnieje zadanie `todo` z `scheduled_end` < teraz); po 201 zwiększa `reloadKey` czatu; po 200 pokazuje `message` krótko przy przyciskach; po 422 pokazuje `detail`.

- [ ] **Step 1: Testy** Vitest — `planRows` (oba tryby, daty liczone bez `new Date('YYYY-MM-DD')`), `unplacedText` (0/1/2 pozycje), `proposalTitle` dla `schedule_plan`.
- [ ] **Step 2: FAIL → Step 3: implementacja → Step 4:** `npm test && npm run lint && npm run build`.
- [ ] **Step 5: Commit** — „Dodaj kartę planu dnia i przyciski planowania”.
- [ ] **Step 6: Ręcznie (kontroler)** — tymczasowa baza: semestr z zajęciami, 3 zadania (jedno 180 min) → „Zaplanuj dzień” → karta w czacie → „Zatwierdź plan” → bloki w kalendarzu; dodanie wydarzenia na blok i zatwierdzenie drugiego planu → „Plan jest nieaktualny…”; zadanie z minionym blokiem → „Nie zdążyłem”.
- [ ] **Step 7: PR F (po zgodzie użytkownika)** — „Dodaj planowanie dnia i preferencje”, `Closes #13`, `Closes #14`, `Closes #15`.
