"""The tool that searches the user's metadata sources.

Results are referred to by references that Artwall gives out, so the model never
hands Artwall an address. Only the references of its own task are accepted.
"""

from __future__ import annotations

from dataclasses import replace

from pydantic_ai import RunContext

from artwall.curator.situations import Situation
from artwall.curator.source_order import SwitchedOn, Where
from artwall.curator.steps import sources_not_searched
from artwall.curator.tools.answers import Answer
from artwall.curator.tools.compared import Like, users_work
from artwall.curator.tools.searching import answer_of, ask_each
from artwall.curator.tools.where import GivenWhere, looking
from artwall.curator.tools.words import Words
from artwall.curator.workbench import Workbench


async def search_sources(
    ctx: RunContext[Workbench],
    words: Words,
    like: Like = None,
    where: GivenWhere = None,
) -> Answer:
    """Search the metadata sources for a work of art, by words such as its artist and
    title.

    Each result has a reference, by which other tools know it. Artwall compares its
    picture with that of the user's work: one with same_picture shows the same work. Any
    other can be another work, however high its closeness.
    """
    workbench = ctx.deps
    look = await looking(workbench, words, where, sources_not_searched)
    users = await users_work(workbench, like)
    asked = await ask_each(workbench, look.sources, look.words, users)
    found = answer_of(workbench, asked, look.words)
    left = not_searched(workbench, look.in_use)
    situations: tuple[Situation, ...] = ("sources left",) if left else ()
    return replace(
        found,
        value={**found.value, **left},
        situations=("recognized",) if found.recognized else situations,
    )


def not_searched(workbench: Workbench, in_use: SwitchedOn) -> dict[str, list[Where]]:
    """Tell where the task did not search yet, or nothing when it searched all."""
    left = workbench.order.not_searched(in_use)
    return {"not_searched": left} if left else {}
