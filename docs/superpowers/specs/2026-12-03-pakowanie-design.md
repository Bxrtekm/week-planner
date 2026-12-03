# Próbne pakowanie backendu (PyInstaller) — projekt

Issue: #16 (ryzyko z planu realizacji: problemy z pakowaniem mają wyjść przed Tygodniem 5).
Instalator (electron-builder) zostaje w #21, sposób podania klucza Gemini w #19.

## Cel

Sprawdzić na Windows, że aplikacja działa bez Pythona, `.venv` i Vite: Electron
uruchamia spakowany backend na wolnym porcie z bazą w `userData`, a okno pokazuje
frontend serwowany przez ten backend. Wnioski i problemy trafiają do opisu PR.

Poza zakresem: instalator, podpisywanie, budowanie w CI, macOS/Linux, klucz Gemini
w trybie spakowanym (opisany jako wniosek).

## Podejścia

- **Wybrane (A):** spakowany backend serwuje też `frontend/dist`, Electron otwiera
  `http://127.0.0.1:<port>/`. Test obejmuje całą aplikację; to mały kawałek #21
  (zgodny ze spec konfiguracji §5.5).
- Odrzucone (B): tylko backend jako `.exe`, okno dalej z Vite — Vite przekierowuje
  `/api` na port ustalony przy swoim starcie, więc z losowym portem aplikacja nie
  działa w pełni i test sprawdzałby tylko start backendu.

## Projekt

### Backend

- `backend/run.py`: punkt startowy programu. Importuje obiekt `app.main.app`
  (nie napis, żeby PyInstaller go wykrył) i wywołuje `uvicorn.run` na `127.0.0.1`
  i porcie z `BACKEND_PORT` (domyślnie 8000).
- Serwowanie frontendu: `config.FRONTEND_DIST` (zmienna `FRONTEND_DIST`, domyślnie
  `<repo>/frontend/dist`, w programie spakowanym `<katalog programu>/frontend_dist`).
  Jeśli katalog zawiera `index.html`, `main.py` montuje go pod `/` jako
  `StaticFiles(html=True)` **po** routerach `/api`, więc `/api/...` działa bez zmian,
  a nieznane `/api/...` dalej zwraca JSON 404. Frontend nie używa routera ścieżek,
  więc nie trzeba przekierowania innych ścieżek na `index.html` (decyzja wykonawcy).
- Ścieżki w trybie spakowanym: `alembic.ini` i katalog `alembic` są w paczce obok
  pakietu `app`, więc obecne ścieżki względem `__file__` działają; `.env` szukany
  obok kodu nie istnieje — asystent zgłasza brak klucza (#19).
- `backend/week-planner-backend.spec`: tryb katalogu (`onedir`), nazwa
  `week-planner-backend`, dane: `alembic`, `alembic.ini`, `../frontend/dist` →
  `frontend_dist`, ukryte importy: wszystkie moduły pakietu `app` (Alembic `env.py`
  importuje je dynamicznie). Bez okna konsoli nie jest potrzebne — Electron ukrywa
  okno procesu (`windowsHide`).
- `onedir` zamiast jednego pliku: brak rozpakowywania przy każdym starcie (szybszy
  start, mniej fałszywych alarmów antywirusa), a #21 i tak pakuje katalog.
- PyInstaller w osobnym `backend/requirements-build.in` → `requirements-build.txt`
  (pip-compile), żeby CI go nie instalowało.

### Budowanie

- `npm run package:backend` (katalog główny): build frontendu, potem PyInstaller
  z `backend/.venv` na pliku `.spec`. Wynik: `backend/dist/week-planner-backend/`
  (ignorowany przez git).

### Electron

- `npm run dev` bez zmian.
- Tryb produkcyjny: `app.isPackaged` albo zmienna `WEEK_PLANNER_PROD=1`; skrypt
  `npm run start:prod -w electron` ją ustawia.
- W trybie produkcyjnym: wolny port (serwer `net` na porcie 0), uruchomienie
  `backend/dist/week-planner-backend/week-planner-backend.exe` (później ścieżka
  z `process.resourcesPath` w #21) z `BACKEND_PORT=<port>` i
  `DATA_DIR=app.getPath('userData')`, oczekiwanie na `/api/health` jak dziś, okno
  `http://127.0.0.1:<port>/`. Brak pliku `.exe` → okno błędu z poleceniem
  `npm run package:backend`.
- Wspólna logika uruchamiania i czekania na `/api/health` zostaje w `backend.js`;
  różni się tylko polecenie i środowisko procesu.

### Testy i sprawdzenie

- pytest: `index.html` pod `/`, plik z `assets/` serwowany, `/api/health` działa,
  nieznane `/api/...` zwraca JSON 404, brak katalogu → `/` zwraca 404 (montaż
  pominięty).
- Ręcznie na Windows: `npm run package:backend`, `npm run start:prod -w electron`,
  baza powstaje w `userData`, okno działa (zadanie, wydarzenie, plan dnia).

### Wnioski w PR

Rozmiar katalogu, czas budowania i startu, ostrzeżenia PyInstallera, brak `.env`
z kluczem, inne napotkane problemy.
