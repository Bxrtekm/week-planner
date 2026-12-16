"""Model czatu na Google Gemini (`google-genai`).

Wywoływanie funkcji jest ręczne (pętlę prowadzi `services/assistant.py`), odpowiedź
przychodzi strumieniem. Odczyt zdjęć (`GeminiVisionModel`) to jedno zapytanie z
odpowiedzią w zadanym schemacie JSON. Przeciążenie Gemini (503) jest raz ponawiane,
każdy inny błąd zapytania od razu zamienia się na `ModelError`.
"""

import json
import logging
import time
import uuid
from collections.abc import Iterator
from typing import Any

import httpx2
from google import genai
from google.genai import errors, types

from app import config
from app.services.llm import (
    ChatModel,
    ModelError,
    ModelKeyRejected,
    ModelNotConfigured,
    ModelOffline,
    ModelOutputInvalid,
    ModelRateLimited,
    ModelTimeout,
    ModelUnavailable,
    TextDelta,
    ToolCall,
    ToolSpec,
    VisionModel,
)

logger = logging.getLogger(__name__)

# Gdy API nie poda id wywołania, nadajemy własne; takie id nie wraca do API.
LOCAL_ID_PREFIX = "local-"
# Limit czasu jednego zapytania (ms); bez niego SDK czeka bez końca.
TIMEOUT_MS = 60_000
# Przerwa przed jedynym ponowieniem po przeciążeniu Gemini (s).
RETRY_DELAY_S = 2


def _api_id(call_id: str) -> str | None:
    return None if call_id.startswith(LOCAL_ID_PREFIX) else call_id


def _integers(value: Any) -> Any:
    """Liczby całkowite z JSON-a Gemini bywają `float` (3.0) — zamienia je na `int`."""
    if isinstance(value, float) and value.is_integer():
        return int(value)
    if isinstance(value, dict):
        return {key: _integers(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_integers(item) for item in value]
    return value


def to_gemini_tool(specs: list[ToolSpec]) -> types.Tool:
    return types.Tool(
        function_declarations=[
            types.FunctionDeclaration(
                name=spec.name,
                description=spec.description,
                parameters_json_schema=spec.parameters,
            )
            for spec in specs
        ]
    )


def to_gemini_contents(messages: list[dict]) -> list[types.Content]:
    """Neutralne wiadomości -> `Content` Gemini.

    Asystent to rola `model`; wyniki narzędzi to części `function_response` w
    jednej wiadomości `user` (kolejne wyniki są łączone).

    Gemini wymaga naprzemiennych ról zaczynających się od `user`, a historia może
    zaczynać się od odpowiedzi asystenta (okno ostatnich wiadomości) albo mieć dwie
    wiadomości z rzędu tej samej roli (np. pominięta tura z samymi narzędziami).
    Dlatego sąsiednie treści tej samej roli są scalane (części w tej samej
    kolejności, więc wywołania narzędzi wciąż poprzedzają swoje wyniki), puste są
    pomijane, a początkowe treści `model` odrzucane.
    """
    contents: list[types.Content] = []
    for message in messages:
        if message["role"] == "tool":
            part = types.Part(
                function_response=types.FunctionResponse(
                    id=_api_id(message["id"]),
                    name=message["name"],
                    response=message["result"],
                )
            )
            last = contents[-1] if contents else None
            if last is not None and last.parts and last.parts[-1].function_response:
                last.parts.append(part)
            else:
                contents.append(types.Content(role="user", parts=[part]))
            continue
        parts = []
        if message.get("text"):
            parts.append(types.Part(text=message["text"]))
        for call in message.get("tool_calls", ()):
            parts.append(
                types.Part(
                    function_call=types.FunctionCall(
                        id=_api_id(call.id), name=call.name, args=call.args
                    ),
                    thought_signature=call.signature,
                )
            )
        role = "model" if message["role"] == "assistant" else "user"
        contents.append(types.Content(role=role, parts=parts))
    return _alternating(contents)


def _alternating(contents: list[types.Content]) -> list[types.Content]:
    merged: list[types.Content] = []
    for content in contents:
        if not content.parts:
            continue
        if not merged and content.role == "model":
            continue
        if merged and merged[-1].role == content.role:
            merged[-1].parts.extend(content.parts)
        else:
            merged.append(content)
    return merged


def _parse_chunk(
    chunk: types.GenerateContentResponse,
) -> Iterator[TextDelta | ToolCall]:
    if not chunk.candidates or chunk.candidates[0].content is None:
        return
    for part in chunk.candidates[0].content.parts or ():
        call = part.function_call
        if call is not None:
            yield ToolCall(
                id=call.id or f"{LOCAL_ID_PREFIX}{uuid.uuid4().hex}",
                name=call.name or "",
                args=_integers(call.args or {}),
                signature=part.thought_signature,
            )
        elif part.text and not part.thought:
            yield TextDelta(part.text)


def map_error(error: Exception) -> ModelError:
    """Błąd API albo sieci (SDK przepuszcza wyjątki `httpx2`) -> `ModelError`."""
    if isinstance(error, errors.APIError):
        if error.code == 429:
            return ModelRateLimited()
        if error.code in (408, 504):
            return ModelTimeout()
        # Zły klucz Gemini zgłasza kodem 400, tak samo jak błędne zapytanie.
        if error.code in (401, 403) or (
            error.code == 400 and "API_KEY_INVALID" in str(error.details)
        ):
            return ModelKeyRejected()
        return ModelUnavailable()
    if isinstance(error, (httpx2.TimeoutException, TimeoutError)):
        return ModelTimeout()
    if isinstance(error, (httpx2.NetworkError, ConnectionError)):
        return ModelOffline()
    return ModelUnavailable()


def _wait_if_overloaded(error: Exception) -> bool:
    """Po przeciążeniu Gemini (503) czeka chwilę; `True` = warto ponowić zapytanie."""
    if not (isinstance(error, errors.APIError) and error.code == 503):
        return False
    logger.warning("Gemini przeciążony, ponawiam za %s s: %r", RETRY_DELAY_S, error)
    time.sleep(RETRY_DELAY_S)
    return True


class GeminiChatModel:
    def __init__(self, api_key: str, model: str):
        self._client = genai.Client(
            api_key=api_key, http_options=types.HttpOptions(timeout=TIMEOUT_MS)
        )
        self._model = model

    def stream(
        self, *, system: str, messages: list[dict], tools: list[ToolSpec]
    ) -> Iterator[TextDelta | ToolCall]:
        request_config = types.GenerateContentConfig(
            system_instruction=system,
            tools=[to_gemini_tool(tools)] if tools else None,
            automatic_function_calling=types.AutomaticFunctionCallingConfig(
                disable=True
            ),
        )
        contents = to_gemini_contents(messages)
        can_retry = True
        while True:
            try:
                for chunk in self._client.models.generate_content_stream(
                    model=self._model, contents=contents, config=request_config
                ):
                    for item in _parse_chunk(chunk):
                        # Druga próba powtórzyłaby to, co już przekazaliśmy dalej.
                        can_retry = False
                        yield item
                return
            except Exception as e:  # API, sieć, przerwany strumień
                if can_retry and _wait_if_overloaded(e):
                    can_retry = False
                    continue
                logger.warning("Zapytanie do Gemini nie powiodło się: %r", e)
                raise map_error(e) from e


def get_chat_model() -> ChatModel:
    """Model z ustawień; bez klucza -> `ModelNotConfigured`."""
    if not config.GEMINI_API_KEY:
        raise ModelNotConfigured()
    return GeminiChatModel(config.GEMINI_API_KEY, config.GEMINI_MODEL)


class GeminiVisionModel:
    def __init__(self, api_key: str, model: str):
        self._client = genai.Client(
            api_key=api_key, http_options=types.HttpOptions(timeout=TIMEOUT_MS)
        )
        self._model = model

    def extract_json(
        self, *, prompt: str, images: list[tuple[bytes, str]], schema: dict
    ) -> dict:
        parts = [types.Part(text=prompt)]
        parts += [
            types.Part.from_bytes(data=data, mime_type=mime_type)
            for data, mime_type in images
        ]
        request_config = types.GenerateContentConfig(
            response_mime_type="application/json",
            response_json_schema=schema,
        )

        def generate() -> str | None:
            return self._client.models.generate_content(
                model=self._model,
                contents=[types.Content(role="user", parts=parts)],
                config=request_config,
            ).text

        try:
            try:
                text = generate()
            except errors.APIError as e:
                if not _wait_if_overloaded(e):
                    raise
                text = generate()
        except Exception as e:  # API, sieć
            logger.warning("Odczyt zdjęć przez Gemini nie powiódł się: %r", e)
            raise map_error(e) from e
        try:
            result = json.loads(text or "")
        except ValueError as e:
            raise ModelOutputInvalid() from e
        if not isinstance(result, dict):
            raise ModelOutputInvalid()
        return _integers(result)


def get_vision_model() -> VisionModel:
    """Model odczytu zdjęć z ustawień; bez klucza -> `ModelNotConfigured`."""
    if not config.GEMINI_API_KEY:
        raise ModelNotConfigured()
    return GeminiVisionModel(config.GEMINI_API_KEY, config.GEMINI_MODEL)
