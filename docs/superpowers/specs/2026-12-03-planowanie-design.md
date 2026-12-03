# Część 3: planowanie dnia, przeplanowanie i preferencje — projekt

Data: 2026-12-03
Repozytorium: https://github.com/Bxrtekm/week-planner
Źródła: `docs/plan-realizacji.pdf`, `SCOPE.md`, specyfikacje części 1
(`2026-11-18-planer-bez-ai-design.md`) i części 2 (`2026-12-02-asystent-ai-design.md`)
Issues: #13, #14, #15 (Tydzień 4). Issue #16 (próbne pakowanie PyInstallerem) ma osobną,
krótką specyfikację i osobny PR.

## 1. Intencja

Główna funkcja aplikacji: „zaplanuj mi dzień”. Student ma zadania z szacowanym czasem,
priorytetem i terminem oraz kalendarz z zajęciami i wydarzeniami. Aplikacja wyznacza wolne
okna w wybranym dniu i układa w nich niezaplanowane zadania. Wynik to **jedna karta
propozycji** z całym harmonogramem, którą student zatwierdza albo odrzuca. Gdy student nie
zdążył zrobić zaplanowanych zadań, „Nie zdążyłem” przenosi je na najbliższe wolne okna,
również jako jedna karta do zatwierdzenia. Planowanie bierze pod uwagę preferencje: godziny
nauki i długość przerw.

## 2. Cele, nie-cele, anty-cele

**Cele**
- Wyznaczanie wolnych okien w dniu na podstawie wydarzeń, zaplanowanych zadań, godzin nauki
  i przerw (#13).
- Ułożenie harmonogramu niezaplanowanych zadań według terminu, priorytetu i szacowanego
  czasu; walidacja (bez nakładania się, w godzinach nauki) i zapis po potwierdzeniu (#13).
- „Nie zdążyłem”: niewykonane zadania z minionym blokiem w kalendarzu przenoszone na
  kolejne wolne okna, pokazane jako propozycja (#14).
- Ekran preferencji (godziny nauki w dni robocze i w weekend, przerwa), zapis w SQLite,
  użycie przy planowaniu (#15).
- Asystent w czacie może poprosić o to samo („zaplanuj mi jutro”, „nie zdążyłem”) — tym
  samym algorytmem.

**Nie-cele (część 3)**
- Dzielenie długich zadań na kilka bloków (decyzja użytkownika). Zadanie, które nie mieści
  się w całości w żadnym wolnym oknie, trafia na listę „nie mieści się” z podpowiedzią, żeby
  podzielić je ręcznie na mniejsze zadania.
- Układanie planu przez model (decyzja użytkownika: algorytm w kodzie).
- Planowanie wielu dni naraz przyciskiem „Zaplanuj dzień” (jeden dzień na raz; tylko
  „Nie zdążyłem” szuka okien w kolejnych dniach).
- Inteligentne heurystyki typu „trudne zadania rano”, wiele okien nauki w ciągu dnia,
  różne godziny dla każdego dnia tygodnia.
- Pakowanie aplikacji (#16 — osobno), tryb ciemny, powiadomienia (część 4).

**Anty-cele**
- Jakakolwiek zmiana zadań bez kliknięcia „Zatwierdź plan”.
- Częściowo zapisany plan: zatwierdzenie zapisuje wszystkie bloki albo żaden.
- Zapisany blok, który nakłada się na wydarzenie lub inne zadanie, wychodzi poza godziny
  nauki albo dotyczy zadania zmienionego od czasu propozycji.
- Wymaganie klucza Gemini do planowania przyciskiem — działa bez modelu.
- Przesuwanie zadań już zaplanowanych w przyszłości (plan je omija) i zadań zrobionych.

## 3. Ograniczenia

- Wszystkie zasady z `CLAUDE.md` i `CONTRIBUTING.md` (endpointy pod `/api`, czasy naiwne
  lokalne, polski w UI i dokumentacji, PR z zielonym CI, bez odwołań do zewnętrznych
  repozytoriów i innych projektów).
- Model danych zadania bez zmian: jeden blok na zadanie (`scheduled_start`,
  `scheduled_end`), statusy `todo` / `done`.
- Zmiany planu tylko przez propozycje i `POST /api/proposals/{id}/apply` (część 2).
- Algorytm jest czystą funkcją (bez bazy, bez zegara), testowaną jednostkowo, jak
  `services/timetable.py` w części 1.
- Termin: część 3 ma zmieścić się w Tygodniu 4 planu realizacji.

## 4. Podejścia (decyzje użytkownika)

| Decyzja | Wybór | Odrzucone |
|---|---|---|
| Kto układa plan | **Algorytm w kodzie**; asystent dostaje narzędzia wywołujące ten sam algorytm | Model układa plan z wolnych okien — mniej przewidywalny, wymaga klucza i limitu zapytań |
| Długie zadania | **Bez dzielenia**: zadanie tylko w całości, inaczej „nie mieści się” | Bloki zadań (nowa tabela, zmiany w kalendarzu, kartach i „nie zdążyłem”) — za duże na termin |
| Forma wyniku | **Jedna karta „Plan dnia”** (nowy rodzaj propozycji), zapis wszystko albo nic, walidacja całego planu przy zatwierdzeniu | Osobna karta „Przesuń” na każde zadanie — można zapisać pół planu, każda karta sprawdzana osobno |

Pozostałe ustalenia zaakceptowane przez użytkownika jako propozycje:
- planowane są zadania `todo` bez bloku w kalendarzu, na wybrany dzień (domyślnie dziś, od
  bieżącej godziny);
- kolejność: zadania po terminie najpierw, potem najbliższy termin, potem priorytet, potem
  dłuższe zadania;
- preferencje: godziny nauki osobno dla dni roboczych i weekendu, przerwa między blokami;
- przycisk „Zaplanuj dzień” na stronie planu, przycisk „Nie zdążyłem”, narzędzie asystenta.

## 5. Preferencje (#15)

**Model danych — migracja Alembic `0003`**, tabela `preferences` z jednym wierszem
(`id = 1`):

| Pole | Typ | Domyślnie |
|---|---|---|
| `weekday_start` | `TIME` | 08:00 |
| `weekday_end` | `TIME` | 20:00 |
| `weekend_start` | `TIME` | 10:00 |
| `weekend_end` | `TIME` | 18:00 |
| `break_minutes` | `INTEGER` | 15 |

Wiersz z wartościami domyślnymi tworzy migracja (albo pierwszy odczyt — decyzja
implementującego). Dni robocze = poniedziałek–piątek, weekend = sobota i niedziela. Dzień
wolny z kalendarza akademickiego (`day_off`) nie zmienia godzin nauki (decyzja projektowa:
student uczy się też w dni wolne od zajęć, w godzinach dnia roboczego).

**API**
- `GET /api/preferences` → obiekt z polami jak wyżej (godziny `HH:MM:SS`).
- `PUT /api/preferences` → zapis całego obiektu; walidacja: początek < koniec (dla obu
  par), `break_minutes` 0–120. Błąd → 422 z komunikatem po polsku.

**Ekran** „Ustawienia” (dziś pusty): sekcja „Planowanie” z polami „Godziny nauki w dni
robocze” (od–do), „Godziny nauki w weekend” (od–do), „Przerwa między blokami (min)” i
przyciskiem „Zapisz”; po zapisie komunikat „Zapisano preferencje.”.

## 6. Algorytm (#13, #14)

Moduł `backend/app/services/scheduling.py`, czyste funkcje.

### 6.1 Wolne okna dnia
`free_slots(day, window, busy, break_minutes, not_before) -> list[(start, end)]`
- `window` — godziny nauki tego dnia (z preferencji, dzień roboczy/weekend).
- `busy` — przedziały zajęte tego dnia: wydarzenia nieodwołane (w tym terminy zajęć) oraz
  bloki zadań już zaplanowanych (dowolny status), przycięte do dnia. Wydarzenia o północy
  przechodzące na kolejny dzień liczą się w obu dniach w części, która w nie wpada.
- Każdy zajęty przedział jest poszerzany o `break_minutes` z obu stron (przerwa przed i po
  wydarzeniu lub bloku); granice okna nauki nie wymagają przerwy.
- `not_before` — dla dzisiejszego dnia bieżąca godzina zaokrąglona w górę do pełnych
  5 minut; dla dni przyszłych brak; dla dni minionych planowanie jest odrzucane (422
  „Nie można planować dnia, który już minął.”).
- Wynik: posortowane, rozłączne okna dłuższe niż 0 minut.

### 6.2 Ułożenie zadań
`schedule(tasks, slots, break_minutes) -> (placed, unplaced)`
- Kolejność zadań: najpierw zadania z terminem w przeszłości (względem początku
  planowanego dnia), potem rosnąco termin (bez terminu na końcu), potem priorytet
  (`high` > `medium` > `low`), potem dłuższe `estimated_minutes`, na końcu `id` (stabilność).
- Każde zadanie trafia na początek najwcześniejszego okna, w którym mieści się w całości;
  okno jest skracane o blok i przerwę `break_minutes` po nim.
- Zadanie, które nigdzie się nie mieści → `unplaced` z powodem „nie mieści się dziś
  (N min)”.
- Blok kończący się po terminie zadania jest umieszczany mimo to i oznaczony
  `after_deadline: true` (karta pokazuje ⚠ „po terminie”). Decyzja projektowa: lepiej
  pokazać spóźniony blok niż go ukryć.
- Brak zadań do zaplanowania → brak propozycji, komunikat „Nie ma zadań do zaplanowania.”.
- Są zadania, ale żadne się nie mieści (`placed` puste) → brak propozycji, komunikat
  „Żadne zadanie nie mieści się dziś w godzinach nauki.” (dla 6.4: „… w najbliższych
  7 dniach …”). Decyzja projektowa: karta bez bloków nie miałaby czego zatwierdzać.

### 6.3 Plan dnia (#13)
Zadania wejściowe: `status = todo`, `scheduled_start IS NULL`. Dzień: parametr `date`
(domyślnie dziś). Wynik: propozycja `schedule_plan` z `mode = "day"`.

### 6.4 Nie zdążyłem (#14)
Zadania wejściowe: `status = todo` i `scheduled_end` < teraz (blok w kalendarzu minął, a
zadanie nie jest zrobione). Ich stare bloki **nie** liczą się jako zajęte. Okna szukane od
teraz przez najbliższe 7 dni (dziś od bieżącej godziny, kolejne dni od początku godzin
nauki); każde zadanie trafia do najwcześniejszego wolnego okna w tym zakresie, w tej samej
kolejności co w 6.2. Zadanie bez miejsca w tym zakresie → `unplaced` z powodem „nie
mieści się w najbliższych 7 dniach (N min)”. Brak takich zadań → komunikat „Nie ma niewykonanych zadań do
przeniesienia.”. Wynik: propozycja `schedule_plan` z `mode = "catch_up"`.

## 7. Propozycja `schedule_plan`

Nowy rodzaj propozycji (rozszerza listę z części 2 i ograniczenie `ck_proposals_kind` —
migracja `0003`). Payload:

```json
{
  "mode": "day",
  "date": "2026-12-09",
  "items": [
    {"task_id": 4, "title": "Sprawozdanie z fizyki", "start": "2026-12-09T10:00:00",
     "end": "2026-12-09T11:30:00", "after_deadline": false, "_target": {"…": "…"}}
  ],
  "unplaced": [
    {"task_id": 7, "title": "Projekt z baz danych", "reason": "nie mieści się dziś (180 min)"}
  ]
}
```

`date` tylko dla `mode = "day"`. `_target` to odcisk zadania jak w części 2 (sekcja 6.5),
ukrywany przez API. `summary` np. „Plan dnia · śr 9.12: 2 zadania, 1 nie mieści się” albo
„Przeplanowanie: 3 zadania”.

**Zatwierdzenie** (`POST /api/proposals/{id}/apply`, bez treści) — w jednej transakcji:
1. dla każdej pozycji: zadanie istnieje, ma `status = todo`, odcisk się zgadza;
2. bloki nie nakładają się na siebie ani na aktualne wydarzenia nieodwołane i bloki innych
   zadań (bez przerw — przerwy są wskazówką planowania, nie warunkiem zapisu);
3. każdy blok mieści się w aktualnych godzinach nauki swojego dnia;
4. zapis `scheduled_start`/`scheduled_end` wszystkich pozycji.

Dowolny błąd → nic nie zapisane, status `failed` z komunikatem „Plan jest nieaktualny:
<powód>. Ułóż go ponownie.” (np. „Sprawozdanie z fizyki nakłada się na Wykład z analizy”).
Plan bez pozycji nie powstaje (sekcja 6.2). Wymagania z części 2 (409 dla rozpatrzonej
propozycji, atomowe zajęcie statusu) obowiązują bez zmian.

## 8. Wywołanie

**Przyciski (bez modelu)**
- `POST /api/planning/day` z `{"date": "YYYY-MM-DD"}` (pole opcjonalne, domyślnie dziś) →
  201 z propozycją albo 200 `{"message": "…"}` (komunikaty z sekcji 6.2); dzień miniony →
  422.
- `POST /api/planning/catch-up` → 201 z propozycją albo 200 z komunikatem z sekcji 6.4.
- Utworzona propozycja trafia do **bieżącej rozmowy czatu** jako wiadomość asystenta
  („Oto propozycja planu na śr 9.12:” / „Oto propozycja przeniesienia niewykonanych
  zadań:”) z kartą — decyzja projektowa: jedno miejsce na wszystkie karty, ta sama obsługa
  zatwierdzania. Działa bez klucza Gemini (wiadomość tworzy backend, nie model). Model
  widzi ją później w historii z wynikiem propozycji, jak w części 2.

**Strona planu**: przyciski „🗓 Zaplanuj dzień” (planuje dzień zaznaczony w kalendarzu,
gdy to dziś lub przyszłość, inaczej dziś) i „🔁 Nie zdążyłem” (aktywny, gdy są zadania
`todo` z minionym blokiem). Po kliknięciu czat odświeża rozmowę; komunikat 200 pokazuje
się w czacie jako wiadomość asystenta albo jako krótka informacja przy przyciskach —
decyzja implementującego.

**Asystent**: narzędzia `propose_day_plan(date?)` i `propose_catch_up()` tworzą tę samą
propozycję (wewnątrz bieżącej odpowiedzi asystenta, jak inne `propose_*`). Brak zadań →
wynik narzędzia z komunikatem, bez propozycji. Instrukcja systemowa: na prośby o
zaplanowanie dnia lub „nie zdążyłem” używa tych narzędzi zamiast układać plan sam.

## 9. Karta „Plan dnia”

```
🗓 Plan dnia · śr 9.12
10:00–11:30  Sprawozdanie z fizyki
13:15–14:00  Algebra – powtórka  ⚠ po terminie
Nie mieści się dziś: Projekt z baz danych (180 min) — podziel je na mniejsze zadania
[Odrzuć] [Zatwierdź plan]
```

Dla `catch_up` tytuł „🔁 Przeplanowanie” i godziny z dniem („czw 10.12, 10:00–11:30”).
Status po rozpatrzeniu jak w części 2 („✓ Zatwierdzono”, „Odrzucono”, „Nie udało się:
…”). „Zatwierdź wszystkie” w czacie obejmuje też tę kartę. Po zatwierdzeniu kalendarz i
lista zadań odświeżają się (jak w części 2).

## 10. Testy i weryfikacja

- `scheduling.py`: okna (wydarzenia, bloki zadań, przerwy, granice okna, `not_before`,
  wydarzenie przez północ, brak wolnego czasu); kolejność; zadanie za długie; po terminie;
  przeplanowanie w kolejny dzień i limit 7 dni.
- API: preferencje (domyślne, zapis, walidacja 422); plan dnia (201, brak zadań 200, dzień
  miniony 422); catch-up; zatwierdzenie (zapis wszystkich bloków; kolizja z nowym
  wydarzeniem → `failed` i nic nie zapisane; zadanie zrobione w międzyczasie → `failed`).
- Asystent: narzędzia z atrapą modelu tworzą propozycję `schedule_plan`.
- Frontend: formatowanie karty (Vitest), walidacja formularza preferencji.
- Ręcznie: zaplanowanie dnia z zajęciami, zatwierdzenie, „Nie zdążyłem” po minięciu bloku.

## 11. Pozostawione implementującemu

Dokładny kształt modułu i nazw funkcji poza tymi z sekcji 6, wygląd formularza preferencji
w ramach istniejących komponentów, miejsce pokazania komunikatu „brak zadań”, sposób
utworzenia wiersza domyślnych preferencji, treść wiadomości asystenta przy karcie.
