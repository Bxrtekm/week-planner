# Błędy modelu i limit wiadomości — plan implementacji

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Czytelne komunikaty błędów Gemini i lokalny limit wiadomości do asystenta.

**Architecture:** Nowe podklasy `ModelError` i rozszerzone `map_error`; usługa `chat_limit` licząca wiadomości w bazie, wołana w `POST /api/chat/messages` przed strumieniem.

**Tech Stack:** FastAPI, SQLAlchemy, google-genai (`httpx2`), React.

**Spec:** `docs/superpowers/specs/2026-12-16-bledy-modelu-design.md`

## Global Constraints

- Komunikaty dokładnie jak w spec; black + flake8 (88), oxlint, LF; testy bez prawdziwego klucza i bez sieci.

## Review Focus

1. **Błąd sieci w trakcie strumienia** daje komunikat o sieci i zachowuje część odpowiedzi. Test: Task 1.
2. **HTTP 400 niezwiązane z kluczem** nie może twierdzić, że klucz jest zły. Test: Task 1.
3. **Tura z samą propozycją** nie dostaje komunikatu o pustej odpowiedzi. Test: istniejący `test_tool_only_turn_saves_message_with_proposals`.
4. **Wiadomość odrzucona przez limit** nie jest zapisana i nie znika z pola. Test: Task 2, pole sprawdzane ręcznie.
5. **Granice okna** (60 s, północ) i odpowiedzi asystenta nie wliczają się błędnie. Test: Task 2.

### Task 1: Komunikaty błędów i pusta odpowiedź

**Files:** Modify `backend/app/services/llm.py`, `gemini_client.py`, `assistant.py`; testy `test_gemini_client.py`, `test_assistant.py`.

**Interfaces:** Produces `ModelOffline`, `ModelTimeout`, `ModelKeyRejected` (podklasy `ModelError`), `assistant.EMPTY_REPLY_TEXT`.

- [ ] Testy mapowania każdego wiersza tabeli, błędu w środku strumienia i pustej tury → FAIL → implementacja → PASS → commit.

### Task 2: Limit wiadomości

**Files:** Create `backend/app/services/chat_limit.py`, `backend/tests/test_chat_limit.py`; Modify `backend/app/routers/chat.py`, `frontend/src/components/ChatCard.jsx`, `README.md`.

**Interfaces:** Produces `check_chat_limit(db, now) -> None`, rzuca `ChatLimitExceeded` z komunikatem.

- [ ] Testy granic, zliczania między rozmowami i HTTP 429 bez zapisu → FAIL → implementacja → PASS.
- [ ] ChatCard: po błędzie z `status` (odrzucenie przed zapisem) wraca wpisany tekst. Sprawdzenie w aplikacji. Commit.
