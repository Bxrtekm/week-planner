# Część 2: asystent AI i odczyt planu zajęć ze zdjęć — plan implementacji

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Asystent Gemini w karcie czatu proponuje zmiany zadań i wydarzeń jako karty do zatwierdzenia, a ekran „Plan zajęć” odczytuje plan ze zdjęć i po zatwierdzeniu zastępuje nim plan zajęć.

**Architecture:** Backend prowadzi pętlę wywołań narzędzi z modelem przez wstrzykiwany interfejs `ChatModel` (prawdziwa implementacja na `google-genai`, w testach atrapa). Narzędzia `propose_*` walidują dane schematami z części 1 i zapisują propozycje w bazie; zatwierdzenie wykonuje zmianę wspólnymi funkcjami usług, z których korzystają też routery REST. Odczyt zdjęć zwraca szkic w schemacie JSON, który kod scala i zapisuje jako propozycję `import_timetable`.

**Tech Stack:** Python 3.11, FastAPI (SSE przez `StreamingResponse`), SQLAlchemy 2, Alembic, `google-genai`, pytest · React 19, Vite 8, Tailwind 4, Vitest 5, oxlint.

**Spec:** `docs/superpowers/specs/2026-12-02-asystent-ai-design.md` (część 1: `docs/superpowers/specs/2026-11-18-planer-bez-ai-design.md`)

## Global Constraints

- Endpointy pod `/api`; frontend woła tylko względne `/api/...` przez `frontend/src/lib/api.js` (strumień SSE też przez moduł w `src/lib/`).
- Czasy naiwne, lokalne; format `YYYY-MM-DD`, `YYYY-MM-DDTHH:MM:SS`, `HH:MM:SS`; daty ze strefą odrzucane (422 w REST, błąd walidacji dla modelu). Nigdy `toISOString()` / `new Date('YYYY-MM-DD')` we froncie.
- Model: zmienna `GEMINI_MODEL`, domyślnie `gemini-3.5-flash-lite`; klucz `GEMINI_API_KEY` wyłącznie w `backend/.env`; SDK `google-genai` (`from google import genai`). `OPENAI_API_KEY` znika z kodu, testów, `.env.example` i dokumentacji.
- Żadna zmiana planu bez `POST /api/proposals/{id}/apply`; terminy zajęć liczy wyłącznie `services/timetable.py`.
- Rodzaje propozycji dokładnie: `create_task`, `update_task`, `delete_task`, `create_event`, `update_event`, `delete_event`, `import_timetable`; statusy `pending` / `applied` / `rejected` / `failed`.
- Komunikaty (dokładnie): brak klucza — „Brak klucza Gemini. Dodaj GEMINI_API_KEY w pliku backend/.env i uruchom aplikację ponownie.”; limit — „Przekroczono limit zapytań darmowego planu Gemini. Spróbuj ponownie za chwilę.”; inny błąd — „Asystent jest chwilowo niedostępny. Spróbuj ponownie.”; powitanie — „Cześć! W czym pomóc przy planie na ten tydzień?”.
- Historia dla modelu: najwyżej 20 ostatnich wiadomości bieżącej rozmowy; pętla narzędzi: najwyżej 5 obrotów.
- Zdjęcia: JPG/PNG/WebP, do 5 MB każde; `week_a` wymagane, `week_b` i `calendar` opcjonalne.
- Testy nigdy nie łączą się z prawdziwym Gemini (atrapa `ChatModel` / `VisionModel`).
- black + flake8 (88), oxlint, LF; UI, dokumentacja, commity, issues i PR-y po polsku; identyfikatory po angielsku; commit kończy się `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- Bez odwołań do zewnętrznych repozytoriów i innych projektów w kodzie, komentarzach, dokumentach, commitach, issues i PR-ach.
- Narzędzia Pythona: `.venv/Scripts/python -m …` z `backend/`. Push, PR, merge, zmiany na GitHubie — po zgodzie użytkownika (zmiana issue #8 jest objęta akceptacją specyfikacji, sekcja 9). Klucza API nie wpisuje nikt poza użytkownikiem.

## Review Focus

1. **Model podaje argumenty narzędzia złego typu lub niekompletne** („90 minut” zamiast 90, brak `title`, nieznane pole, nieznane narzędzie): oczekiwane — błąd wraca do modelu jako wynik narzędzia, brak propozycji, brak 500. Test: Task 4 `test_build_proposal_rejects_bad_arguments`, Task 5 `test_unknown_tool_returns_error_to_model`.
2. **Podwójne kliknięcie „Zatwierdź” albo zatwierdzenie po usunięciu celu**: oczekiwane — drugi `apply` daje 409 bez drugiego zapisu; brak celu → `failed` z komunikatem. Test: Task 4 `test_apply_twice_returns_409`, `test_apply_after_target_deleted_fails`.
3. **Błąd modelu w środku odpowiedzi** (limit po części tekstu): oczekiwane — wiadomość użytkownika zostaje, częściowa odpowiedź zapisana z dopiskiem, zdarzenie `error` z komunikatem o limicie, pole czatu znów aktywne. Test: Task 5 `test_rate_limit_mid_stream_saves_partial_reply`, Task 7 test parsera SSE dla `error`.
4. **Odpowiedź bez tekstu, same wywołania narzędzi**: oczekiwane — wiadomość asystenta zapisana (może być pusta), karty widoczne. Test: Task 5 `test_tool_only_turn_saves_message_with_proposals`.
5. **Zły plik albo zepsuty JSON z odczytu zdjęć**: oczekiwane — 415/413/422 z komunikatem po polsku, brak propozycji. Test: Task 8 `test_import_rejects_wrong_type_and_size`, `test_import_rejects_malformed_model_output`.

## Gałęzie i PR-y

- **PR D — „Dodaj asystenta AI z propozycjami zmian”** (Taski 1–7), gałąź `feature/asystent-ai` (ma już commit specyfikacji; commit planu też tam trafia). Zamyka #8, #9, #10, #11, #12.
- **PR E — „Dodaj odczyt planu zajęć ze zdjęć”** (Taski 8–9), gałąź `feature/import-zdjec` od `feature/asystent-ai`; po squash merge PR D: `git rebase --onto origin/main feature/asystent-ai feature/import-zdjec`. Zamyka #23.

---

### Task 1: Gemini zamiast OpenAI — konfiguracja i dokumentacja

**Files:**
- Modify: `backend/requirements.in` (+ `google-genai` w runtime), `backend/requirements.txt` (pip-compile), `backend/app/config.py`, `backend/.env.example`, `backend/tests/test_config.py`, `README.md`, `CLAUDE.md`, `CONTRIBUTING.md`
- GitHub: issue #8

**Interfaces:**
- Produces: `app.config.GEMINI_API_KEY: str | None` (pusta wartość = `None`), `app.config.GEMINI_MODEL: str` (env `GEMINI_MODEL`, pusta/brak → `"gemini-3.5-flash-lite"`).

- [ ] **Step 1: Testy (`test_config.py`, z istniejącą fixture `reload_config`)** — `test_gemini_api_key_is_read_from_environment` (`"g-test"`), `test_empty_gemini_api_key_is_treated_as_missing` (`""` → `None`), `test_gemini_model_defaults_to_flash_lite` (brak zmiennej → `"gemini-3.5-flash-lite"`), `test_gemini_model_can_be_overridden` (`"gemini-3.6-flash"`). Testy `OPENAI_*` usunięte.
- [ ] **Step 2: FAIL** — `.venv/Scripts/python -m pytest tests/test_config.py -q` → brak `GEMINI_*`.
- [ ] **Step 3: Implementacja** — config; `requirements.in` + `.venv/Scripts/python -m piptools compile requirements.in` + instalacja; `.env.example`: `GEMINI_API_KEY=""` z komentarzem „Klucz z Google AI Studio (darmowy plan)”, `GEMINI_MODEL=""` z komentarzem o domyślnym modelu. README: w „Stack” wiersz „Asystent AI | Google Gemini API (darmowy plan), wywoływanie narzędzi”; w „Szybki start” sekcja „Klucz Gemini” (AI Studio → `GEMINI_API_KEY` w `backend/.env`); akapit „Prywatność”: w darmowym planie Gemini wysyłane treści (wiadomości czatu, plan tygodnia, zdjęcia planu zajęć) mogą być używane przez Google do ulepszania produktów, w płatnym nie — zmiana klucza nie wymaga zmian w kodzie. `CLAUDE.md`, `CONTRIBUTING.md`: `GEMINI_API_KEY` zamiast `OPENAI_API_KEY`, „Klucz Gemini nigdy nie trafia do frontendu”.
- [ ] **Step 4: PASS** — cały zestaw + black + flake8 (`.venv/Scripts/python -m pytest -q && … -m black --check app tests && … -m flake8 app tests`); `git grep -n OPENAI -- . ':!docs/superpowers'` → brak wyników.
- [ ] **Step 5: Issue #8** — tytuł „Endpoint czatu z Gemini i strumieniowaniem (SSE)”; w kryteriach `openai` → `google-genai`, klucz → `GEMINI_API_KEY`.
- [ ] **Step 6: Commit** — „Zastąp OpenAI modelem Gemini w konfiguracji i dokumentacji”.

---

### Task 2: Daty ze strefą czasową odrzucane w API

**Files:**
- Modify: `backend/app/schemas/__init__.py` (typ/validator), `backend/app/schemas/tasks.py`, `backend/app/schemas/events.py`
- Test: `backend/tests/test_naive_datetimes.py`

**Interfaces:**
- Produces: `app.schemas.LocalDateTime` — adnotowany typ datetime odrzucający wartości ze strefą (`tzinfo is not None`) komunikatem „Podaj datę i godzinę bez strefy czasowej”; używany przez wszystkie pola datetime w `TaskCreate`/`TaskUpdate`/`EventCreate`/`EventUpdate` (i później przez narzędzia modelu).

- [ ] **Step 1: Testy** — `test_task_with_utc_deadline_is_rejected` (`"2026-12-05T12:00:00Z"` → 422), `test_event_with_offset_is_rejected` (`"2026-12-03T10:00:00+01:00"` → 422), `test_patch_with_timezone_is_rejected` (PATCH zadania `scheduled_start`/`scheduled_end` ze `Z` → 422), `test_naive_datetime_still_accepted` (bez strefy → 201).
- [ ] **Step 2: FAIL** — obecnie 500 (`TypeError` przy porównaniu) lub 201.
- [ ] **Step 3: Implementacja.**
- [ ] **Step 4: PASS** — cały zestaw + black + flake8.
- [ ] **Step 5: Commit** — „Odrzucaj daty ze strefą czasową w API”.

---

### Task 3: Model danych rozmów i propozycji

**Files:**
- Modify: `backend/app/models.py`
- Create: `backend/alembic/versions/0002_chat_and_proposals.py`
- Test: `backend/tests/test_migrations.py` (rozszerzenie), `backend/tests/test_chat_models.py`

**Interfaces:**
- Produces: modele `Conversation` (`id`, `created_at`), `ChatMessage` (`id`, `conversation_id` FK `ON DELETE CASCADE`, `role` `user`/`assistant` z CHECK, `content` text, `created_at`), `Proposal` (pola dokładnie jak w sekcji 5 specyfikacji; `conversation_id` i `message_id` nullable, FK `ON DELETE CASCADE`; `payload` tekst JSON; CHECK dla `kind` i `status`; `status` domyślnie `pending`).

- [ ] **Step 1: Testy** — w `test_migrations_create_all_tables` oczekiwany zbiór tabel rozszerzony o `conversations`, `chat_messages`, `proposals`; `test_deleting_conversation_removes_messages_and_proposals`; `test_proposal_status_check_rejects_unknown_value` (`IntegrityError`).
- [ ] **Step 2: FAIL → Step 3: model + migracja 0002 (ręcznie, odwracalna) → Step 4: PASS** (cały zestaw + black + flake8).
- [ ] **Step 5: Commit** — „Dodaj tabele rozmów i propozycji zmian”.

---

### Task 4: Propozycje — walidacja, zatwierdzanie, odrzucanie

**Files:**
- Create: `backend/app/services/plan_changes.py`, `backend/app/services/proposals.py`, `backend/app/schemas/proposals.py`, `backend/app/routers/proposals.py`
- Modify: `backend/app/routers/tasks.py`, `backend/app/routers/events.py` (korzystają z `plan_changes`), `backend/app/main.py`
- Test: `backend/tests/test_proposals.py`

**Interfaces:**
- Consumes: schematy i `merge_patch` z części 1, `LocalDateTime` (Task 2), modele (Task 3).
- Produces:
  - `plan_changes.py` (bez `commit`, tylko `flush`): `create_task(db, data: TaskCreate) -> Task`, `update_task(db, task: Task, patch: TaskUpdate) -> Task`, `delete_task(db, task: Task) -> None`, `create_event(db, data: EventCreate) -> Event`, `update_event(db, event: Event, patch: EventUpdate) -> Event` (odłącza termin z reguły tylko przy zmianie), `delete_event(db, event: Event) -> None` (termin z reguły → `is_cancelled`). Routery REST wołają je i robią `commit`; zachowanie REST bez zmian (istniejące testy przechodzą).
  - `proposals.py`: `class ProposalError(Exception)` (komunikat po polsku w `str(e)`); `build_proposal(db, kind: str, args: dict) -> tuple[dict, int | None, str]` → `(payload, target_id, summary)` albo `ProposalError` (walidacja schematem Create/Update + `merge_patch` dla zmian, istnienie celu, nieznany rodzaj); `create_proposal(db, *, conversation_id, message_id, kind, args) -> Proposal`; `apply_proposal(db, proposal: Proposal, override_payload: dict | None = None) -> Proposal`; `reject_proposal(db, proposal) -> Proposal`; `summarize(kind, payload, target) -> str`.
  - `ProposalRead` (`id`, `kind`, `target_id`, `summary`, `status`, `error`, `payload` jako obiekt).
  - `POST /api/proposals/{id}/apply` (opcjonalne body `{"payload": {...}}` — dozwolone tylko dla `import_timetable`, w tym tasku zwraca 422 dla innych), `POST /api/proposals/{id}/reject`; nieistniejąca → 404; nie-`pending` → 409 (`"Ta propozycja została już rozpatrzona"`).
  - Formaty `summary` (dokładnie, dni skrócone pon/wt/śr/czw/pt/sob/nd, priorytety niski/średni/wysoki):
    - zadanie zaplanowane: `"Algebra – powtórka · śr 3.12, 16:00–17:30 · wysoki"`;
    - zadanie niezaplanowane: `"Przeczytać rozdział 3 · termin sob 5.12 12:00 · 45 min"` (bez terminu: `"… · 45 min"`);
    - wydarzenie: `"Kolokwium · czw 3.12, 10:00–11:30"`;
    - zmiana: `"Sprawozdanie z fizyki: pt 4.12 14:00 → czw 3.12 18:00"` dla przesunięcia, inaczej `"<tytuł>: <lista zmienionych pól po polsku>"`;
    - usunięcie: `"<tytuł> · <data i godzina jak wyżej>"`.

- [ ] **Step 1: Testy** — `test_build_task_proposal_creates_pending_row_and_summary` (summary jak wyżej); `test_build_proposal_rejects_bad_arguments` (parametryzowany: `estimated_minutes="90 minut"`, brak `title`, nieznane pole, data ze strefą, koniec przed początkiem → `ProposalError`, brak wiersza); `test_update_proposal_for_missing_task_is_rejected`; `test_apply_create_task_creates_task` (status `applied`, zadanie istnieje); `test_apply_update_event_detaches_series_occurrence` (fixture `class_occurrence`); `test_apply_delete_event_cancels_series_occurrence`; `test_apply_twice_returns_409` (drugi `apply` → 409, jedno zadanie); `test_apply_after_target_deleted_fails` (status `failed`, `error` po polsku, nic nie zmienione); `test_reject_marks_rejected`. Zachowanie REST po przeniesieniu logiki do `plan_changes.py` potwierdzają istniejące `test_tasks_api.py` i `test_events_api.py` (bez zmian w testach).
- [ ] **Step 2: FAIL → Step 3: implementacja → Step 4: PASS** (cały zestaw + black + flake8).
- [ ] **Step 5: Commit** — „Dodaj propozycje zmian planu z zatwierdzaniem”.

---

### Task 5: Asystent — klient modelu i pętla narzędzi

**Files:**
- Create: `backend/app/services/llm.py`, `backend/app/services/gemini_client.py`, `backend/app/services/assistant.py`
- Test: `backend/tests/fakes.py` (atrapa modelu), `backend/tests/test_assistant.py`

**Interfaces:**
- Consumes: `create_proposal`, `ProposalError` (Task 4), modele (Task 3), `GEMINI_*` (Task 1).
- Produces:
  - `llm.py` (neutralne wobec dostawcy): `@dataclass TextDelta(text: str)`, `@dataclass ToolCall(id: str, name: str, args: dict)`, `@dataclass ToolSpec(name: str, description: str, parameters: dict)` (JSON Schema), wiadomości jako słowniki `{"role": "user"|"assistant", "text": str}`, `{"role": "assistant", "tool_calls": [ToolCall]}`, `{"role": "tool", "id": str, "name": str, "result": dict}`; `class ChatModel(Protocol): def stream(self, *, system: str, messages: list[dict], tools: list[ToolSpec]) -> Iterator[TextDelta | ToolCall]`; wyjątki `ModelNotConfigured`, `ModelRateLimited`, `ModelUnavailable`.
  - `gemini_client.py`: `GeminiChatModel(api_key: str, model: str)` implementujący `ChatModel` na `google-genai` (ręczne wywoływanie funkcji, strumień; mapowanie 429 → `ModelRateLimited`, inne błędy → `ModelUnavailable`); `get_chat_model() -> ChatModel` (bez klucza → `ModelNotConfigured`).
  - `assistant.py`: `TOOLS: list[ToolSpec]` (8 narzędzi z sekcji 6.4 specyfikacji, parametry jak pola schematów); `build_context(db, now: datetime) -> str` (sekcja 6.2); `SYSTEM_RULES: str` (zasady z sekcji 6.3, po polsku); `run_turn(db, model: ChatModel, user_text: str, now: datetime) -> Iterator[dict]` — zdarzenia `{"type": "text", "text"}`, `{"type": "proposal", "proposal": ProposalRead}`, `{"type": "done", "message_id"}`, `{"type": "error", "message"}`; zapisuje wiadomość użytkownika na starcie, wiadomość asystenta na końcu (także przy błędzie: częściowy tekst + `"\n\n(Odpowiedź przerwana.)"`); historia: ostatnie 20 wiadomości z dopiskami wyników propozycji (`"[propozycja: <summary> — zatwierdzona|odrzucona|nieudana|oczekuje]"`); limit 5 obrotów, po przekroczeniu tekst „Nie udało mi się dokończyć — spróbuj sformułować prośbę inaczej.”.
  - `tests/fakes.py`: `FakeChatModel(script: list[list[TextDelta | ToolCall | Exception]])` — kolejne listy na kolejne wywołania `stream`; zapisuje otrzymane `messages`/`tools` do asercji.

- [ ] **Step 1: Testy** — `test_text_only_turn_streams_and_saves_reply`; `test_propose_tool_creates_proposal_event` (wywołanie `propose_create_task` → zdarzenie `proposal`, wiersz `pending` z `message_id` wiadomości asystenta); `test_invalid_proposal_returns_error_to_model` (drugie wywołanie `stream` dostaje wynik narzędzia z komunikatem błędu, brak wiersza); `test_unknown_tool_returns_error_to_model`; `test_read_tools_return_plan_data` (`list_tasks` zwraca zadania z `id`); `test_tool_only_turn_saves_message_with_proposals`; `test_loop_stops_after_five_rounds`; `test_rate_limit_mid_stream_saves_partial_reply` (TextDelta, potem `ModelRateLimited` → zdarzenie `error` z komunikatem o limicie, zapis częściowej odpowiedzi z dopiskiem); `test_history_is_limited_to_20_messages_with_proposal_outcomes`; `test_context_contains_date_week_label_and_ids` (`build_context` dla 2026-12-02 12:00 zawiera „2026-12-02”, „środa”, etykietę tygodnia i `id` zadań).
- [ ] **Step 2: FAIL → Step 3: implementacja → Step 4: PASS** (cały zestaw + black + flake8).
- [ ] **Step 5: Commit** — „Dodaj pętlę asystenta z narzędziami i klientem Gemini”.

---

### Task 6: API czatu ze strumieniem SSE

**Files:**
- Create: `backend/app/schemas/chat.py`, `backend/app/routers/chat.py`
- Modify: `backend/app/main.py`
- Test: `backend/tests/test_chat_api.py`

**Interfaces:**
- Consumes: `run_turn`, `get_chat_model`, wyjątki (Task 5); `ProposalRead` (Task 4).
- Produces:
  - `GET /api/chat` → `{"configured": bool, "conversation_id": int, "messages": [{"id", "role", "content", "created_at", "proposals": [ProposalRead]}]}` (tworzy rozmowę, jeśli brak).
  - `POST /api/chat/new` → `{"conversation_id": int}`.
  - `POST /api/chat/messages` (`{"content": str}`, niepuste po `strip()`, inaczej 422) → `text/event-stream`; każde zdarzenie: `event: <type>\ndata: <JSON>\n\n` (typy z `run_turn`); brak klucza → 503 z komunikatem o kluczu (przed otwarciem strumienia).
  - Zależność `get_chat_model` nadpisywana w testach (`app.dependency_overrides`).

- [ ] **Step 1: Testy** — `test_get_chat_creates_conversation`; `test_post_message_streams_events` (atrapa: tekst + propozycja → w treści odpowiedzi kolejno `event: text`, `event: proposal`, `event: done`); `test_post_message_without_key_returns_503` (komunikat dokładny); `test_blank_message_rejected`; `test_new_conversation_starts_empty_history`; `test_history_returns_proposals_with_status` (po `apply` status `applied` w `GET /api/chat`).
- [ ] **Step 2: FAIL → Step 3: implementacja → Step 4: PASS** (cały zestaw + black + flake8).
- [ ] **Step 5: Commit** — „Dodaj API czatu ze strumieniowaniem”.

---

### Task 7: Czat w interfejsie

**Files:**
- Create: `frontend/src/lib/sse.js`, `frontend/src/lib/sse.test.js`, `frontend/src/lib/proposals.js`, `frontend/src/lib/proposals.test.js`, `frontend/src/components/ProposalCard.jsx`
- Modify: `frontend/src/components/ChatCard.jsx`, `frontend/src/pages/PlanPage.jsx` (przekazuje `refresh`)

**Interfaces:**
- Consumes: API z Tasków 4 i 6; `saveErrorMessage` (część 1).
- Produces:
  - `sse.js`: `parseSseChunk(buffer: string) -> { events: Array<{type, data}>, rest: string }` (obsługa zdarzeń rozciętych między fragmentami); `streamChat(content, { onEvent, signal }) -> Promise<void>` (fetch `POST /api/chat/messages`, czytanie `body.getReader()`; 503 → zdarzenie `error` z `detail`; błąd sieci → „Brak połączenia z aplikacją”).
  - `proposals.js`: `proposalTitle(kind, payload) -> string` — prefiksy dokładnie: `create_task` „➕ Nowe zadanie”, `create_event` „➕ Nowe wydarzenie”, `update_*` „↔ Przesuń” gdy zmieniają się tylko daty/godziny, inaczej „✎ Zmień”, `delete_task`/`delete_event` „🗑 Usuń”, `delete_event` dla terminu zajęć „🚫 Odwołaj termin”; `statusLabel(status, error)` → „✓ Zatwierdzono” / „✗ Odrzucono” / „⚠ Nie udało się: <error>”.
  - `ChatCard({ onPlanChanged })`: nagłówek „Asystent”, podpis „AI · Gemini”, przycisk „Nowa rozmowa”; lista wiadomości (tekst z zachowanymi akapitami i listami), powitanie w pustej rozmowie, „Asystent pisze…”, karty `ProposalCard` z „Odrzuć” / „Zatwierdź”, „Zatwierdź wszystkie” przy ≥ 2 oczekujących w wiadomości; po `apply` → `onPlanChanged()`; pole „Napisz do asystenta…” (Enter wysyła, nieaktywne w trakcie); bez klucza (`configured: false` lub 503) — komunikat o kluczu zamiast pola.

- [ ] **Step 1: Testy** — `sse.test.js`: dwa zdarzenia w jednym fragmencie; zdarzenie rozcięte na dwa fragmenty; zdarzenie `error` z polskim komunikatem; `proposals.test.js`: każdy prefiks, przesunięcie vs zmiana, odwołanie terminu zajęć, etykiety statusów.
- [ ] **Step 2: FAIL → Step 3: implementacja → Step 4:** `npm test && npm run lint && npm run build`.
- [ ] **Step 5: Commit** — „Dodaj czat z asystentem i karty propozycji”.
- [ ] **Step 6: Ręcznie (kontroler)** — bez klucza: komunikat o kluczu; z kluczem (jeśli użytkownik go dodał): rozmowa o planie, „dodaj powtórkę z algebry w środę o 16 na półtorej godziny” → karta → zatwierdzenie → zadanie w kalendarzu; przesunięcie, usunięcie, odrzucenie, „Nowa rozmowa”, historia po ponownym uruchomieniu. Przy pierwszym uruchomieniu z kluczem: sprawdzić, że domyślny model obsługuje narzędzia, zdjęcia i JSON w darmowym planie; jeśli nie — zmiana domyślnego `GEMINI_MODEL` (Task 1) z notatką w README.
- [ ] **Step 7: PR D (po zgodzie użytkownika)** — push `feature/asystent-ai`, `gh pr create` (`Closes #8` … `#12`), CI zielone, merge squash po zgodzie.

---

### Task 8: Odczyt planu ze zdjęć — backend

**Files:**
- Create: `backend/app/services/timetable_import.py`, `backend/app/schemas/timetable_import.py`, `backend/app/routers/timetable_import.py`
- Modify: `backend/app/services/gemini_client.py` (wywołanie ze zdjęciami i schematem JSON), `backend/app/services/llm.py` (`VisionModel`), `backend/app/services/proposals.py` (`apply` dla `import_timetable`), `backend/app/routers/semester.py` (blokada przeniesiona do usług), `backend/app/main.py`
- Test: `backend/tests/test_timetable_import.py`, `backend/tests/fakes.py` (+ `FakeVisionModel(result: dict | Exception)` zapisujący otrzymane zdjęcia i schemat)

**Interfaces:**
- Consumes: modele i `regenerate_occurrences`/`sync_week_labels` (część 1), `default_week_labels`, `create_proposal`/`apply_proposal` (Task 4), `ModelNotConfigured`/`ModelRateLimited`/`ModelUnavailable` (Task 5).
- Produces:
  - `llm.py`: `class VisionModel(Protocol): def extract_json(self, *, prompt: str, images: list[tuple[bytes, str]], schema: dict) -> dict`; `gemini_client.GeminiVisionModel` + `get_vision_model()`.
  - `app/services/regeneration.py` (albo nowy `app/services/locks.py`): `TIMETABLE_LOCK = threading.Lock()` — używany przez router planu zajęć i import.
  - `timetable_import.py`: `IMPORT_SCHEMA: dict` (pola z sekcji 7.2 specyfikacji); `merge_classes(week_a: list[dict], week_b: list[dict] | None) -> list[dict]` (identyczne po `subject`, `form`, `weekday`, `start_time`, `end_time`, `room` → `"AB"`; tylko A → `"A"`; tylko B → `"B"`; bez B → wszystkie `"AB"`); `build_draft(raw: dict, has_week_b: bool) -> dict` (`{"semester", "week_labels", "exceptions", "classes", "warnings"}`; błędne pozycje zostają z `uncertain: true` i opisem w `warnings`); `replace_timetable(db, draft: dict) -> int` (w jednej transakcji pod `TIMETABLE_LOCK`: usuwa wyjątki, zajęcia, tygodnie; zapisuje semestr, tygodnie ze szkicu i domyślne dla brakujących, wyjątki, zajęcia; `sync_week_labels`, `regenerate_occurrences`; ręczne wydarzenia i zadania nietknięte; zwraca liczbę terminów).
  - `POST /api/timetable-import` (multipart `week_a`, `week_b?`, `calendar?`) → 201 `{"proposal_id": int, "draft": {...}}`; zły typ → 415 „Dozwolone formaty: JPG, PNG, WebP”; > 5 MB → 413 „Zdjęcie jest większe niż 5 MB”; zły JSON modelu → 422 „Nie udało się odczytać planu ze zdjęć. Spróbuj wyraźniejszego zdjęcia.”; brak klucza → 503; limit → 429 (komunikaty z Global Constraints).
  - `apply_proposal` dla `import_timetable`: `override_payload` (poprawiony szkic) walidowany (semestr z datami wymagany, enumy, godziny; błąd → 422), potem `replace_timetable`; odpowiedź zawiera `occurrences`.

- [ ] **Step 1: Testy** (atrapa `FakeVisionModel` zwracająca słownik albo zepsute dane) — `test_merge_classes_marks_ab_a_and_b`; `test_merge_without_week_b_marks_all_ab`; `test_build_draft_keeps_invalid_items_with_warning`; `test_import_creates_pending_proposal_with_draft`; `test_import_rejects_wrong_type_and_size`; `test_import_rejects_malformed_model_output`; `test_import_without_key_returns_503`; `test_apply_import_replaces_timetable_and_keeps_manual_items` (istniejący plan zajęć + ręczne wydarzenie i zadanie → po zatwierdzeniu nowe zajęcia, stare usunięte, ręczne zostają, poprawna liczba terminów); `test_apply_import_requires_semester_dates` (422).
- [ ] **Step 2: FAIL → Step 3: implementacja → Step 4: PASS** (cały zestaw + black + flake8).
- [ ] **Step 5: Commit** — „Dodaj odczyt planu zajęć ze zdjęć w backendzie”.

---

### Task 9: Odczyt planu ze zdjęć — interfejs

**Files:**
- Create: `frontend/src/lib/importDraft.js`, `frontend/src/lib/importDraft.test.js`, `frontend/src/components/timetable/ImportPhotosModal.jsx`, `frontend/src/components/timetable/ImportReview.jsx`
- Modify: `frontend/src/pages/TimetablePage.jsx`

**Interfaces:**
- Consumes: `POST /api/timetable-import`, `POST /api/proposals/{id}/apply` z `{"payload": draft}` (Task 8); sekcje planu zajęć i etykiety z części 1.
- Produces:
  - `importDraft.js`: `validateImportFile(file) -> string | null` (typ i rozmiar, komunikaty jak w Task 8); `draftWarnings(draft) -> number` (liczba pozycji ⚠); `draftToPayload(draft) -> dict` (godziny `HH:MM` → `HH:MM:SS`, puste pola → `null`).
  - Przycisk „📷 Wczytaj ze zdjęć” aktywny → `ImportPhotosModal` (pola „Plan tygodnia A” — wymagane, „Plan tygodnia B”, „Kalendarz akademicki”; przycisk „Odczytaj”; w trakcie „Odczytuję zdjęcia… to może potrwać kilkanaście sekund”) → `ImportReview` zamiast zwykłych sekcji: baner „Obecny plan zajęć zostanie zastąpiony.”, edytowalny szkic (semestr, tygodnie A/B, wyjątki, zajęcia — te same kontrolki co sekcje 1–4, na stanie lokalnym), pozycje ⚠ wyróżnione, „Anuluj” i „Zatwierdź plan” → po sukcesie powrót do zwykłego widoku z komunikatem `formatOccurrences`.

- [ ] **Step 1: Testy** — `validateImportFile` (PDF → komunikat typu; 6 MB → komunikat rozmiaru; PNG 1 MB → `null`); `draftToPayload` (godziny, puste pola); `draftWarnings`.
- [ ] **Step 2: FAIL → Step 3: implementacja → Step 4:** `npm test && npm run lint && npm run build`.
- [ ] **Step 5: Commit** — „Dodaj wczytywanie planu zajęć ze zdjęć w interfejsie”.
- [ ] **Step 6: Ręcznie (kontroler, z kluczem użytkownika)** — zdjęcia przykładowego planu A/B i kalendarza → szkic → poprawka jednej pozycji → „Zatwierdź plan” → plan zajęć zastąpiony, ręczne wydarzenia zostały; bez klucza → komunikat o kluczu.
- [ ] **Step 7: PR E (po zgodzie użytkownika)** — rebase po merge PR D, push `feature/import-zdjec`, `gh pr create` (`Closes #23`), CI zielone, merge squash po zgodzie.
