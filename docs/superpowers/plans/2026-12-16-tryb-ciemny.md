# Tryb ciemny — plan implementacji

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Motyw jasny/ciemny/systemowy zapamiętany w bazie.

**Architecture:** Kolumna `preferences.theme` z osobnym endpointem; `lib/theme.js` ustawia `data-theme` na `<html>`; kolory przez tokeny CSS i wariant `dark:`.

**Tech Stack:** Alembic, FastAPI, Tailwind 4, React 19, Vitest.

**Spec:** `docs/superpowers/specs/2026-12-16-tryb-ciemny-design.md`

## Global Constraints

- Teksty jak w spec; black + flake8 (88), oxlint, LF; kontrast tekstu ≥ 4,5:1.

## Review Focus

1. **Istniejąca baza z preferencjami** po migracji ma `system` i niezmienione godziny. Test: Task 1.
2. **Zapis godzin nauki nie zmienia motywu i odwrotnie.** Test: Task 1.
3. **Zmiana motywu systemu w trakcie działania** działa przy „Systemowy”, a po wyborze jawnego motywu nie. Test: Task 2.
4. **Backend nie odpowiada przy starcie**: aplikacja i tak się wyświetla. Test: Task 2.
5. **Pola daty i godziny, listy, okna dialogowe i import ze zdjęć** czytelne w ciemnym. Pomiar i zrzuty: Task 3.

### Task 1: Zapis motywu w backendzie

**Files:** `backend/alembic/versions/0004_preferences_theme.py`, `models.py`, `schemas/preferences.py`, `routers/preferences.py`, `tests/test_preferences.py`, `tests/test_migrations.py`.

**Interfaces:** Produces `GET`/`PUT /api/preferences/theme` ↔ `{"theme": "light"|"dark"|"system"}`; inna wartość → 422.

- [ ] Testy → FAIL → implementacja → PASS → commit.

### Task 2: Wybór motywu we frontendzie

**Files:** `frontend/src/lib/theme.js` (+ test), `main.jsx`, `pages/SettingsPage.jsx`.

**Interfaces:** Produces `resolveTheme(choice, systemDark)`, `applyTheme(choice)`, `loadTheme(fetchTheme, timeoutMs)`.

- [ ] Testy → FAIL → implementacja → PASS → commit.

### Task 3: Kolory ciemnego motywu

**Files:** `styles.css`, `components/**`, `lib/labels.js`, `electron/main.js`.

- [ ] Tokeny i warianty, pomiar kontrastu w przeglądarce na wszystkich ekranach i oknach w obu motywach, zrzuty. Commit.
