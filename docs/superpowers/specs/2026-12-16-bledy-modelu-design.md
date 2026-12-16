# Błędy modelu i limit wiadomości — projekt

Issue: #18.

## Cel

Użytkownik wie, dlaczego asystent nie odpowiedział i co może zrobić, a jedna kopia
aplikacji nie zużyje w krótkim czasie limitu wspólnego, wbudowanego klucza (#19).

## Komunikaty

Wspólne dla czatu i importu zdjęć (`map_error` → `ModelError`):

| Sytuacja | Rozpoznanie | Komunikat |
|---|---|---|
| Brak sieci | `httpx2.NetworkError`, `ConnectionError` | Brak połączenia z internetem. Sprawdź sieć i spróbuj ponownie. |
| Przekroczony czas | `httpx2.TimeoutException`, `TimeoutError`, HTTP 408/504 | Asystent nie odpowiedział na czas. Spróbuj ponownie. |
| Odrzucony klucz | HTTP 401/403, HTTP 400 z `API_KEY_INVALID` | Klucz Gemini jest nieprawidłowy lub wygasł. |
| Limit Google | HTTP 429 | bez zmian |
| Pozostałe | — | bez zmian („chwilowo niedostępny”) |

Pusta odpowiedź: tura bez tekstu i bez propozycji kończy się zwykłą odpowiedzią
„Asystent nie zwrócił odpowiedzi. Spróbuj sformułować prośbę inaczej.”, zapisaną
w historii. Tura z samą propozycją jest poprawna i zostaje bez tekstu.

## Limit wiadomości

- 10 wiadomości w ciągu ostatnich 60 s i 100 w dniu kalendarzowym (czas lokalny).
- Liczone są zapisane wiadomości użytkownika (`chat_messages`), ze wszystkich rozmów:
  restart ani „Nowa rozmowa” niczego nie zeruje, migracja nie jest potrzebna.
- Po przekroczeniu `POST /api/chat/messages` zwraca 429 z polskim komunikatem, zanim
  cokolwiek zapisze lub wyśle. Frontend przywraca wtedy wpisany tekst w polu.
- Import zdjęć nie jest liczony; „Zaplanuj dzień” i „Nie zdążyłem” nie używają modelu.
- Ograniczenie: każda kopia liczy osobno, więc suma użycia wielu osób nie jest objęta.

Odrzucone: licznik w pamięci (zeruje się przy restarcie); sam limit Google (jedna osoba
może zużyć go wszystkim).

## Cache

Nie ma sensu: każde zapytanie zawiera bieżącą godzinę, aktualny plan i historię, więc
się nie powtarza, a stara odpowiedź mogłaby opisywać nieaktualny plan.

## Ponowienie przy przeciążeniu

Dodane po testach końcowych, w których Gemini często odpowiadał kodem 503. Zapytanie
(czat i odczyt zdjęć) jest ponawiane raz, po 2 sekundach, tylko po kodzie 503 i tylko
gdy użytkownik nie dostał jeszcze fragmentu odpowiedzi.

## Poza zakresem

Ponawianie innych błędów (limit, klucz, sieć, czas) i więcej niż jedna dodatkowa próba:
dłuższego przeciążenia nie rozwiążą, a zużywają limit i wydłużają czekanie.
