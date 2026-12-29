"""Trying a model out, with a few short requests and one long one, the same way the
Curator calls it.

Each line of the result tells whether the model can do one thing that the Curator needs
or uses. A failed line advises and never blocks.
"""

from __future__ import annotations

import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Annotated

from pydantic import Field
from pydantic_ai import Agent, BinaryContent
from pydantic_ai.exceptions import ModelContextWindowExceededError
from pydantic_ai.messages import ModelResponse, ToolCallPart
from pydantic_ai.models import Model
from pydantic_ai_harness import CodeMode

from artwall.core.codes import ToldCode, told
from artwall.curator.model.connection import Connection, Limits, chat_model, open_client
from artwall.curator.model.examples import (
    EXAMPLE_TITLE,
    EXAMPLE_YEAR,
    FIRST_WORD,
    LAST_WORD,
    PICTURE_COLOUR,
    PICTURE_PROMPT,
    SAVE_PROMPT,
    STEP_YEARS,
    STEPS_PROMPT,
    example_picture,
    long_prompt,
)
from artwall.curator.model.problems import FAILURES, Problem, problem_of
from artwall.curator.model.translating import (
    FEW_REQUESTS,
    TriedWriting,
    not_tried,
    try_writing,
)
from artwall.languages.offered import ENGLISH


@dataclass(frozen=True)
class Line:
    """One thing the model was tried on."""

    id: str
    passed: bool
    note: ToldCode | str | None = None
    """What it means, or how long it took, if there is something to say: a code, or the
    words of an earlier Artwall that no code stands for."""


@dataclass(frozen=True)
class TrialResult:
    """The lines of a test, in the order in which they are shown."""

    lines: tuple[Line, ...]
    # What was wrong with the address, the key, or the model's name, if anything.
    problem: Problem | None = None
    writing: Annotated[
        TriedWriting | None, Field(exclude_if=lambda tried: tried is None)
    ] = None
    """How it writes in the language of Artwall, which has no part in whether it is
    ready. Without it, as in English, a stored test looks as it did before."""

    def passed(self, line_id: str) -> bool:
        """Tell whether the line passed."""
        return any(line.id == line_id and line.passed for line in self.lines)

    @property
    def ready(self) -> bool:
        """Whether the model can do what the Curator cannot do without."""
        return self.passed("answers") and self.passed("tools")


LINES = ("answers", "tools", "long", "pictures", "steps")
"""What it is tried on, in this order."""
_PASSED: dict[str, ToldCode] = {"steps": told("steps-make-faster")}
_MISSED: dict[str, ToldCode] = {
    "tools": told("tools-not-used"),
    "long": told("long-message-forgotten"),
    "pictures": told("pictures-not-seen"),
    "steps": told("steps-not-together"),
}


READY_PROMPT = "Answer with one word: ready."


async def say_ready(model: Model) -> str:
    """Ask the shortest question that there is, and return the answer."""
    result = await Agent(model).run(READY_PROMPT, usage_limits=FEW_REQUESTS)
    return result.output


async def _uses_tools(model: Model) -> bool:
    saved: list[tuple[str, int]] = []
    agent = Agent(model, retries=1)

    @agent.tool_plain
    def save_details(title: str, year: int) -> str:
        """Save the title and year of an artwork."""
        saved.append((title, year))
        return "Saved."

    await agent.run(SAVE_PROMPT, usage_limits=FEW_REQUESTS)
    return (EXAMPLE_TITLE, EXAMPLE_YEAR) in saved


async def _follows_long_tasks(model: Model) -> bool:
    result = await Agent(model).run(long_prompt(), usage_limits=FEW_REQUESTS)
    answer = result.output.lower()
    return FIRST_WORD in answer and LAST_WORD in answer


async def _sees_pictures(model: Model) -> bool:
    picture = BinaryContent(data=example_picture(), media_type="image/png")
    result = await Agent(model).run(
        [PICTURE_PROMPT, picture], usage_limits=FEW_REQUESTS
    )
    return PICTURE_COLOUR in result.output.lower()


async def _does_steps_at_once(model: Model) -> bool:
    looked_up: list[str] = []
    agent = Agent(
        model,
        capabilities=[
            CodeMode(resource_limits={"max_duration_seconds": 10}, max_tool_calls=10)
        ],
    )

    @agent.tool_plain
    def year_of(title: str) -> int:
        """Return the year of a made-up work."""
        looked_up.append(title)
        return STEP_YEARS.get(title, 0)

    result = await agent.run(STEPS_PROMPT, usage_limits=FEW_REQUESTS)
    in_code = any(
        isinstance(part, ToolCallPart) and part.tool_name == "run_code"
        for message in result.all_messages()
        if isinstance(message, ModelResponse)
        for part in message.parts
    )
    total = str(sum(STEP_YEARS.values()))
    return in_code and set(looked_up) == set(STEP_YEARS) and total in result.output


async def _tried(attempt: Callable[[], Awaitable[bool]], line_id: str) -> Line:
    """Try one thing. Whatever goes wrong, the line did not pass."""
    try:
        passed = await attempt()
    except ModelContextWindowExceededError:
        return Line(line_id, False, told("long-message-refused"))
    except FAILURES:
        passed = False
    note = _PASSED.get(line_id) if passed else _MISSED[line_id]
    return Line(line_id, passed, note)


async def try_model(
    connection: Connection, limits: Limits, language: str = ENGLISH
) -> TrialResult:
    """Try the model out. Only made-up examples are sent. In another language than
    English, it translates one of those as well."""
    in_another = language != ENGLISH
    client = open_client(connection.address, connection.key, limits)
    try:
        model = chat_model(connection, client)
        started = time.monotonic()
        try:
            await say_ready(model)
        except FAILURES as error:
            found = await problem_of(error, connection, limits)
            return TrialResult(
                (
                    Line("answers", False, found.told),
                    *(Line(one, False, told("not-tried")) for one in LINES[1:]),
                ),
                found,
                not_tried(language) if in_another else None,
            )
        seconds = round(time.monotonic() - started, 1)
        answered = Line("answers", True, told("model-answered", seconds=seconds))
        return TrialResult(
            (
                answered,
                await _tried(lambda: _uses_tools(model), "tools"),
                await _tried(lambda: _follows_long_tasks(model), "long"),
                await _tried(lambda: _sees_pictures(model), "pictures"),
                await _tried(lambda: _does_steps_at_once(model), "steps"),
            ),
            writing=await try_writing(model, language) if in_another else None,
        )
    finally:
        await client.close()
