# Instalator — projekt

Issue: #21.

## Cel

Jeden plik instalatora dla Windows. Po instalacji aplikacja działa bez Pythona, Node
i ręcznego startu backendu.

## Instalator

- electron-builder, NSIS jednym kliknięciem: bieżący użytkownik, bez uprawnień
  administratora, skróty, start po instalacji. Wynik: `electron/dist/Week Planner Setup.exe`.
- `npm run package`: frontend → backend (PyInstaller) → instalator. Bez klucza Gemini
  w `backend/.env` zatrzymuje się z komunikatem; `npm run package:backend` nadal tylko ostrzega.
- Tylko Windows, bez podpisu (ostrzeżenie SmartScreen opisane w README).
- Budowany lokalnie, nie w CI: zawiera klucz, więc nie może być publiczny.

Odrzucone: kreator z wyborem folderu (więcej kroków bez korzyści) i jeden plik bez
instalacji (rozpakowuje się przy każdym starcie).

## Aplikacja po instalacji

- Backend w `resources/backend`; dane w `%APPDATA%\Week Planner` (zostają po aktualizacji
  i odinstalowaniu).
- Jedna kopia naraz: drugie uruchomienie pokazuje istniejące okno. Dotyczy trybu
  produkcyjnego; `npm run dev` działa obok zainstalowanej aplikacji.
- Do paczki trafiają tylko `GEMINI_API_KEY` i `GEMINI_MODEL`. Spakowany backend nie
  przejmuje ze środowiska: `DATABASE_URL`, `DATA_DIR`, `FRONTEND_DIST`, `GEMINI_API_KEY`,
  `GEMINI_MODEL`.
- Dziennik backendu `backend.log` w katalogu danych (UTF-8); przy starcie poprzedni
  staje się `backend.old.log`.
- Ikona: kalendarz z nagłówka na fioletowym tle.

## Sprawdzenie

Testy funkcji pomocniczych (`node --test`) oraz próba na Windows: instalacja, start,
zapis danych, druga kopia, ponowna instalacja przy działającej aplikacji, odinstalowanie.
