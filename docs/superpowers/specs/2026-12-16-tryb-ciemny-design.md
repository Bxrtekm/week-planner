# Tryb ciemny — projekt

Issue: #20.

## Cel

Przełącznik jasny/ciemny/systemowy, wybór zapamiętany między uruchomieniami, wszystkie
widoki czytelne w obu motywach.

## Wybór i zapis

- Ustawienia, sekcja „Wygląd” na górze: „Jasny”, „Ciemny”, „Systemowy”. Działa od razu.
- Wartości `light` / `dark` / `system`, domyślnie `system` (śledzi zmianę motywu
  systemu także w trakcie działania).
- Kolumna `theme` w tabeli `preferences` (migracja 0004) i `GET`/`PUT
  /api/preferences/theme` → `{"theme": ...}`. Osobny adres, żeby zapis motywu
  i godzin nauki nie nadpisywały się nawzajem; `/api/preferences` bez zmian.
- Nieudany zapis: wraca poprzedni motyw i pojawia się komunikat błędu.

Odrzucone: `localStorage` (spakowana aplikacja startuje na losowym porcie, a pamięć
przeglądarki jest osobna dla każdego adresu, więc wybór by znikał) oraz plik Electrona
(wymaga nowego kanału między oknem a Electronem).

## Start

`main.jsx` pobiera motyw przed pierwszym renderowaniem. Błąd albo brak odpowiedzi w 2 s
→ `system`. Tło okna Electrona i strony przed startem wynika z motywu systemu.

## Kolory

- `data-theme="light|dark"` na `<html>`, zmienne CSS w `styles.css`, wariant `dark:`
  Tailwinda oparty na tym atrybucie, `color-scheme` dla pól daty, list i pasków przewijania.
- Nowe tokeny: `surface` (karty, okna, pola), `danger` (tekst błędu), `accent`
  (fiolet jako tekst; `primary` zostaje tłem pod białym tekstem).
- Kontrast tekstu co najmniej 4,5:1 w obu motywach.
