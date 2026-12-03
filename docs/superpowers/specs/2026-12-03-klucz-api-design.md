# Klucz Gemini w spakowanej aplikacji i stan asystenta w Ustawieniach — projekt

Issue: #19. Opis issue wspomina klucz „OpenAI”; projekt używa Gemini (spec asystenta).

## Cel

Spakowana aplikacja (#16, później instalator #21) ma działający asystent bez
`backend/.env` na komputerze użytkownika, a Ustawienia pokazują, czy asystent ma klucz.

## Decyzja o kluczu

Klucz jest **wbudowany przy pakowaniu**: `backend/.env` z komputera osoby budującej trafia
do katalogu paczki. W aplikacji nie da się go podać ani zmienić.

Rozważane i odrzucone (pole w Ustawieniach z zapisem w): pliku w katalogu danych,
bazie SQLite, Menedżerze poświadczeń Windows. Powód: instalator trafia do odbiorców
z gotowym kluczem, podmiana nie jest potrzebna.

Ryzyko: klucz leży otwartym tekstem w `_internal\.env` katalogu programu, więc każdy
z instalatorem może go odczytać. Instalatora nie publikujemy (np. GitHub Release);
trafia tylko do prowadzącego i zespołu. Zmiana klucza = przebudowanie paczki.

Bez zmian: klucz nigdy nie trafia do frontendu ani do repozytorium.

## Zmiany

- **Pakowanie** (`backend/week-planner-backend.spec`): jeśli istnieje `backend/.env`,
  dołączany jako dane do katalogu głównego paczki (obok pakietu `app`, gdzie
  `config.py` już go szuka). `scripts/package-backend.js` przed budowaniem wypisuje
  ostrzeżenie „Brak backend/.env — aplikacja będzie bez klucza Gemini.”, gdy pliku nie ma;
  budowanie i tak przechodzi.
- **Backend:** `GET /api/assistant` → `{"configured": bool, "model": str}` z
  `config.GEMINI_API_KEY` i `config.GEMINI_MODEL`. Odpowiedź nigdy nie zawiera klucza.
- **Frontend:** w Ustawieniach sekcja „Asystent AI” (pod „Planowanie”):
  „Klucz Gemini skonfigurowany ✓ · model <model>” albo
  „Brak klucza Gemini — asystent jest wyłączony.” Bez pól do edycji. Błąd pobrania
  → komunikat błędu jak w sekcji Planowanie.
- **README:** w sekcji „Próbne pakowanie” opis dołączania `.env` i ostrzeżenie, by
  nie publikować instalatora.

## Testy

- pytest: `GET /api/assistant` z kluczem i bez; treść odpowiedzi nie zawiera wartości
  klucza.
- Vitest: funkcja tekstu stanu (`assistantStatusText`).
- Ręcznie: `npm run package:backend` z `backend/.env` (u użytkownika) → asystent
  w `start:prod` skonfigurowany; bez `.env` → ostrzeżenie i stan „Brak klucza”.
