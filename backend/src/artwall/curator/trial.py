"""Trying a model out, with a few short requests and one long one, the same way the
Curator calls it.

Each line of the result says in plain words whether the model can do one thing that
the Curator needs or uses. A failed line advises and never blocks.
"""

from __future__ import annotations

import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from pydantic_ai import Agent, BinaryContent
from pydantic_ai.exceptions import ModelContextWindowExceededError
from pydantic_ai.messages import ModelResponse, ToolCallPart
from pydantic_ai.models import Model
from pydantic_ai.usage import UsageLimits
from pydantic_ai_harness import CodeMode

from artwall.curator.connection import Connection, Limits, chat_model, open_client
from artwall.curator.examples import (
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
from artwall.curator.problems import FAILURES, Problem, problem_of

# No test needs more than a few requests; a model that keeps asking does not pass.
_FEW_REQUESTS = UsageLimits(request_limit=4)


@dataclass(frozen=True)
class Line:
    """One thing the model was tried on."""

    id: str
    passed: bool
    note: str = ""


@dataclass(frozen=True)
class TrialResult:
    """The lines of a test, in the order in which they are shown."""

    lines: tuple[Line, ...]
    # What was wrong with the address, the key, or the model's name, if anything.
    problem: Problem | None = None

    def passed(self, line_id: str) -> bool:
        """Tell whether the line passed."""
        return any(line.id == line_id and line.passed for line in self.lines)

    @property
    def ready(self) -> bool:
        """Whether the model can do what the Curator cannot do without."""
        return self.passed("answers") and self.passed("tools")

    @property
    def summary(self) -> str:
        """What the lines mean together."""
        if self.ready:
            return "This model is ready for the work"
        return "The Curator will probably not manage with this model"


# What each line is about, what it says when it passes, and when it does not.
NAMES = {
    "answers": "It answers",
    "tools": "It can look things up and save details",
    "long": "It can follow long tasks",
    "pictures": "It can see pictures",
    "steps": "It can do several steps at once",
}
_PASSED = {"steps": "which makes it faster"}
_MISSED = {
    "tools": "It did not use the tools that Artwall gave it.",
    "long": (
        "The beginning of a long message got lost. The program that runs the "
        "model may allow too short a conversation."
    ),
    "pictures": "Without pictures, the Curator works with names and sources only.",
    "steps": "Without it, the Curator works more slowly.",
}
_TOO_LONG = (
    "A long message was too long for it. The program that runs the model may allow "
    "too short a conversation."
)
_NOT_TRIED = "Not tried, because it does not answer."


async def _answers(model: Model) -> str:
    result = await Agent(model).run(
        "Answer with one word: ready.", usage_limits=_FEW_REQUESTS
    )
    return result.output


async def _uses_tools(model: Model) -> bool:
    saved: list[tuple[str, int]] = []
    agent = Agent(model, retries=1)

    @agent.tool_plain
    def save_details(title: str, year: int) -> str:
        """Save the title and year of an artwork."""
        saved.append((title, year))
        return "Saved."

    await agent.run(SAVE_PROMPT, usage_limits=_FEW_REQUESTS)
    return (EXAMPLE_TITLE, EXAMPLE_YEAR) in saved


async def _follows_long_tasks(model: Model) -> bool:
    result = await Agent(model).run(long_prompt(), usage_limits=_FEW_REQUESTS)
    answer = result.output.lower()
    return FIRST_WORD in answer and LAST_WORD in answer


async def _sees_pictures(model: Model) -> bool:
    picture = BinaryContent(data=example_picture(), media_type="image/png")
    result = await Agent(model).run(
        [PICTURE_PROMPT, picture], usage_limits=_FEW_REQUESTS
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

    result = await agent.run(STEPS_PROMPT, usage_limits=_FEW_REQUESTS)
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
        return Line(line_id, False, _TOO_LONG)
    except FAILURES:
        passed = False
    return Line(
        line_id, passed, _PASSED.get(line_id, "") if passed else _MISSED[line_id]
    )


async def try_model(connection: Connection, limits: Limits) -> TrialResult:
    """Try the model out. Only made-up examples are sent."""
    client = open_client(connection.address, connection.key, limits)
    try:
        model = chat_model(connection, client)
        started = time.monotonic()
        try:
            await _answers(model)
        except FAILURES as error:
            found = await problem_of(error, connection, limits)
            return TrialResult(
                (
                    Line("answers", False, found.message),
                    *(Line(line_id, False, _NOT_TRIED) for line_id in list(NAMES)[1:]),
                ),
                found,
            )
        seconds = time.monotonic() - started
        answered = Line("answers", True, f"in {seconds:.1f} seconds")
        return TrialResult(
            (
                answered,
                await _tried(lambda: _uses_tools(model), "tools"),
                await _tried(lambda: _follows_long_tasks(model), "long"),
                await _tried(lambda: _sees_pictures(model), "pictures"),
                await _tried(lambda: _does_steps_at_once(model), "steps"),
            )
        )
    finally:
        await client.close()
