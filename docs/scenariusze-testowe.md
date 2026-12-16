# Scenariusze testowe end-to-end

Scenariusze sprawdzają główne funkcje w działającej aplikacji. Testy automatyczne
(`pytest`, `npm test`) opisuje [README](../README.md#testy-i-lint).

## Wykonanie

- **Data:** 16.12.2026 (środa, tydzień B), Windows 11.
- **Wersja:** gałąź `feature/testy-koncowe`, zbudowany frontend serwowany przez backend.
- **Sposób:** Claude Code w przeglądarce, na tymczasowej bazie ze zmyślonymi danymi.
  Wcześniej tego samego dnia wykonano scenariusz 10 (na zainstalowanej aplikacji) oraz
  kroki 2 i 5 scenariusza 9.
- **Model:** prawdziwy Gemini (`gemini-3.5-flash-lite`), o ile nie zaznaczono inaczej.

| # | Scenariusz | Wynik |
|---|---|---|
| 1 | Zadania | ✅ |
| 2 | Wydarzenia, widok dnia i tygodnia | ✅ |
| 3 | Plan zajęć: tygodnie A/B i wyjątki | ✅ |
| 4 | Czat: dodanie, przesunięcie i usunięcie zadania | ✅ po poprawce |
| 5 | Czat: pytania o plan | ✅ po poprawce |
| 6 | „Zaplanuj dzień” i nieaktualny plan | ✅ |
| 7 | „Nie zdążyłem” | ✅ |
| 8 | Plan zajęć ze zdjęć | ✅, wielokrotne przeciążenie Gemini |
| 9 | Błędy asystenta i limit wiadomości | ✅ |
| 10 | Uruchomienie, zapis danych, motyw | ✅ |

## Scenariusze

### 1. Zadania

1. „+ Dodaj zadanie”, „Zapisz” bez danych → komunikaty o brakującym tytule i czasie.
2. Wpisz tytuł, czas, termin i priorytet, zapisz → zadanie jest w zakładce „Zadania”.
3. Zaznacz zadanie jako zrobione → licznik zadań spada o 1.

### 2. Wydarzenia, widok dnia i tygodnia

1. „+ Dodaj wydarzenie” z końcem przed początkiem → „Koniec musi być po początku”.
2. Popraw koniec, zapisz → wydarzenie jest w siatce tygodnia.
3. Kliknij wydarzenie, zmień tytuł → siatka pokazuje nowy tytuł.
4. Usuń wydarzenie → aplikacja pyta o potwierdzenie, potem znika ono z siatki.
5. Przełącz „Dzień” i „Tydzień” → widok dnia pokazuje tylko wybrany dzień.

### 3. Plan zajęć: tygodnie A/B i wyjątki

1. Zapisz semestr 1.10.2026 – 31.01.2027 → tygodnie ustawiają się na przemian A i B.
2. Dodaj zajęcia: Fizyka (pon, A), Chemia (wt, B), Algebra (śr, A i B) → w tygodniu B
   widać Chemię i Algebrę, w następnym Fizykę i Algebrę.
3. Dodaj dzień wolny w środę 16.12 → Algebra znika z tego dnia.
4. Dodaj zamianę: piątek 18.12 jak poniedziałek A → w piątek pojawia się Fizyka.

### 4. Czat: dodanie, przesunięcie i usunięcie zadania

1. „Dodaj zadanie: projekt z programowania, 90 minut, termin w piątek o 18:00, wysoki
   priorytet” → karta z poprawnymi danymi; po „Zatwierdź” zadanie jest na liście.
2. „Zaplanuj ten projekt na jutro od 16:00” → karta pokazuje dzień i godziny.
3. „Przesuń go na godzinę 18:00” → karta „16:00 → 18:00”, po zatwierdzeniu nowy czas.
4. „Usuń zadanie …” i „Odrzuć” → zadanie zostaje; po „Zatwierdź” znika.
5. „Dodaj spotkanie z promotorem jutro od 10 do 11 w sali 5”, potem „Odwołaj spotkanie
   z promotorem” → wydarzenie pojawia się i znika po zatwierdzeniu.

Znaleziony i poprawiony błąd: karta pierwszego zaplanowania nie pokazywała czasu.

### 5. Czat: pytania o plan

1. „Co mam zaplanowane jutro?” → odpowiedź zgodna z siatką.
2. „Dodaj zadanie: nauka na kolokwium” → asystent dopytuje o czas, zamiast zgadywać.
3. Po rozmowie o piątku zapytaj „Co mam jutro?” → odpowiedź dotyczy czwartku.
4. Długa rozmowa przewija się wewnątrz karty czatu i nie wydłuża strony.

Znalezione i poprawione błędy: „jutro” liczone od piątku z wcześniejszej wiadomości,
wewnętrzne numery `id` w odpowiedziach, gwiazdki zamiast pogrubień, czat rozciągający
stronę. Po poprawce krok 3 sprawdzono dwa razy w nowej rozmowie, za każdym razem poprawnie.
W rozmowie, w której model już się pomylił, powtarzał swój błąd; pomaga „Nowa rozmowa”.

### 6. „Zaplanuj dzień” i nieaktualny plan

1. „Zaplanuj mi jutrzejszy dzień” w czacie → zadania ułożone przed terminami, z przerwami,
   z ominięciem spotkania.
2. Przycisk „Zaplanuj dzień” → karta z planem na dziś, od bieżącej godziny.
3. Przed zatwierdzeniem dodaj wydarzenie w tym samym czasie, potem „Zatwierdź plan” →
   „Plan jest nieaktualny: … Ułóż go ponownie.”, nic nie zostaje zapisane.

### 7. „Nie zdążyłem”

1. Zaplanuj zadanie na wczoraj i nie oznaczaj go jako zrobione.
2. Przycisk „Nie zdążyłem” albo „Nie zdążyłem zrobić wczorajszych zadań” w czacie → karta
   z najbliższym wolnym terminem; po zatwierdzeniu zadanie jest w nowym miejscu.

### 8. Plan zajęć ze zdjęć

1. „Wczytaj ze zdjęć”: tydzień A, tydzień B i kalendarz (wygenerowane obrazki z tabelami).
2. Ekran sprawdzania pokazuje semestr, 18 tygodni A/B, święto, zamianę i 4 zajęcia.
3. „Zatwierdź plan” → „W kalendarzu jest 51 terminów zajęć”; ręczne wydarzenie zostaje.

Odczyt był bezbłędny. Cały scenariusz przeszedł na modelu `gemini-3.5-flash`; na domyślnym
`gemini-3.5-flash-lite` sprawdzono sam odczyt, z takim samym wynikiem. Wcześniej kilkanaście
prób skończyło się błędem 503 (przeciążenie po stronie Google). Nie sprawdzono prawdziwych
fotografii ani pisma odręcznego.

### 9. Błędy asystenta i limit wiadomości

1. Bez klucza → czat wyjaśnia brak klucza, „Zaplanuj dzień” nadal działa.
2. Z błędnym kluczem → „Klucz Gemini jest nieprawidłowy lub wygasł.”
3. Bez połączenia z Google → „Brak połączenia z internetem. …”
4. Przeciążenie Gemini → „Asystent jest chwilowo niedostępny. …”; otrzymana już propozycja
   zostaje i da się ją zatwierdzić.
5. 11. wiadomość w ciągu minuty → komunikat o limicie, tekst wraca do pola.

### 10. Uruchomienie, zapis danych, motyw

1. Zainstaluj i uruchom aplikację → działa bez ręcznego startu backendu.
2. Dodaj zadanie, zamknij i uruchom ponownie → zadanie zostaje.
3. Uruchom drugą kopię → zamyka się, zostaje jedno okno.
4. Wybierz motyw i uruchom ponownie → wybór zostaje.
5. Zainstaluj ponownie przy działającej aplikacji → dane zostają.
