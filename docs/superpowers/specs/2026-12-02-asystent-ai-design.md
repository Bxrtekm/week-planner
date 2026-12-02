# Część 2: asystent AI i odczyt planu zajęć ze zdjęć — projekt

Data: 2026-12-02
Repozytorium: https://github.com/Bxrtekm/week-planner
Źródła: `docs/plan-realizacji.pdf`, `SCOPE.md`, `docs/superpowers/specs/2026-11-18-planer-bez-ai-design.md` (część 1)
Issues: #8, #9, #10, #11, #12 (Tydzień 3) i #23 (odczyt planu ze zdjęć)

## 1. Intencja

Druga z czterech części aplikacji. Student rozmawia z asystentem AI w karcie czatu na
głównym ekranie. Asystent zna dzisiejszą datę i plan bieżącego tygodnia, odpowiada po
polsku i **proponuje** zmiany w planie (zadania i wydarzenia). Żadna zmiana nie trafia do
planu bez kliknięcia „Zatwierdź” — to realizuje zasadę z planu realizacji „potwierdzanie
zmian przez użytkownika” jako zabezpieczenie przed błędami modelu przy datach.

Druga funkcja: student wczytuje zdjęcia planu tygodnia A, planu tygodnia B i kalendarza
akademickiego, model odczytuje z nich semestr, tygodnie A/B, wyjątki i zajęcia cykliczne,
a student poprawia i zatwierdza wynik na ekranie zatwierdzania. Zatwierdzony szkic
zastępuje plan zajęć; terminy zajęć liczy dalej przetestowany kod z części 1.

Dostawca modelu: **Google Gemini, darmowy plan** (decyzja użytkownika, zmiana względem
pierwotnego założenia o OpenAI).

## 2. Cele, nie-cele, anty-cele

**Cele**
- Czat z historią rozmowy zapisaną w bazie i strumieniowaniem odpowiedzi (#8, #9).
- Kontekst dla modelu: data, etykieta tygodnia, plan bieżącego tygodnia (#10).
- Propozycje zmian: dodanie, zmiana (w tym przesunięcie) i usunięcie zadań (#11) oraz
  to samo dla wydarzeń (usunięcie terminu z planu zajęć = odwołanie terminu).
- Walidacja propozycji w backendzie przed pokazaniem karty (#12).
- Zatwierdzanie i odrzucanie propozycji pojedynczo oraz „Zatwierdź wszystkie”.
- Odczyt planu zajęć ze zdjęć, ekran zatwierdzania z edycją, zastąpienie planu zajęć (#23).
- Jasne komunikaty po polsku: brak klucza, przekroczony limit darmowego planu, błąd modelu.

**Nie-cele (część 2)**
- „Zaplanuj mi dzień” jako automat wyznaczający wolne sloty (część 3, #13). Asystent może
  natomiast zaproponować zaplanowanie konkretnego zadania na godzinę, gdy użytkownik o to prosi.
- Zmiana reguł planu zajęć (semestr, tygodnie, wyjątki, zajęcia cykliczne) przez rozmowę —
  tylko ekran „Plan zajęć” i zdjęcia.
- Ekran ustawień klucza (#19), cache i zaawansowane limity (#18) — część 4.
- Wiele równoległych rozmów i przeglądanie starych rozmów — jest tylko „Nowa rozmowa”.
- Zdjęcia w zwykłych wiadomościach czatu (odczyt zdjęć tylko z ekranu „Plan zajęć”).

**Anty-cele**
- Jakakolwiek zmiana w planie bez kliknięcia „Zatwierdź”.
- Karta propozycji z danymi, które nie przejdą walidacji przy zapisie (w stanie z chwili
  tworzenia propozycji).
- Daty terminów zajęć liczone przez model — model zwraca reguły, terminy liczy
  `services/timetable.py`.
- Klucz API we frontendzie lub w repozytorium.
- Wysyłanie do Google całej bazy zamiast potrzebnego kontekstu.

## 3. Ograniczenia

- Wszystkie zasady z `CLAUDE.md` i `CONTRIBUTING.md` (endpointy pod `/api`, czasy naiwne
  lokalne, polski w UI i dokumentacji, PR z zielonym CI, bez odwołań do zewnętrznych
  repozytoriów i innych projektów).
- Model: domyślnie `gemini-3.5-flash-lite` (stabilny, najszybszy i najtańszy według
  dokumentacji Google z 2.12.2026, z darmowym planem). Konfigurowalny zmienną
  `GEMINI_MODEL` w `backend/.env`. Pierwszy krok implementacji: sprawdzić na kluczu
  użytkownika, że ten model obsługuje razem wywoływanie narzędzi, zdjęcia i odpowiedź w
  schemacie JSON w darmowym planie; jeśli nie — domyślnym zostaje stabilny model z
  darmowym planem, który to obsługuje (np. `gemini-3.6-flash`), a decyzja trafia do README. SDK: `google-genai` (`from google import genai`);
  starsza biblioteka `google-generativeai` jest wycofana.
- Klucz: `GEMINI_API_KEY` wyłącznie w `backend/.env`. `OPENAI_API_KEY` znika z kodu,
  `.env.example`, testów i dokumentacji.
- **Prywatność darmowego planu:** treści wysyłane w darmowym planie Gemini mogą być
  używane przez Google do ulepszania produktów (w płatnym nie). README opisuje to wprost;
  przejście na płatny klucz nie wymaga zmian w kodzie.
- Darmowy plan ma limity zapytań — przekroczenie limitu daje czytelny komunikat, nie błąd aplikacji.
- Termin oddania projektu: 13.12.2026. Kolejność dostarczania przy braku czasu:
  (1) czat + propozycje dla zadań, (2) propozycje dla wydarzeń, (3) odczyt zdjęć.

## 4. Podejścia (decyzje użytkownika)

| Decyzja | Rozważane | Wybrane | Dlaczego |
|---|---|---|---|
| Ile asystent robi sam | A: zmienia od razu; B: każda zmiana to propozycja do zatwierdzenia; C: dodawanie od razu, reszta po zatwierdzeniu | **B** | Zasada z planu realizacji; jeden mechanizm dla czatu, zdjęć i części 3. |
| Zdjęcia a istniejący plan zajęć | A: zastąp cały plan zajęć; B: dopisz; C: ekran różnic | **A** | Zdjęcia wczytuje się raz na semestr; ekran zatwierdzania pozwala poprawić wszystko przed zapisem. |
| Mechanizm propozycji | 1: propozycje w bazie, wywoływanie narzędzi; 2: JSON na końcu odpowiedzi; 3: frontend zapisuje przez API formularzy | **1** | Walidacja przed pokazaniem karty, karty przetrwają restart, jedna ścieżka zapisu. |
| Dostawca modelu | OpenAI; Google Gemini | **Gemini, darmowy plan** | Decyzja użytkownika. |

## 5. Model danych (migracja Alembic `0002`)

### `conversations`
`id`, `created_at`. Bieżąca rozmowa = ostatnia utworzona. „Nowa rozmowa” tworzy nowy wiersz.

### `chat_messages`
`id`, `conversation_id` (FK, `ON DELETE CASCADE`), `role` (`user` / `assistant`),
`content` (tekst), `created_at`.

### `proposals`
| Pole | Uwagi |
|---|---|
| `id` | |
| `conversation_id` | FK; dla importu zdjęć `NULL` — import nie należy do rozmowy i nie pojawia się w czacie (decyzja projektowa) |
| `message_id` | FK → wiadomość asystenta, do której należy karta (dla importu zdjęć `NULL`) |
| `kind` | `create_task`, `update_task`, `delete_task`, `create_event`, `update_event`, `delete_event`, `import_timetable` |
| `target_id` | id zadania/wydarzenia dla zmian i usunięć, inaczej `NULL` |
| `payload` | JSON (tekst): dane do zapisu (dla `update_*` tylko zmieniane pola) |
| `summary` | tekst karty po polsku, np. „Algebra – powtórka · śr 3.12, 16:00–17:30 · wysoki” |
| `status` | `pending` / `applied` / `rejected` / `failed` |
| `error` | komunikat po polsku, gdy `failed` |
| `created_at`, `resolved_at` | |

## 6. Asystent (backend)

### Przepływ jednej wiadomości
1. `POST /api/chat/messages` (`{"content": "..."}`) zapisuje wiadomość użytkownika i
   odpowiada strumieniem SSE.
2. Backend buduje wejście dla modelu: instrukcja systemowa (sekcja 6.3), kontekst
   (sekcja 6.2), ostatnie wiadomości bieżącej rozmowy (najwyżej 20), przy czym przy
   wiadomościach asystenta dopisany jest wynik ich propozycji (np. „[propozycja: Algebra –
   powtórka — zatwierdzona]”), żeby model wiedział, co użytkownik przyjął.
3. Pętla wywołań narzędzi (ręczna, bez automatycznego wywoływania przez SDK), najwyżej
   5 obrotów: tekst modelu idzie strumieniem do klienta; wywołania narzędzi do czytania
   wykonują się od razu; wywołania narzędzi `propose_*` przechodzą walidację — sukces
   tworzy wiersz `proposals` (`pending`) i wysyła zdarzenie z kartą, błąd wraca do modelu
   jako wynik narzędzia z opisem problemu (model może się poprawić lub dopytać).
4. Po zakończeniu zapisywana jest wiadomość asystenta (z powiązanymi propozycjami).

Zdarzenia SSE: `text` (fragment odpowiedzi), `proposal` (karta: `id`, `kind`, `summary`,
`status`), `done`, `error` (komunikat po polsku). Dokładny format — decyzja implementującego.

### 6.2 Kontekst
Dzisiejsza data i dzień tygodnia, godzina, etykieta bieżącego tygodnia (A/B/wolny),
wydarzenia bieżącego tygodnia (pon–nd, bez odwołanych) z `id`, zadania `todo`
zaplanowane w tym tygodniu oraz zadania `todo` niezaplanowane (z terminem i szacowanym
czasem) z `id`. Starsze i dalsze dane model może doczytać narzędziami.

### 6.3 Instrukcja systemowa (zasady, treść — implementujący)
Po polsku; asystent planowania dla studenta; **nigdy nie twierdzi, że zmienił plan** —
każdą zmianę zgłasza narzędziem `propose_*`, a w tekście pisze, że czeka na zatwierdzenie;
dopytuje, gdy brakuje daty, godziny lub szacowanego czasu; daty w formacie
`YYYY-MM-DDTHH:MM:SS` w czasie lokalnym; tydzień od poniedziałku; plan zajęć (reguły)
zmienia się tylko na ekranie „Plan zajęć”; usunięcie terminu zajęć = odwołanie tego terminu.

### 6.4 Narzędzia
| Narzędzie | Działanie |
|---|---|
| `list_events(start_date, end_date)` | lista wydarzeń w zakresie (jak `GET /api/events`) |
| `list_tasks(status?)` | lista zadań |
| `propose_create_task(title, estimated_minutes, deadline?, priority?, description?, scheduled_start?, scheduled_end?)` | propozycja nowego zadania |
| `propose_update_task(task_id, …zmieniane pola)` | zmiana, w tym zaplanowanie/przesunięcie i oznaczenie jako zrobione |
| `propose_delete_task(task_id)` | usunięcie zadania |
| `propose_create_event(title, start, end, kind?, location?, description?)` | nowe wydarzenie |
| `propose_update_event(event_id, …zmieniane pola)` | zmiana/przesunięcie wydarzenia (dla terminu zajęć — tylko ten termin) |
| `propose_delete_event(event_id)` | usunięcie wydarzenia; dla terminu zajęć — odwołanie |

Walidacja = te same schematy Pydantic co API (`TaskCreate`, `EventCreate`, reguła
`merge_patch` dla zmian), plus sprawdzenie, że `task_id`/`event_id` istnieje. Daty ze
strefą czasową (np. „…Z”, „+01:00”) są odrzucane jako błąd walidacji — **dotyczy to też
REST API (dziś dają 500 zamiast 422)**.

### 6.5 Zatwierdzanie
- `POST /api/proposals/{id}/apply` — dla `pending`: wykonuje zmianę tym samym kodem co
  odpowiedni endpoint REST (wspólna funkcja w warstwie usług, nie wywołanie HTTP);
  sukces → `applied`; błąd walidacji w aktualnym stanie (np. zadanie w międzyczasie
  usunięte) → `failed` z komunikatem, nic nie zapisane. Zwraca propozycję z nowym statusem.
- Propozycje zmiany i usunięcia zapisują w payloadzie odcisk celu (`_target`: tytuł i
  czas, dla wydarzeń także `series_id` i `occurrence_date`). SQLite używa ponownie
  numerów usuniętych wierszy (np. po imporcie planu), więc gdy cel przy `apply` nie
  zgadza się z odciskiem → `failed` z komunikatem „Ten element zmienił się od czasu
  propozycji.”. Odcisk nie jest zmienianym polem i API go nie zwraca.
- `POST /api/proposals/{id}/reject` → `rejected`.
- Propozycja nie-`pending` → 409. „Zatwierdź wszystkie” = kolejne `apply` po stronie
  frontendu, w kolejności tworzenia.
- Nakładające się lub sprzeczne propozycje oczekujące są dozwolone; o zgodności decyduje
  walidacja przy `apply` (decyzja projektowa).
- `import_timetable`: `apply` przyjmuje opcjonalnie poprawiony szkic w treści żądania
  (sekcja 7.3). Błąd zapisu (np. bazy) → 503 „Nie udało się zapisać planu zajęć.
  Spróbuj ponownie.”, zmiany wycofane, propozycja zostaje `pending` do ponowienia.

### 6.6 Pozostałe endpointy
- `GET /api/chat` → bieżąca rozmowa: wiadomości z ich propozycjami (z aktualnym statusem)
  oraz `configured` (czy jest klucz).
- `POST /api/chat/new` → nowa rozmowa.

### 6.7 Błędy
- Brak `GEMINI_API_KEY` → `POST /api/chat/messages` i import zdjęć zwracają 503 z
  komunikatem „Brak klucza Gemini. Dodaj GEMINI_API_KEY w pliku backend/.env i uruchom
  aplikację ponownie.”
- Limit darmowego planu (429 od Google) → zdarzenie `error` / 429: „Przekroczono limit
  zapytań darmowego planu Gemini. Spróbuj ponownie za chwilę.”
- Inny błąd modelu lub sieci → „Asystent jest chwilowo niedostępny. Spróbuj ponownie.”
  Wiadomość użytkownika zostaje w historii; częściowa odpowiedź asystenta jest zapisywana
  z dopiskiem o przerwaniu.

## 7. Odczyt planu zajęć ze zdjęć (#23)

### 7.1 Wejście
`POST /api/timetable-import` (multipart): `week_a` (wymagane), `week_b` (opcjonalne),
`calendar` (opcjonalne); JPG/PNG/WebP, do 5 MB każde (walidacja w obu warstwach).

### 7.2 Odczyt
Jedno wywołanie Gemini ze zdjęciami i odpowiedzią w zadanym schemacie JSON (structured
output):
- `semester`: `name`, `start_date`, `end_date` (z kalendarza; bez niego puste),
- `week_labels`: lista `{week_start, label}` (z kalendarza, jeśli podaje tygodnie A/B lub
  przerwy),
- `exceptions`: `{date, kind, swap_weekday, swap_week_label, note, uncertain}`,
- `classes_week_a` i `classes_week_b`: `{subject, form, weekday, start_time, end_time,
  room, lecturer, uncertain}`.

Kod (nie model) łączy zajęcia: identyczne (przedmiot, forma, dzień, godziny, sala) w obu
listach → `weeks = "AB"`, tylko w A → `"A"`, tylko w B → `"B"`; bez zdjęcia B wszystkie
zajęcia z A dostają `"AB"`. Szkic jest walidowany (enumy, godziny, daty) — błędne pozycje
zostają w szkicu z oznaczeniem ⚠ do poprawy, a nie są cicho usuwane. Szkic zapisuje się
jako propozycja `import_timetable` (`pending`), a odpowiedź zwraca jej `id` i szkic.

### 7.3 Zatwierdzenie
`POST /api/proposals/{id}/apply` z poprawionym szkicem: walidacja kompletna (semestr z
datami wymagany); w **jednej transakcji, pod blokadą planu zajęć z części 1**: usunięcie
wyjątków, zajęć cyklicznych (terminy kaskadowo), tygodni; zapis semestru; tygodnie ze
szkicu, brakujące — domyślne na przemian; wyjątki; zajęcia; regeneracja. Wydarzenia i
zadania dodane ręcznie zostają. Zwraca liczbę terminów zajęć.

## 8. Interfejs

### 8.1 Karta czatu (główny ekran, miejsce dotychczasowej atrapy)
- Nagłówek „Asystent” z podpisem „AI · Gemini” i przyciskiem „Nowa rozmowa”.
- Lista wiadomości (użytkownik po prawej, asystent po lewej; tekst z zachowanymi akapitami
  i listami), przewijana; odpowiedź pojawia się na bieżąco; „Asystent pisze…”.
- Karty propozycji pod wiadomością asystenta (szkic z rozmowy):
  ```
  ┌──────────────────────────────────────┐
  │ ➕ Nowe zadanie: Algebra – powtórka   │
  │    śr 3.12, 16:00–17:30 · wysoki     │
  │           [Odrzuć] [Zatwierdź]        │
  └──────────────────────────────────────┘
  ```
  Ikony/prefiksy: „➕ Nowe zadanie”, „➕ Nowe wydarzenie”, „↔ Przesuń”, „✎ Zmień”,
  „🗑 Usuń” (czerwona karta), „🚫 Odwołaj termin”. Po decyzji: „✓ Zatwierdzono”,
  „✗ Odrzucono”, „⚠ Nie udało się: <komunikat>”. Przy ≥ 2 oczekujących kartach jednej
  wiadomości: „Zatwierdź wszystkie”.
- Po zatwierdzeniu: odświeżenie kalendarza i kafelków (istniejące `refresh()`).
- Pole „Napisz do asystenta…” + wysyłanie Enterem; nieaktywne w trakcie odpowiedzi.
- Bez klucza: zamiast pola komunikat z sekcji 6.7.
- Wiadomość powitalna asystenta w pustej rozmowie: „Cześć! W czym pomóc przy planie na ten
  tydzień?”.

### 8.2 Ekran „Plan zajęć”
- Przycisk „📷 Wczytaj ze zdjęć” aktywny; okno z trzema polami (plan tygodnia A — wymagany,
  plan tygodnia B, kalendarz akademicki) i przyciskiem „Odczytaj”; w trakcie: „Odczytuję
  zdjęcia… to może potrwać kilkanaście sekund”.
- Ekran zatwierdzania zamiast zwykłych sekcji: baner „Obecny plan zajęć zostanie
  zastąpiony.”, te same sekcje (semestr, tygodnie A/B, wyjątki, zajęcia) edytowalne
  lokalnie, pozycje ⚠ wyróżnione, przyciski „Anuluj” i „Zatwierdź plan”. Po zatwierdzeniu
  powrót do zwykłego widoku z komunikatem o liczbie terminów.

## 9. Zmiany w organizacji projektu
- Issue #8: tytuł „Endpoint czatu z Gemini i strumieniowaniem (SSE)”, kryteria: pakiet
  `google-genai`, klucz `GEMINI_API_KEY`.
- `README.md`: stack „Google Gemini API (darmowy plan)”, konfiguracja klucza (Google AI
  Studio → `GEMINI_API_KEY` w `backend/.env`), uwaga o prywatności darmowego planu.
- `CLAUDE.md`, `CONTRIBUTING.md`, `.env.example`, `app/config.py`, `tests/test_config.py`:
  `GEMINI_API_KEY`, `GEMINI_MODEL` zamiast `OPENAI_API_KEY`.
- `SCOPE.md`: bez zmian zakresu (asystent i zdjęcia już są w zakresie IN).
- PR-y zamykają #8–#12 i #23.

## 10. Testy i weryfikacja
- **Backend (pytest), bez prawdziwego Gemini:** klient modelu wstrzykiwany (interfejs +
  atrapa zwracająca zaplanowane odpowiedzi i wywołania narzędzi). Przypadki: propozycja
  poprawna → wiersz `pending` i zdarzenie karty; propozycja z błędną datą / strefą /
  nieistniejącym id → błąd wraca do modelu, brak wiersza; limit 5 obrotów; `apply` /
  `reject` / 409 dla nie-`pending`; `apply` po usunięciu celu → `failed`; brak klucza →
  503; 429 od modelu → komunikat o limicie; scalanie zajęć A/B → `AB`; zatwierdzenie
  importu zastępuje plan zajęć i zachowuje ręczne wydarzenia i zadania; REST odrzuca daty
  ze strefą (422).
- **Frontend (Vitest):** parser zdarzeń SSE, tekst kart propozycji, konwersja szkicu
  importu.
- **Ręcznie z prawdziwym kluczem** (klucz wpisuje użytkownik): rozmowa o planie tygodnia;
  „dodaj powtórkę z algebry w środę o 16 na półtorej godziny” → karta → zatwierdzenie →
  zadanie w kalendarzu; przesunięcie i usunięcie z kartą; odrzucenie; wczytanie zdjęć
  przykładowego planu → poprawka → zatwierdzenie.

## 11. Pozostawione implementującemu
- Dokładny format zdarzeń SSE i treść instrukcji systemowej (w ramach zasad z 6.3).
- Struktura modułów (np. `services/assistant.py`, `services/proposals.py`,
  `services/timetable_import.py`, `services/gemini_client.py`).
- Wygląd kart i ekranu zatwierdzania w ramach istniejącego stylu.
- Podział na PR-y (co najmniej: czat + propozycje; odczyt zdjęć).
