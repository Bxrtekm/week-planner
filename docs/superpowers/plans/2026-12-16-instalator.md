# Instalator — plan implementacji

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** `npm run package` buduje instalator Windows z działającą aplikacją.

**Architecture:** electron-builder w `electron/`, spakowany backend jako `extraResources`; funkcje pomocnicze bez zależności od Electrona, testowane `node --test`.

**Tech Stack:** electron-builder (NSIS), PyInstaller, Electron, node:test.

**Spec:** `docs/superpowers/specs/2026-12-16-instalator-design.md`

## Global Constraints

- Teksty po polsku, LF; klucza nie wypisujemy w konsoli ani w dzienniku.

## Review Focus

1. **Zmienne systemowe** (`DATABASE_URL`, `GEMINI_API_KEY`) nie zmieniają bazy ani klucza. Test: Task 1.
2. **Inne wpisy w `backend/.env`** nie trafiają do paczki. Test: Task 1.
3. **Ponowna instalacja przy działającej aplikacji**: backend nie blokuje plików. Próba: Task 2.
4. **Katalog z polskimi znakami lub spacją** w nazwie użytkownika: start i dziennik działają. Próba: Task 2.
5. **Drugie uruchomienie w trakcie startu pierwszego** nie tworzy drugiego backendu. Próba: Task 2.

### Task 1: Środowisko, dziennik i klucz w paczce

**Files:** `electron/backend.js`, `electron/backend.test.js`, `electron/main.js`, `scripts/package-env.js` (+ test), `scripts/package-backend.js`, `backend/week-planner-backend.spec`, `package.json`.

**Interfaces:** Produces `packagedEnv(base, { port, dataDir })`, `openLog(dataDir)`, `packageEnv(text)` → `{ content, hasKey }`.

- [ ] Testy → FAIL → implementacja → PASS → commit.

### Task 2: Instalator

**Files:** `electron/package.json`, `electron/assets/icon.*`, `README.md`.

- [ ] Konfiguracja, ikona, budowanie, próba według spec, commit.
