"""What every tool gives back: an answer for the model, and the steps that it took
in plain words, which users see as progress and in the record of a task."""

from __future__ import annotations

import functools
import inspect
import json
import math
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, replace
from typing import Any, Concatenate, ParamSpec

from pydantic_ai import BinaryContent, RunContext, ToolReturn

from artwall.curator.exceptions import ToolProblemError
from artwall.curator.record import answered
from artwall.curator.situations import Situation
from artwall.curator.workbench import Step, Workbench
from artwall.lookup.spent import SourceSpentError

P = ParamSpec("P")

# About 8,000 words: what one answer may hold, so that a few fit in a conversation.
MAX_ANSWER_CHARACTERS = 40_000
TOO_LONG = "The answer was too long. Ask for less at a time."
SPENT = "WikiArt was asked as often as it allows in an hour."
SEARCHING_WIKIART = "search WikiArt"


@dataclass(frozen=True)
class Answer:
    """What the model gets, and what was done for it."""

    value: object
    steps: tuple[str, ...]
    # A small JPEG copy, which reaches the model beside the answer.
    picture: bytes | None = None
    # The steps among them that did not work.
    failed: frozenset[str] = frozenset()
    # It could not be done at all, and the value explains why.
    refused: bool = False
    # What a task can have advice about, which the model gets with the answer.
    situations: tuple[Situation, ...] = ()


def problem(message: str) -> dict[str, str]:
    """Return a short explanation for the model."""
    return {"problem": message}


def _waiting(workbench: Workbench, spent: SourceSpentError) -> ToolProblemError:
    """End a task about a work, because that waits for WikiArt. Another task hears it,
    and goes on."""
    if workbench.artwork_id is None:
        return ToolProblemError(SEARCHING_WIKIART, SPENT)
    workbench.waits_until = spent.again_at
    return ToolProblemError(SEARCHING_WIKIART, f"{SPENT} So this work waits.")


def refusal(refused: ToolProblemError) -> Answer:
    """Return an answer that explains why something could not be done."""
    return Answer(
        problem(str(refused)),
        (refused.step,),
        failed=frozenset({refused.step}),
        refused=True,
        situations=(refused.situation,) if refused.situation else (),
    )


async def carried_out(
    workbench: Workbench, doing: Awaitable[Answer], most_characters: float = math.inf
) -> Answer:
    """Wait for what a tool, or Artwall itself, does for a task, and report its steps. A
    problem becomes an answer that explains it, and so does one that is too long. For a
    situation that the answer names, it carries the advice of the task. A spent hour of
    WikiArt is a problem too."""
    started = time.monotonic()
    workbench.tool_starts()
    try:
        answer = await doing
    except SourceSpentError as spent:
        answer = refusal(_waiting(workbench, spent))
    except ToolProblemError as refused:
        answer = refusal(refused)
    finally:
        workbench.tool_ends()
    if isinstance(answer.value, dict):
        told = {**answer.value, **workbench.next_in(answer.situations)}
        answer = replace(answer, value=told)
    if len(json.dumps(answer.value, default=str)) > most_characters:
        answer = Answer(problem(TOO_LONG), answer.steps, failed=answer.failed)
    seconds = round(time.monotonic() - started, 1)
    text = answered(answer.value, answer.picture is not None)
    # The answer goes with the first step, once.
    for number, step in enumerate(answer.steps):
        workbench.report(
            Step(step, failed=step in answer.failed), seconds, "" if number else text
        )
    return answer


ToolFunction = Callable[Concatenate[RunContext[Workbench], P], Awaitable[Answer]]


def reported(function: ToolFunction[P]) -> Callable[..., Awaitable[Any]]:
    """Make a tool report its steps, and answer a problem with an explanation."""

    @functools.wraps(function)
    async def tool(
        ctx: RunContext[Workbench], *args: P.args, **kwargs: P.kwargs
    ) -> object:
        answer = await carried_out(
            ctx.deps, function(ctx, *args, **kwargs), MAX_ANSWER_CHARACTERS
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
