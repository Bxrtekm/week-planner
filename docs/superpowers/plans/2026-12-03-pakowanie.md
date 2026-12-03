# Próbne pakowanie backendu — plan implementacji

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Electron w trybie produkcyjnym uruchamia backend spakowany PyInstallerem na wolnym porcie z bazą w `userData` i pokazuje frontend serwowany przez ten backend.

**Architecture:** Backend montuje `frontend/dist` pod `/` (po routerach `/api`, z JSON 404 dla nieznanych `/api/...`). PyInstaller w trybie `onedir` pakuje `run.py` z migracjami i frontendem. `electron/backend.js` dostaje drugi sposób uruchomienia (plik `.exe` + wolny port), wybierany w `main.js`.

**Tech Stack:** FastAPI `StaticFiles`, PyInstaller, Electron 45 (`net`, `child_process`).

**Spec:** `docs/superpowers/specs/2026-12-03-pakowanie-design.md`

## Global Constraints

- Wszystkie endpointy pod `/api`; host `127.0.0.1`; port backendu z `BACKEND_PORT` (domyślnie 8000).
- Teksty dla użytkownika, komentarze, commity po polsku; identyfikatory po angielsku.
- black + flake8 (`max-line-length = 88`) dla `app tests`; końce linii LF.
- PyInstaller tylko w `backend/requirements-build.in` → `requirements-build.txt`; CI go nie instaluje.
- Wynik budowania: `backend/dist/week-planner-backend/week-planner-backend.exe` (ignorowany przez git).
- `npm run dev` działa bez zmian.

## Review Focus

1. **Nieznany adres `/api/...` przy zamontowanym frontendzie**: ma zwrócić JSON 404, nie `index.html` ani tekst. Test: Task 1 `test_unknown_api_path_is_json_404`.
2. **Brak zbudowanego `frontend/dist` (zwykła praca deweloperska)**: montaż pominięty, `/` → 404, API działa. Test: Task 1 `test_missing_dist_is_not_mounted`.
3. **Zamknięcie okna w trybie produkcyjnym**: proces `week-planner-backend.exe` kończy się, nie zostaje osierocony. Sprawdzenie ręczne: Task 3 Step 4.
4. **Brak pliku `.exe`**: okno błędu z poleceniem `npm run package:backend`, kod wyjścia 1. Sprawdzenie ręczne: Task 3 Step 4.
5. **Baza w `userData`, nie w katalogu programu**: plik `week_planner.db` powstaje w `app.getPath('userData')`. Sprawdzenie ręczne: Task 3 Step 4.

---

### Task 1: Backend serwuje zbudowany frontend

**Files:**
- Create: `backend/app/frontend.py`, `backend/run.py`, `backend/tests/test_frontend.py`
- Modify: `backend/app/config.py`, `backend/app/main.py`, `backend/tests/test_config.py`

**Interfaces:**
- Produces: `config.FRONTEND_DIST: Path` (zmienna `FRONTEND_DIST`; w trybie spakowanym `Path(sys._MEIPASS) / "frontend_dist"`, inaczej `BACKEND_DIR.parent / "frontend" / "dist"`), `config.BACKEND_PORT: int`, `frontend.mount_frontend(app: FastAPI, dist: Path) -> bool`, `backend/run.py` (`python run.py` startuje uvicorn z obiektem `app.main.app`).

- [ ] **Step 1: Testy** w `tests/test_frontend.py` na świeżym `FastAPI()` z `health.router` pod `/api` i katalogiem `tmp_path` (`index.html` z `<p>Week Planner</p>`, `assets/app.js`):
  - `test_index_served_at_root`: `GET /` → 200, treść zawiera `Week Planner`;
  - `test_asset_served`: `GET /assets/app.js` → 200;
  - `test_api_still_works`: `GET /api/health` → 200, `json()["app"] == "week-planner"`;
  - `test_unknown_api_path_is_json_404`: `GET /api/nie-ma` → 404, `json()` ma `detail`;
  - `test_missing_dist_is_not_mounted`: katalog bez `index.html` → `mount_frontend` zwraca `False`, `GET /` → 404.
  - W `test_config.py`: `FRONTEND_DIST` z ustawionej zmiennej środowiskowej (wzorem istniejących testów `DATA_DIR`).
- [ ] **Step 2:** `.venv/Scripts/python -m pytest tests/test_frontend.py tests/test_config.py -q` → FAIL (brak modułu `app.frontend` / atrybutu).
- [ ] **Step 3:** `mount_frontend`: gdy `dist / "index.html"` nie istnieje → `False`. W przeciwnym razie trasa `api_route("/api/{path:path}", methods=[wszystkie])` rzucająca `HTTPException(404, "Nie znaleziono")`, potem `app.mount("/", StaticFiles(directory=dist, html=True))` → `True`. `main.py` wywołuje ją po wszystkich routerach z `config.FRONTEND_DIST`. `run.py`: `uvicorn.run(app, host="127.0.0.1", port=config.BACKEND_PORT)`.
- [ ] **Step 4:** pełny `pytest -q`, `black --check app tests run.py`, `flake8 app tests run.py` → zielone.
- [ ] **Step 5:** commit „Serwuj zbudowany frontend z backendu”.

### Task 2: Pakowanie PyInstallerem

**Files:**
- Create: `backend/requirements-build.in`, `backend/requirements-build.txt`, `backend/week-planner-backend.spec`, `scripts/package-backend.js`
- Modify: `package.json` (skrypt `package:backend`)

**Interfaces:**
- Consumes: `backend/run.py`, `config.FRONTEND_DIST` (Task 1).
- Produces: `npm run package:backend` → `backend/dist/week-planner-backend/week-planner-backend.exe`.

- [ ] **Step 1:** `requirements-build.in`: `-c requirements.txt` i `pyinstaller`; `pip-compile requirements-build.in`; instalacja w `.venv`.
- [ ] **Step 2:** `.spec`: `Analysis(["run.py"], datas=[("alembic", "alembic"), ("alembic.ini", "."), ("../frontend/dist", "frontend_dist")], hiddenimports=collect_submodules("app"))`, `EXE(..., name="week-planner-backend", console=True)`, `COLLECT(..., name="week-planner-backend")`.
- [ ] **Step 3:** `scripts/package-backend.js`: Python z `backend/.venv` (Windows `Scripts/python.exe`, inaczej `bin/python`), `-m PyInstaller --noconfirm --clean week-planner-backend.spec` z `cwd: backend`, `stdio: inherit`, kod wyjścia przekazany dalej; brak `.venv` → komunikat jak w `electron/backend.js` i kod 1. `package.json`: `"package:backend": "npm run build && node scripts/package-backend.js"`.
- [ ] **Step 4:** `npm run package:backend` → plik `.exe` istnieje. Uruchomienie z `BACKEND_PORT=8765`, `DATA_DIR=<scratch>`: `GET /api/health` → `week-planner`, `GET /` → HTML, plik bazy w `<scratch>`. Zanotować rozmiar katalogu, czas budowania i startu, ostrzeżenia.
- [ ] **Step 5:** commit „Dodaj pakowanie backendu PyInstallerem”.

### Task 3: Electron uruchamia spakowany backend

**Files:**
- Modify: `electron/backend.js`, `electron/main.js`, `electron/package.json`, `README.md`

**Interfaces:**
- Consumes: ścieżka `.exe` z Task 2.
- Produces: `findFreePort(): Promise<number>`; `ensureBackend({ port, backendDir })` (bez zmian) i `startPackagedBackend({ port, executable, dataDir }): Promise<void>` — oba korzystają ze wspólnego uruchomienia procesu i czekania na `/api/health`; `stopBackend()` bez zmian.

- [ ] **Step 1:** `backend.js`: wydzielić spawn + ogon stderr + oczekiwanie do `launch(command, args, options)`; `startPackagedBackend` sprawdza istnienie pliku (brak → `Error('Nie znaleziono spakowanego backendu — uruchom npm run package:backend.')`) i uruchamia go z `env: { ...process.env, BACKEND_PORT, DATA_DIR, PYTHONIOENCODING: 'utf-8' }`; `findFreePort` przez `net.createServer().listen(0, '127.0.0.1')`.
- [ ] **Step 2:** `main.js`: `production = app.isPackaged || process.argv.includes('--prod')`. Produkcyjnie: port z `findFreePort`, `executable = backend/dist/week-planner-backend/week-planner-backend.exe`, `dataDir = app.getPath('userData')`, okno `http://127.0.0.1:<port>/`. Deweloperski bez zmian. `electron/package.json`: `"start:prod": "electron . --prod"`.
- [ ] **Step 3:** README: sekcja „Próbne pakowanie” (`npm run package:backend`, `npm run start:prod -w electron`, gdzie jest baza, brak klucza Gemini w tym trybie).
- [ ] **Step 4:** Ręcznie: `npm run start:prod -w electron` → okno z aplikacją; dodanie zadania i plan dnia działają; `week_planner.db` w `userData`; po zamknięciu okna brak procesu `week-planner-backend.exe`; bez katalogu `dist` → okno błędu z poleceniem i kod 1; `npm run dev` działa jak wcześniej. `npm test`, `npm run lint` zielone.
- [ ] **Step 5:** commit „Uruchamiaj spakowany backend z Electrona”.
