"""Atrapy do testów asystenta (bez prawdziwego modelu)."""

import copy

from app.services.llm import TextDelta, ToolCall, ToolSpec


class FakeChatModel:
    """Model z zaplanowanymi odpowiedziami: kolejne listy na kolejne `stream`.

    Element `Exception` w liście jest rzucany w tym miejscu strumienia. Każde
    wywołanie zapisuje kopię otrzymanych danych w `calls`
    (`{"system", "messages", "tools"}`).
    """

    def __init__(self, script: list[list[TextDelta | ToolCall | Exception]]):
        self.script = list(script)
        self.calls: list[dict] = []

    def stream(self, *, system: str, messages: list[dict], tools: list[ToolSpec]):
        self.calls.append(
            {
                "system": system,
                "messages": copy.deepcopy(messages),
                "tools": list(tools),
            }
        )
        if not self.script:
            raise AssertionError("FakeChatModel: brak zaplanowanej odpowiedzi")
        for item in self.script.pop(0):
            if isinstance(item, Exception):
                raise item
            yield item


class FakeVisionModel:
    """Model odczytu zdjęć zwracający zadany słownik albo rzucający wyjątek.

    Każde wywołanie zapisuje w `calls` otrzymane dane
    (`{"prompt", "images", "schema"}`).
    """

    def __init__(self, result: dict | Exception):
        self.result = result
        self.calls: list[dict] = []

    def extract_json(
        self, *, prompt: str, images: list[tuple[bytes, str]], schema: dict
    ) -> dict:
        self.calls.append({"prompt": prompt, "images": list(images), "schema": schema})
        if isinstance(self.result, Exception):
            raise self.result
        return copy.deepcopy(self.result)
