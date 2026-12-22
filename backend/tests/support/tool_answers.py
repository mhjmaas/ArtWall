"""What the Curator's tools answer to a scripted model."""

from __future__ import annotations

import asyncio
from typing import Any

from artwall.curator.curator import Curator
from artwall.curator.engine import run_task
from artwall.curator.task import PLAIN, Task, ToolName, Ways
from support.scripted_model import Script, Turn


def answers(
    curator: Curator,
    *turns: Turn,
    ways: Ways = PLAIN,
    tools: tuple[ToolName, ...] = (),
) -> list[Any]:
    """Run a task with the tools that the turns call, and return their answers."""
    script = Script(turns=list(turns))
    called = [name for turn in turns if not isinstance(turn, str) for name, _ in turn]
    task = Task(
        name="Reading",
        goal="Read what there is.",
        request="Go ahead.",
        tools=tools or tuple(dict.fromkeys(called)),  # type: ignore[arg-type]
    )
    asyncio.run(run_task(task, script.model(), ways, curator.library))
    return script.answers
