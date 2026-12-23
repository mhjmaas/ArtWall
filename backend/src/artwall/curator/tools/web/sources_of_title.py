"""Searching the sources for the title that the web gave a work.

A museum has the record of a work, with its date, style, and tags, while a web page tells
only what it says. So once the Curator has named a work from the web, Artwall searches the
sources that are on with that title, and compares their pictures with the user's work, as
search_sources does. A result that shows the same picture is the same work.
"""

from __future__ import annotations

from dataclasses import dataclass

from pydantic_ai import RunContext

from artwall.artworks.search_text import name_key
from artwall.curator.exceptions import ToolProblemError
from artwall.curator.tools.art import picture_of
from artwall.curator.tools.compared import SECONDS_TO_DECIDE
from artwall.curator.tools.searching import (
    SearchAnswer,
    answer_of,
    ask_each,
    switched_on,
)
from artwall.curator.workbench import Workbench
from artwall.lookup.spent import SourceSpentError

SEARCHING = "search the sources"


@dataclass(frozen=True)
class NamedSearch:
    """What the sources answered for the title of a work named on the web."""

    answer: SearchAnswer
    recognized: bool
    """Whether a result of the sources shows the same picture as the user's work."""


async def search_named_title(
    ctx: RunContext[Workbench], artwork_id: str, title: str
) -> NamedSearch | None:
    """Search the sources that are on for a title, once for each title in a task, and
    compare their pictures with the work. Nothing when there is nothing to search, or
    no time left for the model to decide."""
    workbench = ctx.deps
    key = name_key(title)
    if not key or key in workbench.searched_names:
        return None
    in_use = await switched_on(workbench)
    if not in_use.first or workbench.seconds_left() < SECONDS_TO_DECIDE:
        return None
    workbench.searched_names.add(key)
    try:
        users = await picture_of(ctx, artwork_id, SEARCHING)
    except ToolProblemError:
        return None
    workbench.doing(f"Searching the sources for “{title}”")
    try:
        asked = await ask_each(workbench, in_use.first, title, users)
    except SourceSpentError:
        return None
    return NamedSearch(
        answer_of(workbench, asked, title),
        recognized=any(one.recognized for one in asked),
    )
