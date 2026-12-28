"""Where a tool looks, for the tools that ask sources. A model only hears of what is
switched on, and has nothing to choose while only the sources are."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass, replace
from typing import Annotated, get_args

from fastapi.concurrency import run_in_threadpool
from pydantic import Field
from pydantic_ai import RunContext, ToolDefinition

from artwall.core.codes import told
from artwall.curator.exceptions import CouldNotError, RefusedError
from artwall.curator.source_order import SwitchedOn, Where
from artwall.curator.steps import NOT_THERE, CouldNot, Why
from artwall.curator.tools.answers import going_on_without_wikiart
from artwall.curator.tools.words import usable
from artwall.curator.workbench import Workbench
from artwall.lookup.sources.source import Source
from artwall.lookup.sources.store import UnreadableSourcesError

ANYWHERE: tuple[Where, ...] = get_args(Where)
WITH_ARTISTS: tuple[Where, ...] = ("sources", "wikiart")
"""Those that can list the works of an artist."""
IN_ORDER = "Where to look, in this order: {order}."
CHOOSE = "Give one of these as where: {choices}."
NO_CHOICE = "Leave where out."
NONE_ON = Why(told("no-source-on"), "No source is switched on.")

# Only text here, because an error about one of a list would name all of them.
GivenWhere = Annotated[str | None, Field(description="Where to look.")]


@dataclass(frozen=True)
class Looking:
    """What a tool looks for, and where."""

    words: str
    """The words, or the name of the artist, as far as they fit."""
    sources: list[Source]
    in_use: SwitchedOn


async def looking(
    workbench: Workbench,
    words: str,
    where: str | None,
    could_not: CouldNot,
    *,
    by_artist: bool = False,
) -> Looking:
    """Return what a tool looks for and where, by what the model gave it: words, or an
    artist whose works to list. Refuses when nothing is on, and when it is too early."""
    in_use = await run_in_threadpool(workbench.in_use)
    if workbench.without_wikiart and (where == "wikiart" or not in_use.by_where):
        # A program can ask for it again before the model hears of it.
        raise going_on_without_wikiart(workbench)
    if not in_use.by_where:
        raise CouldNotError(could_not, NONE_ON)
    words = usable(words, could_not)
    place = chosen(where, in_use, WITH_ARTISTS if by_artist else ANYWHERE)
    workbench.order.check(place, in_use, artist=words if by_artist else None)
    return Looking(words, in_use.by_where.get(place, []), in_use)


def chosen(
    given: str | None, in_use: SwitchedOn, among: tuple[Where, ...] = ANYWHERE
) -> Where:
    """Return where to look: what the model gave, or else the first that is on. Raises
    RefusedError for what it was not offered."""
    choices = in_use.choices(among)
    if not given or (given == "sources" and not choices):
        return choices[0] if choices else "sources"
    for where in choices:
        if where == given:
            return where
    offered = CHOOSE.format(choices=", ".join(choices)) if choices else NO_CHOICE
    raise RefusedError(NOT_THERE, offered)


def offering(
    among: tuple[Where, ...],
) -> Callable[[RunContext[Workbench], ToolDefinition], Awaitable[ToolDefinition]]:
    """Return what gives a tool the choices that are switched on, each time that the
    model gets it. Pydantic AI and Code Mode both go by that definition."""

    async def prepare(
        ctx: RunContext[Workbench], tool: ToolDefinition
    ) -> ToolDefinition:
        try:
            in_use = await run_in_threadpool(ctx.deps.in_use)
            choices = in_use.choices(among)
        except UnreadableSourcesError:
            choices = []  # Searching the sources tells what is wrong.
        schema = tool.parameters_json_schema
        properties = {**schema["properties"]}
        del properties["where"]
        if choices:
            properties["where"] = {
                "type": "string",
                "enum": choices,
                "default": choices[0],
                "description": IN_ORDER.format(order=", ".join(choices)),
            }
        return replace(
            tool, parameters_json_schema={**schema, "properties": properties}
        )

    return prepare
