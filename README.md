# Week Planner

Desktopowy planer tygodnia dla studentów z asystentem AI, który rozmawia o planie i sam go zmienia.

## O projekcie

Week Planner łączy klasyczny planer (zadania, wydarzenia, terminy) z asystentem AI w formie czatu.
Asystent nie tylko odpowiada na pytania, ale też dodaje, przesuwa i usuwa zadania oraz proponuje
harmonogram dnia. Aplikacja działa w całości na komputerze użytkownika, a dane trzyma lokalnie w SQLite.

Projekt powstaje w 5 tygodni (od 9.11.2026). Harmonogram i zadania są w
[milestones i issues](https://github.com/Bxrtekm/week-planner/issues).

## Główne funkcje (MVP)

- zarządzanie zadaniami i wydarzeniami (dodawanie, edycja, usuwanie),
- widok dnia i tygodnia,
- plan zajęć: semestr, tygodnie A/B, wyjątki z kalendarza akademickiego i zajęcia cykliczne — wpisywane ręcznie lub odczytywane ze zdjęć,
- czat z asystentem AI,
- wykonywanie akcji na planie przez asystenta (dodanie, przesunięcie, usunięcie zadania),
- generowanie planu dnia na podstawie priorytetów, terminów i dostępnego czasu.

## Stack

| Warstwa | Technologia |
|---|---|
| Interfejs użytkownika | React 19, Vite 8, Tailwind CSS 4 |
| Aplikacja desktopowa | Electron 45 (okno aplikacji, uruchamianie backendu) |
| Backend / API | Python 3.11, FastAPI |
| Baza danych | SQLite (lokalnie) |
| Asystent AI | Google Gemini API (darmowy plan), wywoływanie narzędzi |
| Narzędzia | npm workspaces, pip-tools, pytest, black, flake8, oxlint, GitHub Actions; docelowo PyInstaller i electron-builder |

## Wymagania

- [Python 3.11](https://www.python.org/downloads/)
- [Node.js 24](https://nodejs.org/) (razem z npm)
- [Git](https://git-scm.com/)

## Szybki start

### 1. Repozytorium i zależności JS

```bash
git clone https://github.com/Bxrtekm/week-planner.git
cd week-planner
npm install
```

### 2. Backend

Windows (PowerShell lub cmd):

```powershell
cd backend
py -3.11 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
copy .env.example .env
cd ..
```

macOS / Linux:

```bash
cd backend
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
cp .env.example .env
cd ..
```

Instalacja przez `python` z `.venv` nie wymaga aktywowania środowiska, więc działa także wtedy,
gdy PowerShell blokuje skrypty. Na Ubuntu/Debianie może być potrzebny pakiet `python3.11-venv`.

#### Klucz Gemini

Asystent AI korzysta z Google Gemini. Wygeneruj darmowy klucz w
[Google AI Studio](https://aistudio.google.com/apikey) i wpisz go jako `GEMINI_API_KEY`
w `backend/.env`. Opcjonalnie `GEMINI_MODEL` zmienia model (domyślnie `gemini-3.5-flash-lite`).
Klucz trafia wyłącznie do backendu i nigdy do frontendu.

Aplikacja pozwala wysłać do asystenta 10 wiadomości na minutę i 100 na dobę (liczone osobno
w każdej kopii aplikacji), żeby szybko nie zużyć limitu klucza.

#### Prywatność

W darmowym planie Gemini wysyłane treści (wiadomości czatu, plan tygodnia, zdjęcia planu
zajęć) mogą być używane przez Google do ulepszania produktów, w płatnym planie nie. Zmiana
klucza na płatny nie wymaga żadnych zmian w kodzie.

### 3. Uruchomienie

```bash
npm run dev
```

Otworzy się okno aplikacji ze statusem „Backend: połączono ✓”. Electron sam uruchamia backend
i zamyka go razem z aplikacją. Jeśli backend już działa na porcie 8000 (np. uruchomiony ręcznie
przez `uvicorn app.main:app --reload`), Electron użyje go zamiast startować drugi.

Backend uruchamiany przez Electron działa bez `--reload`, więc nie widzi zmian w kodzie Pythona
do czasu restartu aplikacji. Przy pracy nad backendem uruchom go najpierw ręcznie (w `backend/`,
z aktywnym `.venv`): `uvicorn app.main:app --reload`, a dopiero potem `npm run dev`.

Przy pierwszym uruchomieniu Electron pobiera swoją binarkę (ok. 160 MB).

### 4. Instalator (Windows)

Instalator zawiera całą aplikację: działa bez Pythona, Node i repozytorium. Do budowania
potrzebny jest klucz Gemini w `backend/.env` oraz PyInstaller (jednorazowo w `backend/`,
z aktywnym `.venv`: `pip install -r requirements-build.txt`):

```bash
npm run package
```

Wynik to `electron/dist/Week Planner Setup.exe` (ok. 140 MB, budowanie trwa kilka minut).
Po każdej zmianie kodu albo klucza instalator trzeba zbudować ponownie.

- **Instalacja** nie wymaga uprawnień administratora i od razu uruchamia aplikację. Nowsza
  wersja instaluje się na poprzednią, dane zostają.
- **Ostrzeżenie Windows:** instalator nie jest podpisany, więc może pojawić się „System
  Windows ochronił ten komputer”. Wybierz „Więcej informacji”, potem „Uruchom mimo to”.
- **Dane** leżą w `%APPDATA%\Week Planner`: baza `week_planner.db` i dziennik błędów
  `backend.log` (poprzednie uruchomienie: `backend.old.log`). Odinstalowanie ich nie usuwa.

**Nie publikuj instalatora** (np. jako GitHub Release ani w repozytorium). Klucz Gemini leży
w nim otwartym tekstem, więc każdy, kto dostanie plik, może go odczytać. Wszystkie kopie
korzystają z tego samego klucza i jego limitu. Z `backend/.env` do paczki trafiają tylko
`GEMINI_API_KEY` i `GEMINI_MODEL`.

#### Próba bez instalowania

```bash
npm run package:backend
npm run start:prod -w electron
```

Pierwsze polecenie buduje frontend i pakuje backend (bez klucza przechodzi z ostrzeżeniem,
a asystent jest wyłączony). Drugie uruchamia Electron z tym backendem; dane trafiają do
`%APPDATA%\week-planner-electron`.

## Struktura repozytorium

```
week-planner/
├── backend/      # FastAPI: app/ (main, config, routers), tests/, requirements.in/.txt
├── frontend/     # React + Vite + Tailwind: src/ (App, lib/api.js)
├── electron/     # launcher: main.js (okno), backend.js (start i zamykanie backendu)
├── docs/         # plan realizacji, dokumenty projektowe
├── .github/      # CI, szablony PR i issue
└── package.json  # npm workspaces i skrypty dev / test / lint / build
```

## Testy i lint

Backend (w `backend/`, z aktywnym `.venv`):

```bash
pytest
black --check app tests
flake8 app tests
```

Aktywacja `.venv`: Windows cmd `.venv\Scripts\activate.bat`, Git Bash `source .venv/Scripts/activate`,
macOS/Linux `source .venv/bin/activate`. W PowerShell skrypt aktywacji bywa zablokowany;
wtedy użyj cmd, Git Bash albo wywołuj narzędzia przez `.venv\Scripts\python -m pytest` (analogicznie `-m black`, `-m flake8`).

Frontend (w katalogu głównym):

```bash
npm test
npm run lint
npm run build
```

Te same kroki uruchamia CI przy każdym pull requeście.

## Zmienna BACKEND_PORT

Backend domyślnie działa na porcie 8000. Jeśli port jest zajęty, ustaw inny przed `npm run dev`:

```powershell
$env:BACKEND_PORT = "8001"; npm run dev
```

```bash
BACKEND_PORT=8001 npm run dev
```

## Rozwiązywanie problemów

- **„Electron failed to install correctly”**: pobieranie binarki Electrona zostało przerwane.
  Ponów je poleceniem `node node_modules/electron/install.js`.
- **Okno „Nie znaleziono backend/.venv”**: wykonaj kroki z sekcji [Backend](#2-backend).
- **Okno „Backend zakończył działanie” z `No module named uvicorn`**: zależności nie trafiły do `.venv`.
  Powtórz polecenie `... -m pip install -r requirements.txt` z sekcji [Backend](#2-backend).
- **Okno „Backend zakończył działanie” z błędem `[Errno 10048]` lub `address already in use`**:
  port 8000 zajmuje inny program. Zamknij go albo ustaw `BACKEND_PORT`.
- **Linux (np. Ubuntu 24.04): Electron nie startuje z błędem o `chrome-sandbox`**: system blokuje
  sandbox Chromium uruchamiany z `node_modules`. Nadaj plikowi wymagane uprawnienia (raz, po `npm install`):

  ```bash
  sudo chown root:root node_modules/electron/dist/chrome-sandbox
  sudo chmod 4755 node_modules/electron/dist/chrome-sandbox
  ```

## Dokumenty

- [CONTRIBUTING.md](CONTRIBUTING.md): jak pracujemy (gałęzie, PR-y, zasady kodu)
- [SCOPE.md](SCOPE.md): zakres projektu i kryteria ukończenia
- [docs/plan-realizacji.pdf](docs/plan-realizacji.pdf): plan realizacji projektu
- [docs/scenariusze-testowe.md](docs/scenariusze-testowe.md): scenariusze testowe i ich wyniki
