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
