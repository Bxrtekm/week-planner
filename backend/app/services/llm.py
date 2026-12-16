"""Interfejs modelu czatu niezależny od dostawcy.

Wiadomości dla modelu to słowniki:

- `{"role": "user", "text": str}`
- `{"role": "assistant", "text": str}`
- `{"role": "assistant", "tool_calls": [ToolCall]}` — może mieć też `"text"`, gdy
  model w tym samym obrocie napisał tekst i wywołał narzędzia,
- `{"role": "tool", "id": str, "name": str, "result": dict}` — wynik wywołania
  o danym `id`.
"""

from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Protocol

NOT_CONFIGURED_MESSAGE = (
    "Brak klucza Gemini. Dodaj GEMINI_API_KEY w pliku backend/.env "
    "i uruchom aplikację ponownie."
)
RATE_LIMITED_MESSAGE = (
    "Przekroczono limit zapytań darmowego planu Gemini. Spróbuj ponownie za chwilę."
)
UNAVAILABLE_MESSAGE = "Asystent jest chwilowo niedostępny. Spróbuj ponownie."
OFFLINE_MESSAGE = "Brak połączenia z internetem. Sprawdź sieć i spróbuj ponownie."
TIMEOUT_MESSAGE = "Asystent nie odpowiedział na czas. Spróbuj ponownie."
KEY_REJECTED_MESSAGE = "Klucz Gemini jest nieprawidłowy lub wygasł."


@dataclass
class TextDelta:
    text: str


@dataclass
class ToolCall:
    id: str
    name: str
    args: dict
    # Nieprzezroczysty podpis dostawcy (w Gemini `thought_signature`), który musi
    # wrócić do modelu razem z tym wywołaniem; nie bierze udziału w porównaniach.
    signature: bytes | None = field(default=None, repr=False, compare=False)


@dataclass
class ToolSpec:
    name: str
    description: str
    parameters: dict  # JSON Schema obiektu z argumentami


class ChatModel(Protocol):
    def stream(
        self, *, system: str, messages: list[dict], tools: list[ToolSpec]
    ) -> Iterator[TextDelta | ToolCall]:
        """Strumień jednej odpowiedzi modelu: fragmenty tekstu i wywołania narzędzi.

        Błędy zgłasza wyjątkami `ModelError` (także w trakcie strumienia).
        """
        ...


class VisionModel(Protocol):
    def extract_json(
        self, *, prompt: str, images: list[tuple[bytes, str]], schema: dict
    ) -> dict:
        """Jedno zapytanie ze zdjęciami `(dane, typ MIME)`; odpowiedź w `schema`.

        Zwraca obiekt JSON odpowiedzi. Błędy zgłasza wyjątkami `ModelError`
        (odpowiedź, która nie jest obiektem JSON -> `ModelOutputInvalid`).
        """
        ...


class ModelError(Exception):
    """Błąd modelu; `str(e)` to komunikat po polsku dla użytkownika."""

    default_message = UNAVAILABLE_MESSAGE

    def __init__(self, message: str | None = None):
        super().__init__(message or self.default_message)


class ModelNotConfigured(ModelError):
    default_message = NOT_CONFIGURED_MESSAGE


class ModelRateLimited(ModelError):
    default_message = RATE_LIMITED_MESSAGE


class ModelUnavailable(ModelError):
    default_message = UNAVAILABLE_MESSAGE


class ModelOffline(ModelError):
    default_message = OFFLINE_MESSAGE


class ModelTimeout(ModelError):
    default_message = TIMEOUT_MESSAGE


class ModelKeyRejected(ModelError):
    default_message = KEY_REJECTED_MESSAGE


class ModelOutputInvalid(ModelError):
    """Model odpowiedział, ale nie poprawnym obiektem JSON."""

    default_message = "Model zwrócił nieprawidłową odpowiedź."
