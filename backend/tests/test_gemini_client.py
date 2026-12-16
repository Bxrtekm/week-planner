"""Klient Gemini bez sieci: konwersja wiadomości, odczyt strumienia, błędy."""

from types import SimpleNamespace

import httpx2
import pytest
from google.genai import errors, types

from app import config
from app.services import gemini_client
from app.services.gemini_client import (
    GeminiChatModel,
    GeminiVisionModel,
    get_chat_model,
    get_vision_model,
)
from app.services.llm import (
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
)

SPEC = ToolSpec(
    "list_tasks",
    "Lista zadań",
    {"type": "object", "properties": {"status": {"type": "string"}}},
)


OVERLOADED = errors.ServerError(503, {"error": {"message": "high demand"}})


@pytest.fixture(autouse=True)
def delays(monkeypatch):
    """Testy nie czekają; lista przerw przed ponowieniami."""
    slept = []
    monkeypatch.setattr(gemini_client.time, "sleep", slept.append)
    return slept


def _attempts(monkeypatch, method, *attempts):
    """Podstawia `genai.Client`: każda próba to wynik albo błąd; zwraca ich liczbę."""
    made = []

    def call(**kwargs):
        made.append(kwargs)
        result = attempts[len(made) - 1]
        if isinstance(result, Exception):
            raise result
        return result

    client = SimpleNamespace(models=SimpleNamespace(**{method: call}))
    monkeypatch.setattr(gemini_client.genai, "Client", lambda **kwargs: client)
    return made


def _fake_client(monkeypatch, chunks_or_error):
    """Podstawia `genai.Client`; zwraca listę argumentów kolejnych zapytań."""
    requests = []

    def generate_content_stream(**kwargs):
        requests.append(kwargs)
        if isinstance(chunks_or_error, Exception):
            raise chunks_or_error
        yield from chunks_or_error

    client = SimpleNamespace(
        models=SimpleNamespace(generate_content_stream=generate_content_stream)
    )
    monkeypatch.setattr(gemini_client.genai, "Client", lambda **kwargs: client)
    return requests


def _chunk(*parts):
    return types.GenerateContentResponse(
        candidates=[types.Candidate(content=types.Content(role="model", parts=parts))]
    )


def test_messages_convert_to_gemini_contents():
    call = ToolCall("c1", "list_tasks", {"status": "todo"}, signature=b"sig")
    local = ToolCall("local-1", "list_events", {})
    contents = gemini_client.to_gemini_contents(
        [
            {"role": "user", "text": "Co mam?"},
            {"role": "assistant", "text": "Sprawdzam.", "tool_calls": [call, local]},
            {"role": "tool", "id": "c1", "name": "list_tasks", "result": {"tasks": []}},
            {"role": "tool", "id": "local-1", "name": "list_events", "result": {}},
            {"role": "assistant", "text": "Nic."},
        ]
    )

    assert [c.role for c in contents] == ["user", "model", "user", "model"]
    assert contents[0].parts[0].text == "Co mam?"
    text, first, second = contents[1].parts
    assert text.text == "Sprawdzam."
    assert first.function_call.id == "c1"
    assert first.function_call.name == "list_tasks"
    assert first.function_call.args == {"status": "todo"}
    assert first.thought_signature == b"sig"
    assert second.function_call.id is None  # id nadane lokalnie nie trafia do API
    assert second.thought_signature is None
    responses = [p.function_response for p in contents[2].parts]
    assert [(r.id, r.name, r.response) for r in responses] == [
        ("c1", "list_tasks", {"tasks": []}),
        (None, "list_events", {}),
    ]
    assert contents[3].parts[0].text == "Nic."


def test_contents_merge_adjacent_same_role():
    contents = gemini_client.to_gemini_contents(
        [
            {"role": "user", "text": "Pierwsze"},
            {"role": "user", "text": "Drugie"},
            {"role": "assistant", "text": "Odpowiedź"},
            {"role": "assistant", "text": "Dopisek"},
            {"role": "user", "text": "Trzecie"},
        ]
    )

    assert [c.role for c in contents] == ["user", "model", "user"]
    assert [p.text for p in contents[0].parts] == ["Pierwsze", "Drugie"]
    assert [p.text for p in contents[1].parts] == ["Odpowiedź", "Dopisek"]
    assert [p.text for p in contents[2].parts] == ["Trzecie"]


def test_contents_drop_leading_model_and_empty_messages():
    contents = gemini_client.to_gemini_contents(
        [
            {"role": "assistant", "text": "Ucięta odpowiedź"},
            {"role": "assistant", "text": ""},
            {"role": "user", "text": "Pytanie"},
        ]
    )

    assert [c.role for c in contents] == ["user"]
    assert contents[0].parts[0].text == "Pytanie"


def test_contents_keep_tool_call_pairing_after_merge():
    call = ToolCall("c1", "list_tasks", {})
    contents = gemini_client.to_gemini_contents(
        [
            {"role": "assistant", "text": "Stara odpowiedź"},
            {"role": "user", "text": "Starsze pytanie"},
            {"role": "user", "text": "Co mam?"},
            {"role": "assistant", "text": "", "tool_calls": [call]},
            {"role": "tool", "id": "c1", "name": "list_tasks", "result": {}},
        ]
    )

    assert [c.role for c in contents] == ["user", "model", "user"]
    assert [p.text for p in contents[0].parts] == ["Starsze pytanie", "Co mam?"]
    assert contents[1].parts[0].function_call.id == "c1"
    assert contents[2].parts[0].function_response.id == "c1"


def test_stream_yields_text_and_tool_calls(monkeypatch):
    requests = _fake_client(
        monkeypatch,
        [
            _chunk(types.Part(text="Myślę", thought=True), types.Part(text="Spra")),
            _chunk(types.Part(text="wdzam.")),
            _chunk(
                types.Part(
                    function_call=types.FunctionCall(
                        id="c9", name="propose_delete_task", args={"task_id": 3.0}
                    ),
                    thought_signature=b"podpis",
                ),
                types.Part(function_call=types.FunctionCall(name="list_tasks")),
            ),
        ],
    )

    model = GeminiChatModel("klucz-testowy", "gemini-test")
    items = list(
        model.stream(
            system="Zasady", messages=[{"role": "user", "text": "Hej"}], tools=[SPEC]
        )
    )

    assert items[:2] == [TextDelta("Spra"), TextDelta("wdzam.")]
    delete, listing = items[2:]
    assert delete == ToolCall("c9", "propose_delete_task", {"task_id": 3})
    assert type(delete.args["task_id"]) is int
    assert delete.signature == b"podpis"
    assert listing.name == "list_tasks" and listing.args == {}
    assert listing.id.startswith("local-")

    request = requests[0]
    assert request["model"] == "gemini-test"
    assert request["contents"][0].parts[0].text == "Hej"
    cfg = request["config"]
    assert cfg.system_instruction == "Zasady"
    assert cfg.automatic_function_calling.disable is True
    declaration = cfg.tools[0].function_declarations[0]
    assert declaration.name == "list_tasks"
    assert declaration.parameters_json_schema == SPEC.parameters


BAD_KEY = {
    "error": {
        "code": 400,
        "message": "API key not valid. Please pass a valid API key.",
        "status": "INVALID_ARGUMENT",
        "details": [{"reason": "API_KEY_INVALID"}],
    }
}


@pytest.mark.parametrize(
    "error, expected",
    [
        (errors.ClientError(400, BAD_KEY), ModelKeyRejected),
        (errors.ClientError(401, {"error": {"message": "x"}}), ModelKeyRejected),
        (errors.ClientError(403, {"error": {"message": "x"}}), ModelKeyRejected),
        (errors.ClientError(408, {"error": {"message": "x"}}), ModelTimeout),
        (errors.ServerError(504, {"error": {"message": "x"}}), ModelTimeout),
        (httpx2.ReadTimeout("czas"), ModelTimeout),
        (httpx2.ConnectTimeout("czas"), ModelTimeout),
        (httpx2.ConnectError("dns"), ModelOffline),
        (httpx2.ReadError("zerwane"), ModelOffline),
        (errors.ClientError(429, {"error": {"message": "quota"}}), ModelRateLimited),
        (errors.ClientError(400, {"error": {"message": "bad"}}), ModelUnavailable),
        (errors.ServerError(503, {"error": {"message": "down"}}), ModelUnavailable),
        (ConnectionError("brak sieci"), ModelOffline),
    ],
)
def test_stream_maps_errors(monkeypatch, error, expected):
    _fake_client(monkeypatch, error)
    model = GeminiChatModel("klucz-testowy", "gemini-test")

    with pytest.raises(expected) as raised:
        list(model.stream(system="", messages=[], tools=[]))
    assert str(raised.value) == expected().args[0]


def test_error_messages_tell_user_what_to_do():
    assert str(ModelOffline()) == (
        "Brak połączenia z internetem. Sprawdź sieć i spróbuj ponownie."
    )
    assert str(ModelTimeout()) == (
        "Asystent nie odpowiedział na czas. Spróbuj ponownie."
    )
    assert str(ModelKeyRejected()) == "Klucz Gemini jest nieprawidłowy lub wygasł."


def test_stream_maps_error_raised_after_first_chunk(monkeypatch):
    def chunks():
        yield _chunk(types.Part(text="Część"))
        raise httpx2.ReadError("zerwane")

    _fake_client(monkeypatch, chunks())
    stream = GeminiChatModel("k", "m").stream(system="", messages=[], tools=[])
    assert next(stream) == TextDelta("Część")
    with pytest.raises(ModelOffline):
        next(stream)


def _stream(text):
    return list(
        GeminiChatModel("k", "m").stream(
            system="", messages=[{"role": "user", "text": text}], tools=[]
        )
    )


def test_stream_retries_once_when_gemini_is_overloaded(monkeypatch, delays):
    made = _attempts(
        monkeypatch,
        "generate_content_stream",
        OVERLOADED,
        [_chunk(types.Part(text="Gotowe"))],
    )
    assert _stream("Hej") == [TextDelta("Gotowe")]
    assert len(made) == 2 and made[0] == made[1]
    assert delays == [gemini_client.RETRY_DELAY_S]


def test_stream_gives_up_after_second_overload(monkeypatch, delays):
    made = _attempts(monkeypatch, "generate_content_stream", OVERLOADED, OVERLOADED, [])
    with pytest.raises(ModelUnavailable):
        _stream("Hej")
    assert len(made) == 2 and len(delays) == 1


def test_stream_does_not_retry_after_visible_text(monkeypatch, delays):
    # Druga próba powtórzyłaby tekst, który użytkownik już widzi.
    def chunks():
        yield _chunk(types.Part(text="Część"))
        raise OVERLOADED

    made = _attempts(monkeypatch, "generate_content_stream", chunks(), [])
    stream = GeminiChatModel("k", "m").stream(system="", messages=[], tools=[])
    assert next(stream) == TextDelta("Część")
    with pytest.raises(ModelUnavailable):
        next(stream)
    assert len(made) == 1 and delays == []


@pytest.mark.parametrize(
    "error",
    [
        errors.ClientError(429, {"error": {"message": "quota"}}),
        errors.ClientError(400, BAD_KEY),
        errors.ServerError(504, {"error": {"message": "x"}}),
        httpx2.ReadTimeout("czas"),
        httpx2.ConnectError("dns"),
    ],
)
def test_other_errors_are_not_retried(monkeypatch, delays, error):
    made = _attempts(monkeypatch, "generate_content_stream", error, [])
    with pytest.raises(ModelError):
        _stream("Hej")
    assert len(made) == 1 and delays == []


def test_get_chat_model_requires_key(monkeypatch):
    monkeypatch.setattr(config, "GEMINI_API_KEY", None)
    with pytest.raises(ModelNotConfigured) as raised:
        get_chat_model()
    assert str(raised.value) == (
        "Brak klucza Gemini. Dodaj GEMINI_API_KEY w pliku backend/.env "
        "i uruchom aplikację ponownie."
    )

    _fake_client(monkeypatch, [])
    monkeypatch.setattr(config, "GEMINI_API_KEY", "klucz-testowy")
    assert isinstance(get_chat_model(), GeminiChatModel)


def _fake_vision_client(monkeypatch, response_or_error):
    """Podstawia `genai.Client` z `generate_content`; zwraca listę zapytań."""
    requests = []

    def generate_content(**kwargs):
        requests.append(kwargs)
        if isinstance(response_or_error, Exception):
            raise response_or_error
        return response_or_error

    client = SimpleNamespace(models=SimpleNamespace(generate_content=generate_content))
    monkeypatch.setattr(gemini_client.genai, "Client", lambda **kwargs: client)
    return requests


def _json_response(text):
    return types.GenerateContentResponse(
        candidates=[
            types.Candidate(
                content=types.Content(role="model", parts=[types.Part(text=text)])
            )
        ]
    )


def test_vision_model_sends_images_and_schema(monkeypatch):
    requests = _fake_vision_client(monkeypatch, _json_response('{"weekday": 3.0}'))
    model = GeminiVisionModel("klucz-testowy", "gemini-test")
    schema = {"type": "object", "properties": {"weekday": {"type": "integer"}}}

    result = model.extract_json(
        prompt="Odczytaj", images=[(b"png", "image/png")], schema=schema
    )
    assert result == {"weekday": 3}
    request = requests[0]
    assert request["model"] == "gemini-test"
    parts = request["contents"][0].parts
    assert parts[0].text == "Odczytaj"
    assert parts[1].inline_data.data == b"png"
    assert parts[1].inline_data.mime_type == "image/png"
    assert request["config"].response_mime_type == "application/json"
    assert request["config"].response_json_schema == schema


@pytest.mark.parametrize(
    "response, expected",
    [
        (_json_response("to nie JSON"), ModelOutputInvalid),
        (_json_response("[1, 2]"), ModelOutputInvalid),
        (errors.ClientError(429, {"error": {"message": "quota"}}), ModelRateLimited),
        (ConnectionError("brak sieci"), ModelOffline),
    ],
)
def test_vision_model_maps_errors(monkeypatch, response, expected):
    _fake_vision_client(monkeypatch, response)
    model = GeminiVisionModel("klucz-testowy", "gemini-test")
    with pytest.raises(expected):
        model.extract_json(prompt="", images=[], schema={})


def test_vision_model_retries_once_when_gemini_is_overloaded(monkeypatch, delays):
    model_args = {"prompt": "", "images": [], "schema": {}}
    made = _attempts(
        monkeypatch, "generate_content", OVERLOADED, _json_response('{"a": 1}')
    )
    assert GeminiVisionModel("k", "m").extract_json(**model_args) == {"a": 1}
    assert len(made) == 2 and delays == [gemini_client.RETRY_DELAY_S]

    made = _attempts(monkeypatch, "generate_content", OVERLOADED, OVERLOADED, None)
    with pytest.raises(ModelUnavailable):
        GeminiVisionModel("k", "m").extract_json(**model_args)
    assert len(made) == 2


def test_get_vision_model_requires_key(monkeypatch):
    monkeypatch.setattr(config, "GEMINI_API_KEY", None)
    with pytest.raises(ModelNotConfigured):
        get_vision_model()
    _fake_vision_client(monkeypatch, None)
    monkeypatch.setattr(config, "GEMINI_API_KEY", "klucz-testowy")
    assert isinstance(get_vision_model(), GeminiVisionModel)
