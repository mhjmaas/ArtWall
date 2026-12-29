"""A model for the Curator's tasks that follows a script, so that tests never call
a real model and know what it asks for.

It is Pydantic AI's FunctionModel: each request takes the next turn of the script,
which calls tools or, as a program, runs code that calls them. After the script it
answers with its last words. It keeps what it was offered and what it got back.
"""

from __future__ import annotations

import asyncio
import json
import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from inspect import isawaitable
from typing import Any

from pydantic_ai.exceptions import ModelHTTPError
from pydantic_ai.messages import (
    BinaryContent,
    ModelMessage,
    ModelRequest,
    ModelResponse,
    TextPart,
    ToolCallPart,
    ToolReturnPart,
    UserPromptPart,
    is_retry,
)
from pydantic_ai.models import Model
from pydantic_ai.models.function import AgentInfo, FunctionModel

from artwall.curator.model.trial import READY_PROMPT

Calls = list[tuple[str, dict[str, Any]]]
# A turn: tool calls by name and arguments, a program as text, or what makes the
# calls from what the tools answered so far, such as the references they gave.
Turn = Calls | str | Callable[["Script"], Calls]


@dataclass
class Script:
    """What the model does, and what it saw."""

    turns: list[Turn] = field(default_factory=list)
    last_words: str = "Done."
    # The names of the tools in each request.
    offered: list[list[str]] = field(default_factory=list)
    # What each of those takes, with its descriptions, by the name of the tool.
    parameters: dict[str, dict[str, Any]] = field(default_factory=dict)
    instructions: list[str | None] = field(default_factory=list)
    # The messages of each request, as they came.
    requests: list[list[ModelMessage]] = field(default_factory=list)
    # The turn before which it waits until the gate opens, as a slow model does.
    hold_before: int | None = None
    gate: threading.Event = field(default_factory=threading.Event)
    # Set once it was asked for that turn, which is later than when its task began.
    held: threading.Event = field(default_factory=threading.Event)

    def model(self) -> FunctionModel:
        return FunctionModel(self._answer)

    async def _answer(
        self, messages: list[ModelMessage], info: AgentInfo
    ) -> ModelResponse:
        if self.hold_before == len(self.requests):
            self.held.set()
            while not self.gate.is_set():
                await asyncio.sleep(0.01)
        return self._reply(messages, info)

    def _reply(self, messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        self.offered.append([tool.name for tool in info.function_tools])
        self.parameters = {
            tool.name: tool.parameters_json_schema for tool in info.function_tools
        }
        self.instructions.append(info.instructions)
        self.requests.append(list(messages))
        turn_number = len(self.requests) - 1
        if turn_number >= len(self.turns):
            return ModelResponse(parts=[TextPart(self.last_words)])
        turn = self.turns[turn_number]
        if callable(turn):
            turn = turn(self)
        if isinstance(turn, str):
            return ModelResponse(parts=[ToolCallPart("run_code", {"code": turn})])
        return ModelResponse(
            parts=[ToolCallPart(name, arguments) for name, arguments in turn]
        )

    @property
    def answers(self) -> list[Any]:
        """What the tools answered, in order, with JSON text read."""
        return [
            _read(part.content)
            for messages in self.requests[1:]
            for part in _new_parts(messages)
            if isinstance(part, ToolReturnPart) and not is_retry(part)
        ]

    @property
    def retries(self) -> list[str]:
        """What the model was asked to do again."""
        return [
            str(part.content)
            for messages in self.requests[1:]
            for part in _new_parts(messages)
            if is_retry(part)
        ]

    @property
    def pictures(self) -> list[BinaryContent]:
        """The pictures that reached the model."""
        return [
            content
            for messages in self.requests
            for part in _new_parts(messages)
            if isinstance(part, UserPromptPart) and not isinstance(part.content, str)
            for content in part.content
            if isinstance(content, BinaryContent)
        ]

    def first_request(self) -> list[ModelMessage]:
        return self.requests[0]


def _new_parts(messages: list[ModelMessage]) -> list[Any]:
    last = messages[-1]
    return list(last.parts) if isinstance(last, ModelRequest) else []


def _read(content: Any) -> Any:
    if isinstance(content, str):
        try:
            return json.loads(content)
        except json.JSONDecodeError:
            return content
    return content


def asks_whether_it_is_there(messages: list[ModelMessage]) -> bool:
    """Tell whether this is the tiny question that Artwall asks a model which gave no
    answer about something."""
    return READY_PROMPT in str(messages[0])


def next_of(scripts: list[Script | Model]) -> FunctionModel:
    """Return a model that takes the next script, or model, at its first request about
    a task. It answers the tiny question as long as any waits: without one, it is
    away."""
    taken: list[Callable[..., Any]] = []

    async def answer(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        if asks_whether_it_is_there(messages):
            if not scripts:
                raise ModelHTTPError(503, "fake", "Unavailable")
            return ModelResponse(parts=[TextPart("Ready.")])
        if not taken:
            one = scripts.pop(0)
            model = one.model() if isinstance(one, Script) else one
            assert isinstance(model, FunctionModel)
            assert model.function is not None
            # Not the model itself, which would count the words of every request again.
            taken.append(model.function)
        said = taken[0](messages, info)
        found: ModelResponse = await said if isawaitable(said) else said
        return found

    return FunctionModel(answer)
