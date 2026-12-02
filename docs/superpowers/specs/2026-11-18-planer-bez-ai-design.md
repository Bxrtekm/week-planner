# Część 1: planer bez AI — projekt

Data: 2026-11-18
Repozytorium: https://github.com/Bxrtekm/week-planner
Źródła: `docs/plan-realizacji.pdf`, `SCOPE.md`, `docs/superpowers/specs/2026-11-04-konfiguracja-repo-design.md`
Issues: #1–#7 (Tydzień 1–2) oraz nowe issue „Plan zajęć” (sekcja 9)

## 1. Intencja

Pierwsza z czterech części aplikacji (kolejne: asystent AI, inteligentne planowanie,
stabilizacja i instalator). Cel: student może w pełni prowadzić swój plan ręcznie,
bez AI — wpisać semestr z planem zajęć, dodawać wydarzenia i zadania oraz oglądać
wszystko w widoku dnia i tygodnia. Rezultat Tygodnia 2 z PDF-a: „plan można w pełni
prowadzić ręcznie, bez AI”.

Implementację robi właściciel repozytorium (z asystentem AI); dwie pozostałe osoby
w zespole przygotowują raport końcowy, więc nie trzeba dzielić pracy w kodzie.

Kluczowe założenie produktowe: **plan zajęć studenta jest cykliczny i nieregularny**.
Uczelnie dzielą semestr na tygodnie A i B, a kalendarz akademicki zawiera wyjątki
(dni wolne, dni „realizowane jak inny dzień tygodnia”). W części 2 asystent AI będzie
odczytywał plan ze zdjęć (plan tygodnia A, plan tygodnia B, kalendarz akademicki);
część 1 musi mieć model danych, do którego AI zapisze odczytane informacje, oraz
pełne ręczne wprowadzanie tych samych danych.

## 2. Cele, nie-cele, anty-cele

**Cele**
- Model danych: zadania, wydarzenia, semestr, tygodnie A/B, wyjątki z kalendarza
  akademickiego, zajęcia cykliczne.
- REST API dla wszystkich powyższych.
- Generowanie konkretnych terminów zajęć z reguł (zajęcia cykliczne + semestr).
- Główny ekran: kafelki, karta czatu (nieaktywna), kalendarz z zakładkami
  Dzień / Tydzień / Zadania, formularze wydarzeń i zadań.
- Ekran „Plan zajęć”: semestr, tygodnie A/B, wyjątki, zajęcia cykliczne.

**Nie-cele (część 1)**
- AI: czat, odczyt zdjęć, function calling (część 2).
- Generowanie planu dnia, przeplanowanie, preferencje (część 3).
- Widok miesiąca (#25), powiadomienia, tryb ciemny, statystyki, instalator.
- Przeciąganie zadań myszą na kalendarz.
- Wiele semestrów naraz — aplikacja obsługuje jeden bieżący semestr.

**Anty-cele (porażka, nawet jeśli „działa”)**
- Daty zajęć liczone gdziekolwiek indziej niż w jednej, przetestowanej funkcji backendu
  (w części 2 AI ma zapisywać reguły, nie daty).
- Ponowne generowanie kalendarza, które kasuje ręczne poprawki użytkownika
  (zmieniona sala na jeden termin, odwołane zajęcia) w terminach, które nadal
  wynikają z planu.
- Aplikacja wymagająca ręcznych kroków na bazie danych (np. ręcznego `alembic upgrade`).

## 3. Ograniczenia

Obowiązują wszystkie zasady z `CLAUDE.md` i `CONTRIBUTING.md`, w szczególności:
endpointy pod `/api`; frontend woła tylko względne `/api/...`; jeden lokalny użytkownik
(bez kont, bez `user_id`); black/flake8 88 znaków; oxlint; npm; LF; teksty w UI
i dokumentacja po polsku, identyfikatory po angielsku; zmiany na `main` przez PR
z zielonym CI, squash merge.

Termin Tygodnia 2 to 22.11.2026. Jeśli czas się kończy, kolejność dostarczania:
(1) model danych + API zadań i wydarzeń, (2) główny ekran z widokami i formularzami,
(3) plan zajęć (semestr, tygodnie, wyjątki, zajęcia cykliczne, generowanie).

## 4. Podejścia (decyzje użytkownika)

| Decyzja | Rozważane | Wybrane | Dlaczego |
|---|---|---|---|
| Zadanie vs wydarzenie | A: dwie osobne encje; B: jeden wpis z typem | **A** | „Zaplanuj mi dzień” (część 3) wstawia zadania bez godziny w wolne sloty między wydarzeniami; w B zadanie musiałoby mieć godzinę od razu. |
| Zajęcia cykliczne | A: reguły, terminy liczone w locie; B: reguły + wygenerowane zwykłe wydarzenia; C: tylko pojedyncze wydarzenia | **B** | Cała reszta aplikacji (widoki, AI, planowanie) operuje na zwykłych wydarzeniach; pojedynczy termin edytuje się jak każde wydarzenie. C odrzucone: ręczne wpisanie semestru to setki formularzy, a daty liczyłby model. |
| Ręczne wpisywanie planu | tylko poprawki vs pełne ręczne wpisanie | **pełne** | Na wypadek braku zdjęcia lub niedziałającego AI. |
| Główne okno | trzy kolumny; kalendarz + panel; menu boczne; układ z dwiema kartami i kafelkami (dwa warianty) | **kafelki + karta czatu + karta kalendarza z zakładką „Zadania”** | Wybór użytkownika z makiet. |
| Ekran „Plan zajęć” | jedna strona z sekcjami vs kreator krok po kroku | **jedna strona** | Łatwa poprawka jednej rzeczy w trakcie semestru; mniej pracy. |

## 5. Model danych (SQLite, SQLAlchemy 2, Alembic)

Czasy przechowywane jako „naiwne” daty/godziny lokalne (bez strefy; aplikacja działa
w czasie lokalnym użytkownika, Polska). Tydzień zaczyna się w poniedziałek.
Dzień tygodnia: `0` = poniedziałek … `6` = niedziela.

### `tasks` — zadania
| Pole | Typ | Uwagi |
|---|---|---|
| `id` | int PK | |
| `title` | str, wymagany | niepusty po przycięciu spacji |
| `description` | text, opcjonalny | |
| `deadline` | datetime, opcjonalny | |
| `priority` | `low` / `medium` / `high` | domyślnie `medium` |
| `estimated_minutes` | int, wymagany | > 0 |
| `status` | `todo` / `done` | domyślnie `todo` |
| `scheduled_start`, `scheduled_end` | datetime, opcjonalne | oba albo żadne; koniec po początku |

Zadanie z `scheduled_*` pojawia się w widoku dnia/tygodnia; bez nich — tylko na liście
„Zadania” jako „do zaplanowania”.

### `events` — wydarzenia
| Pole | Typ | Uwagi |
|---|---|---|
| `id` | int PK | |
| `title` | str, wymagany | |
| `description` | text, opcjonalny | |
| `location` | str, opcjonalny | np. sala |
| `start`, `end` | datetime, wymagane | koniec po początku |
| `kind` | `class` / `exam` / `meeting` / `work` / `other` | etykiety w UI: zajęcia, egzamin, spotkanie, praca, inne; kolor w widokach |
| `series_id` | FK → `class_series.id`, opcjonalny | ustawione dla terminów wygenerowanych z zajęć cyklicznych; `ON DELETE CASCADE` |
| `occurrence_date` | date, opcjonalny | pierwotna data terminu z reguły (klucz do dopasowania przy regeneracji) |
| `is_detached` | bool | `true` = termin z reguły ręcznie zmieniony; regeneracja go nie dotyka |
| `is_cancelled` | bool | `true` = termin z reguły odwołany; nie jest pokazywany ani zwracany domyślnie |

### `semesters` — semestr (jeden wiersz)
`id`, `name` (str), `start_date`, `end_date` (date; koniec ≥ początek).

### `semester_weeks` — tygodnie A/B
`semester_id`, `week_start` (date, poniedziałek), `label` (`A` / `B` / `off`).
Unikalne `(semester_id, week_start)`. Jeden wiersz na każdy tydzień, który zawiera
choć jeden dzień semestru.

### `calendar_exceptions` — wyjątki z kalendarza akademickiego
`id`, `semester_id`, `date` (unikalna w semestrze), `kind` (`day_off` / `swap`),
`note` (str, opcjonalny), `swap_weekday` (0–6, tylko dla `swap`),
`swap_week_label` (`A` / `B`, tylko dla `swap`).
`swap` = „tego dnia zajęcia jak w <dzień tygodnia>, tydzień <A/B>”.

### `class_series` — zajęcia cykliczne
`id`, `semester_id`, `subject` (str), `form` (`lecture` / `exercises` / `lab` /
`seminar` / `other`; UI: wykład, ćwiczenia, laboratorium, seminarium, inne),
`weekday` (0–6), `start_time`, `end_time` (time; koniec po początku),
`weeks` (`A` / `B` / `AB`), `room` (opcjonalny), `lecturer` (opcjonalny).

### Migracje
Alembic w `backend/alembic/`. **Backend uruchamia `alembic upgrade head` przy starcie**
(w lifespan FastAPI), żeby aplikacja desktopowa zawsze miała aktualny schemat.
Lokalizacja bazy: `backend/app/config.py` udostępnia `DATABASE_URL`, domyślnie plik
`week_planner.db` w katalogu `backend/` (ignorowany przez git; `*.db` jest już w
`.gitignore`). Zmienna środowiskowa `DATA_DIR`, jeśli ustawiona, zmienia katalog pliku
bazy (przygotowanie pod instalator z części 4; w części 1 nieużywana przez Electrona).

## 6. Generowanie terminów zajęć

Jedna czysta funkcja (bez bazy danych), np. w `backend/app/services/timetable.py`:
wejście — semestr, etykiety tygodni, wyjątki, zajęcia cykliczne; wyjście — lista
terminów `(series_id, occurrence_date, start, end)`.

Algorytm dla każdej daty `d` od `start_date` do `end_date` włącznie:
1. Etykieta tygodnia = `label` tygodnia zawierającego `d`. Jeśli `off` → brak zajęć.
2. Wyjątek na `d`:
   - `day_off` → brak zajęć;
   - `swap` → efektywny dzień tygodnia = `swap_weekday`, efektywna etykieta = `swap_week_label`;
   - brak → efektywny dzień = dzień tygodnia `d`, efektywna etykieta = etykieta tygodnia.
3. Każde zajęcia cykliczne z `weekday` = efektywny dzień i `weeks` obejmującym efektywną
   etykietę (`AB` obejmuje A i B) dają termin w dniu `d` w godzinach z reguły.

Wygenerowany termin to zwykłe wydarzenie: `kind = class`,
`title = "<przedmiot> (<forma po polsku>)"`, `location = room`,
`description = lecturer` (jeśli podany), `series_id`, `occurrence_date = d`.

**Regeneracja** — uruchamiana automatycznie po każdej zmianie semestru, etykiet tygodni,
wyjątków albo zajęć cyklicznych; obejmuje **cały semestr, także miniony okres**
(decyzja użytkownika: plan wpisany w połowie semestru ma od razu wypełnić minione
tygodnie; zmiana reguły zmienia też minione terminy):
- wylicza zbiór terminów `(series_id, occurrence_date)` z reguł (funkcja wyżej);
- usuwa wszystkie terminy z reguł, które nie są `is_detached` ani `is_cancelled`,
  i tworzy je na nowo, pomijając pary, dla których istnieje termin `is_detached`
  albo `is_cancelled`;
- termin `is_detached` lub `is_cancelled`, którego para `(series_id, occurrence_date)`
  nie wynika już z reguł (np. zajęcia przeniesiono na inny dzień, dzień stał się wolny,
  semestr skrócono), jest usuwany — ręczna poprawka żyje tak długo jak termin, którego
  dotyczy (decyzja projektowa);
- usunięcie zajęć cyklicznych usuwa wszystkie ich terminy (`ON DELETE CASCADE`).

**Etykiety tygodni** przy utworzeniu semestru lub zmianie dat: dla każdego tygodnia
w zakresie zachowuje się istniejącą etykietę; nowe tygodnie dostają etykietę na przemian
(pierwszy tydzień semestru = `A`, liczone od poprzedniego tygodnia nie-`off`); tygodnie
spoza zakresu są usuwane.

## 7. API (wszystko pod `/api`)

| Zasób | Endpointy |
|---|---|
| Zadania | `GET /api/tasks?status=` · `POST /api/tasks` · `PATCH /api/tasks/{id}` · `DELETE /api/tasks/{id}` |
| Wydarzenia | `GET /api/events?start=&end=` (daty ISO; domyślnie bez odwołanych) · `POST` · `PATCH /api/events/{id}` · `DELETE /api/events/{id}` |
| Semestr | `GET /api/semester` (204/`null` gdy brak) · `PUT /api/semester` (tworzy lub zmienia) |
| Tygodnie | `GET /api/semester/weeks` · `PATCH /api/semester/weeks/{week_start}` (`label`) |
| Wyjątki | `GET/POST /api/semester/exceptions` · `PATCH/DELETE /api/semester/exceptions/{id}` |
| Zajęcia cykliczne | `GET/POST /api/semester/classes` · `PATCH/DELETE /api/semester/classes/{id}` |

Zachowanie szczególne:
- `GET /api/semester` zwraca 200 z `null`, gdy semestru jeszcze nie ma (decyzja projektowa).
- Odpowiedzi endpointów semestru, tygodni, wyjątków i zajęć cyklicznych mają postać
  `{"item": …, "occurrences": N}` (dla list: `{"items": […], "occurrences": N}`
  tylko tam, gdzie nastąpiła zmiana; `GET` zwraca same dane) — decyzja projektowa,
  szczegóły kształtu dla implementującego.
- Wyjątek z datą spoza semestru → 422. Odwołanego terminu w części 1 nie da się
  przywrócić z poziomu UI (decyzja projektowa; można odtworzyć regułę).
- `PATCH` wydarzenia z `series_id` ustawia `is_detached = true` tylko wtedy, gdy
  zapisywane wartości faktycznie się zmieniają (`PATCH` z tymi samymi wartościami
  zostawia termin pod regułą).
- `DELETE` wydarzenia z `series_id` ustawia `is_cancelled = true` zamiast usuwać.
- Operacje na wyjątkach, tygodniach, zajęciach cyklicznych i semestrze zwracają
  w odpowiedzi także liczbę terminów po regeneracji (do komunikatu
  „W kalendarzu jest N terminów zajęć do <data>”).
- Walidacja Pydantic (enumy, koniec po początku, `estimated_minutes > 0`,
  `scheduled_*` oba albo żadne, pola `swap_*` wymagane dokładnie dla `swap`) → 422.
- Nieistniejący zasób → 404. Zajęcia/wyjątki/tygodnie bez semestru → 409.

## 8. Interfejs

Styl: jasne tło, fioletowy kolor główny z gradientem w logo i przyciskach akcji,
zaokrąglone karty z delikatnym cieniem, ikony `lucide-react` (zgodnie z makietami
zaakceptowanymi w rozmowie). Nawigacja między ekranami prostym stanem w `App.jsx`
(bez routera): „Plan” (główny), „Plan zajęć”, „Ustawienia” (pusty ekran z informacją,
że ustawienia pojawią się później).

### Główny ekran („Plan”)
- **Nagłówek**: logo „Week Planner”; przyciski „Plan zajęć” i „Ustawienia”.
- **Powitanie**: „Cześć! 👋” i „Oto Twój plan na ten tydzień (tydzień A/B).”
  (etykieta bieżącego tygodnia; pominięta, gdy brak semestru albo tydzień `off`).
- **Kafelki**: „Zajęcia w tym tygodniu” (liczba wydarzeń `class` w bieżącym tygodniu),
  „Zadania do zrobienia” (liczba zadań `todo`), „Najbliższy termin” (zadanie `todo`
  z najbliższym przyszłym terminem: tytuł i dzień; „—” gdy brak).
- **Karta czatu** (lewa): nagłówek „Asystent · AI”, nieaktywne pole wpisywania
  i komunikat, że asystent pojawi się wkrótce.
- **Karta kalendarza** (prawa):
  - nagłówek z zakresem dat („16 – 22 listopada 2026”) i przyciskami ‹ Dziś ›;
  - zakładki **Dzień / Tydzień / Zadania (N)**;
  - widoki dnia i tygodnia: siatka godzin 7:00–21:00 z przewijaniem, tydzień pn–nd,
    dzisiejszy dzień wyróżniony; wydarzenia w kolorze rodzaju, zadania z godziną
    zielone z przerywaną ramką, zadania `done` przekreślone; nakładające się pozycje
    muszą być czytelne (sposób — decyzja implementującego);
  - zakładka „Zadania”: lista z terminem, szacowanym czasem, priorytetem i stanem
    („do zaplanowania” / „zaplanowane <dzień godzina>”), pole wyboru do oznaczania
    „zrobione”; sortowanie: najpierw `todo` według terminu (bez terminu na końcu),
    potem `done`;
  - stopka: „+ Dodaj wydarzenie”, „+ Dodaj zadanie”;
  - kliknięcie pozycji otwiera okno edycji z przyciskiem „Usuń” i potwierdzeniem.
- **Okno wydarzenia**: tytuł, rodzaj, początek, koniec, miejsce, opis. Dla terminu
  z zajęć cyklicznych informacja „Zmiana dotyczy tylko tego terminu”, a „Usuń”
  działa jako „Odwołaj ten termin”.
- **Okno zadania**: tytuł, opis, termin, priorytet, szacowany czas (min), status,
  opcjonalnie „Zaplanuj na” (data + godzina początku; koniec domyślnie
  początek + szacowany czas, edytowalny).
- Błędy API pokazywane w oknie/karcie, której dotyczą („Nie udało się zapisać: …”).

### Ekran „Plan zajęć” (jedna strona)
Przycisk „‹ Wróć do planu”; nieaktywny przycisk „📷 Wczytaj ze zdjęć (wkrótce)”.
1. **Semestr**: nazwa, pierwszy i ostatni dzień zajęć; zapis tworzy/zmienia semestr.
2. **Tygodnie A/B**: kafelki tygodni (etykieta + data poniedziałku); kliknięcie
   przełącza A → B → wolny → A.
3. **Wyjątki**: lista (data, rodzaj, opis); „+ Dodaj wyjątek” otwiera okno: data,
   rodzaj (dzień wolny / zamiana), dla zamiany — dzień tygodnia i tydzień A/B, opis.
4. **Zajęcia cykliczne**: tabela (przedmiot, forma, dzień, godziny, tydzień, sala,
   prowadzący) z edycją i usuwaniem; „+ Dodaj zajęcia” otwiera okno z tymi polami.
Po każdej zmianie: komunikat „W kalendarzu jest N terminów zajęć do <data końca>”.
Sekcje 2–4 są nieaktywne, dopóki semestr nie jest zapisany.

## 9. Zmiany w organizacji projektu

- Nowe issue „Plan zajęć: semestr, tygodnie A/B, wyjątki, zajęcia cykliczne”
  w milestone Tydzień 2, etykiety `backend`, `frontend`.
- Issue #23 (odczyt zdjęcia planu) przestaje być opcjonalne: zmiana opisu na odczyt
  zdjęć planu tygodnia A, planu tygodnia B i kalendarza akademickiego do struktur
  z sekcji 5, z potwierdzeniem przez użytkownika; milestone Tydzień 3; bez etykiety
  `opcjonalne`.
- `SCOPE.md`: plan zajęć (ręcznie i ze zdjęć) w zakresie IN.
- Każdy PR zamyka swoje issues (`Closes #N`).

## 10. Testy i weryfikacja

- **Backend (pytest)**: funkcja generowania terminów — przypadki: tydzień A, B i `AB`;
  tydzień `off`; dzień wolny; zamiana dnia (z inną etykietą); semestr zaczynający się
  w środku tygodnia; plan wpisany w trakcie semestru wypełnia też minione tygodnie;
  regeneracja zachowuje terminy `is_detached` i `is_cancelled`, o ile nadal wynikają
  z reguł, i usuwa je, gdy przestają (przeniesienie zajęć, nowy dzień wolny,
  skrócenie semestru); zmiana dat semestru zachowuje etykiety istniejących tygodni. Testy API dla każdego zasobu (sukces, 404, 422, 409). Test, że migracje
  Alembic tworzą schemat od zera.
- **Frontend**: lint i build w CI jak dotąd. Czyste funkcje dat w `frontend/src/lib/`
  (początek tygodnia, zakresy, formatowanie po polsku, układ pozycji w dniu) —
  testy jednostkowe w Vitest (`npm test`, dodane do joba `frontend` w CI).
- **Ręcznie w aplikacji** (`npm run dev`): wpisanie semestru z tygodniami A/B,
  dniem wolnym i zamianą dnia → poprawne zajęcia w widoku tygodnia w kilku tygodniach;
  zmiana sali w jednym terminie przetrwa zmianę reguły; dodanie/edycja/usunięcie
  zadania i wydarzenia; oznaczenie zadania jako zrobione.

## 11. Pozostawione implementującemu

- Podział na pliki i komponenty, nazwy funkcji pomocniczych.
- Sposób wyświetlania nakładających się pozycji w widoku dnia/tygodnia (byle czytelnie),
  wydarzeń wielodniowych i wykraczających poza 7:00–21:00 (np. przycięcie do widocznego
  zakresu z oznaczeniem).
- Dokładne kolory rodzajów wydarzeń (spójne z fioletowym stylem).
- Podział pracy na PR-y (co najmniej osobno: model+API, interfejs, plan zajęć).
- Czy testy API używają bazy w pamięci, czy pliku tymczasowego.
