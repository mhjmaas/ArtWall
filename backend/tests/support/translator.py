"""A model that translates whatever it is asked for, as the Curator's does in an order
for many works, and keeps every request."""

from __future__ import annotations

import asyncio
import json
import threading
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from typing import Any

from pydantic_ai.exceptions import ModelHTTPError
from pydantic_ai.messages import ModelMessage, ModelResponse, TextPart, ToolCallPart
from pydantic_ai.models.function import AgentInfo, FunctionModel

from support.scripted_model import asks_whether_it_is_there

_WORDS = [
    "de",
    "zee",
    "en",
    "het",
    "strand",
    "van",
    "de",
    "stad",
    "met",
    "een",
    "boot",
    "op",
    "het",
    "water",
    "in",
    "de",
    "zon",
]
WHOLE = "work"
"""What a request is about when it is no request for names."""


def dutch(original: str) -> str:
    """Return a sentence in Dutch that is about as long as another text."""
    words: list[str] = []
    while len(" ".join(words)) < len(original) * 0.9:
        words.append(_WORDS[len(words) % len(_WORDS)])
    return f"{' '.join(words).capitalize()}."


@dataclass
class Asked:
    """One request to the model."""

    about: str
    """What the texts are of: "names" or a work."""
    text: str
    """Everything in it, also what was said before."""
    names: list[str] = field(default_factory=list)
    """The names that it had to translate in this task."""


@dataclass
class Translator:
    """It gives a name that ends in "je", and a sentence of the right length. Never gives
    those in refuses, and fails with any text that has one of the words in breaks_on."""

    called: dict[str, str] = field(default_factory=dict)
    """What it calls some names."""
    refuses: set[str] = field(default_factory=set)
    breaks_on: set[str] = field(default_factory=set)
    fails_by: Exception | None = None
    """How it breaks, when that is not by an error of its server."""
    stays_busy: bool = False
    """What breaks it keeps its server busy for a while, so that it does not answer the
    tiny question right after it."""
    is_silent: bool = False
    before: Callable[[Asked], None] = lambda _: None
    """Runs before it answers, such as to hide something."""
    asked: list[Asked] = field(default_factory=list)
    holds: Callable[[Asked], bool] = lambda _: False
    """Tells for which requests it waits until the gate opens."""
    gate: threading.Event = field(default_factory=threading.Event)
    held: threading.Event = field(default_factory=threading.Event)
    connected: int = 0
    asked_whether_there: int = 0
    """How often it got the tiny question."""
    _is_busy: bool = False

    def model(self) -> FunctionModel:
        self.connected += 1
        return FunctionModel(self._answer)

    async def _answer(
        self, messages: list[ModelMessage], info: AgentInfo
    ) -> ModelResponse:
        if asks_whether_it_is_there(messages):
            self.asked_whether_there += 1
            if self.is_silent or self._is_busy:
                self._is_busy = False
                raise ModelHTTPError(503, "fake", "Unavailable")
            return ModelResponse(parts=[TextPart("Ready.")])
        text = _first_text(messages)
        tools = {tool.name for tool in info.function_tools}
        of_names = [one for one in tools if one.startswith("save_names")]
        everything = f"{messages} {info.instructions}"
        told = json.loads(text.partition("as JSON:\n")[2].partition("\n\n")[0])
        names = [one["name"] for one in told if "name" in one] if of_names else []
        asked = Asked("names" if of_names else WHOLE, everything, names)
        self.asked.append(asked)
        # Also what goes on with Artwall itself, which would wait for this one.
        await asyncio.to_thread(self.before, asked)
        if self.holds(asked):
            self.held.set()
            while not self.gate.is_set():
                await asyncio.sleep(0.005)
        if self.is_silent:
            raise ModelHTTPError(503, "fake", "Unavailable")
        if any(word in text for word in self.breaks_on):
            self._is_busy = self.stays_busy
            if self.fails_by is not None:
                raise self.fails_by
            raise ModelHTTPError(500, "fake", "Broke")
        if len(messages) > 1:
            return ModelResponse(parts=[TextPart("Done.")])
        if of_names:
            given = {"names_given": [self._named(one) for one in told]}
            return ModelResponse(parts=[ToolCallPart(of_names[0], given)])
        return ModelResponse(
            parts=[ToolCallPart("save_translation", self._translated(told))]
        )

    def _named(self, one: dict[str, Any]) -> dict[str, Any]:
        given: dict[str, Any] = {"number": one["number"]}
        if "name" in one and one["name"] not in self.refuses:
            given["name"] = self.name_of(one["name"])
        if one.get("language") == "not known":
            given["original_language"] = "English"
        for part in ("sentence", "reason"):
            if part in one:
                given[part] = dutch(one[part])
        return given

    def name_of(self, name: str) -> str:
        """Return what it calls something."""
        return self.called.get(name, f"{name}je")

    def _translated(self, told: dict[str, Any]) -> dict[str, Any]:
        given: dict[str, Any] = {
            part: dutch(told[part]["text"])
            for part in ("description", "notes")
            if part in told
        }
        if "title" in told:
            given["title"] = self.name_of(told["title"]["text"])
            given["title_language"] = "English"
        if "reasons" in told:
            given["reasons"] = [
                {"number": one["number"], "text": dutch(one["text"])}
                for one in told["reasons"]
            ]
        return given

    def about(self) -> list[str]:
        """Return what each request was about, in order, those that follow each other and
        are about the same only once."""
        found: list[str] = []
        for one in self.asked:
            if found[-1:] != [one.about]:
                found.append(one.about)
        return found

    def names_asked(self) -> list[str]:
        """Return every name that it was asked for, as often as that was."""
        return [name for one in self.asked for name in one.names]

    def heard(self, words: Iterable[str]) -> set[str]:
        """Return which of these words any request had."""
        return {word for word in words if any(word in one.text for one in self.asked)}


def _first_text(messages: list[ModelMessage]) -> str:
    content = messages[0].parts[0].content  # type: ignore[union-attr]
    return content if isinstance(content, str) else str(content[0])
