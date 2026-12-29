"""The tool that reads the user's lists of styles, tags, and collections."""

from __future__ import annotations

from fastapi.concurrency import run_in_threadpool
from pydantic_ai import RunContext

from artwall.artworks.starter_lists import ListName
from artwall.core.codes import told
from artwall.curator.steps import Step
from artwall.curator.tools.answers import Answer
from artwall.curator.workbench import Workbench

# What each list is called for the model and for users, by what an entry of it is.
PLURALS: dict[ListName, str] = {
    "style": "styles",
    "tag": "tags",
    "collection": "collections",
}


async def read_lists(ctx: RunContext[Workbench]) -> Answer:
    """Return the styles, tags, and collections to choose from, each with what
    belongs there and whether you may use it."""
    ctx.deps.doing(told("reading-lists"))
    lists = await run_in_threadpool(
        ctx.deps.library.catalog.lists.for_curator, ctx.deps.language
    )
    value = {
        PLURALS[list_name]: [
            {
                "name": entry.name,
                "what_belongs_here": entry.description,
                "curator_may_use": entry.curator_may_use,
            }
            for entry in entries
        ]
        for list_name, entries in lists.items()
    }
    return Answer(value, (Step(told("lists-read"), "Read the lists"),))
