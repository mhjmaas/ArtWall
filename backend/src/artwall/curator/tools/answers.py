"""What every tool gives back: an answer for the model, and the steps that it took
in plain words, which users see as progress and in the record of a task."""

from __future__ import annotations

import functools
import inspect
import json
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any, Concatenate, ParamSpec

from pydantic_ai import BinaryContent, RunContext, ToolReturn

from artwall.curator.exceptions import ToolProblemError
from artwall.curator.record import answered
from artwall.curator.workbench import Step, Workbench

P = ParamSpec("P")

# About 8,000 words: what one answer may hold, so that a few fit in a conversation.
MAX_ANSWER_CHARACTERS = 40_000
TOO_LONG = "The answer was too long. Ask for less at a time."


@dataclass(frozen=True)
class Answer:
    """What the model gets, and what was done for it."""

    value: object
    steps: tuple[str, ...]
    # A small JPEG copy, which reaches the model beside the answer.
    picture: bytes | None = None
    # The steps among them that did not work.
    failed: frozenset[str] = frozenset()


def problem(message: str) -> dict[str, str]:
    """Return a short explanation for the model."""
    return {"problem": message}


ToolFunction = Callable[Concatenate[RunContext[Workbench], P], Awaitable[Answer]]


def reported(function: ToolFunction[P]) -> Callable[..., Awaitable[Any]]:
    """Make a tool report its steps, and answer a problem with an explanation."""

    @functools.wraps(function)
    async def tool(
        ctx: RunContext[Workbench], *args: P.args, **kwargs: P.kwargs
    ) -> object:
        started = time.monotonic()
        ctx.deps.tool_starts()
        try:
            answer = await function(ctx, *args, **kwargs)
        except ToolProblemError as refused:
            answer = Answer(
                problem(str(refused)),
                (refused.step,),
                failed=frozenset({refused.step}),
            )
        finally:
            ctx.deps.tool_ends()
        if len(json.dumps(answer.value, default=str)) > MAX_ANSWER_CHARACTERS:
            answer = Answer(problem(TOO_LONG), answer.steps, failed=answer.failed)
        seconds = round(time.monotonic() - started, 1)
        text = answered(answer.value, answer.picture is not None)
        # The answer goes with the first step, once.
        for number, step in enumerate(answer.steps):
            ctx.deps.report(
                Step(step, failed=step in answer.failed),
                seconds,
                "" if number else text,
            )
        if answer.picture is None:
            return answer.value
        return ToolReturn(
            return_value=answer.value,
            content=[BinaryContent(data=answer.picture, media_type="image/jpeg")],
        )

    # What the model gets is the answer's value, of any shape: in a program it
    # would otherwise expect an Answer.
    tool.__annotations__ = {**function.__annotations__, "return": Any}
    # A function has no __signature__ attribute in its type, but inspect reads one
    # when it is set, and Pydantic AI reads the tool's signature through inspect.
    tool.__signature__ = inspect.signature(function).replace(  # type: ignore[attr-defined]
        return_annotation=Any
    )
    return tool
