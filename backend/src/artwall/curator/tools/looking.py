"""The tool that shows the model a picture: of a work of art, or of a result."""

from __future__ import annotations

from typing import Annotated

from fastapi.concurrency import run_in_threadpool
from pydantic import Field
from pydantic_ai import RunContext

from artwall.artworks.record import ArtworkRecord
from artwall.core.codes import told
from artwall.curator.exceptions import RefusedError, ToolProblemError
from artwall.curator.steps import (
    UNREADABLE,
    Step,
    Why,
    own_picture_not_looked_at,
    result_not_looked_at,
    why_of,
)
from artwall.curator.tools.answers import Answer
from artwall.curator.tools.art import picture_of, saw
from artwall.curator.tools.pictures import UNREADABLE_ERRORS, small_copy
from artwall.curator.tools.places import named, places_of
from artwall.curator.tools.references import result_of
from artwall.curator.workbench import Workbench
from artwall.lookup.exceptions import SourceError
from artwall.lookup.pace import Priority
from artwall.lookup.picture import UnusablePictureError, fetch_small_picture
from artwall.lookup.recent_results import FoundResult

NO_PICTURE = Why(told("result-without-picture"), "This result has no picture.")
NOTHING_THERE = "There is no work of art with this ID, and no result with it either."
Of = Annotated[
    str,
    Field(
        max_length=2_000,
        description="The ID of a work of art, or the reference of a result.",
    ),
]


async def look_at_picture(ctx: RunContext[Workbench], of: Of) -> Answer:
    """Look at one picture: of a work of art of the user, or of a result that you
    found."""
    found = result_of(ctx.deps, of)
    if found is not None:
        return await look_at_result(ctx.deps, found)
    try:
        work = await picture_of(ctx.deps, of)
    except RefusedError as refused:
        raise RefusedError(refused.step, NOTHING_THERE) from refused
    return await look_at_work(ctx.deps, *work)


async def look_at_work(
    workbench: Workbench, record: ArtworkRecord, thumbnail: bytes
) -> Answer:
    """Show the model the picture of a work of art, as the tool does."""
    workbench.doing(told("looking-at-picture"))
    saw(workbench, [record])
    try:
        picture = await run_in_threadpool(small_copy, thumbnail)
    except UNREADABLE_ERRORS as error:
        raise ToolProblemError(own_picture_not_looked_at, UNREADABLE) from error
    workbench.showing[record.id] = picture
    return Answer(
        {"picture": places_of(record).get("file", record.id)},
        (
            Step(
                told("picture-looked-at", title=record.title),
                f"Looked at the picture of {named(record)}",
            ),
        ),
        picture,
    )


async def look_at_result(workbench: Workbench, found: FoundResult) -> Answer:
    """Show the model the picture of a result, as the tool does."""
    if found.result.picture is None:
        raise ToolProblemError(result_not_looked_at, NO_PICTURE)
    title, source = found.result.title, found.source.name
    workbench.doing(told("looking-at-result", title=title or "", source=source))
    try:
        small = await fetch_small_picture(
            found.source,
            found.result.picture,
            workbench.library.courtesy,
            priority=Priority.CURATOR,
        )
        picture = await run_in_threadpool(small_copy, small)
    except (SourceError, UnusablePictureError) as error:
        raise ToolProblemError(result_not_looked_at, why_of(error)) from error
    workbench.showing[found.reference] = picture
    return Answer(
        {"picture": title, "source": source},
        (
            Step(
                told("result-looked-at", title=title or "", source=source),
                f"Looked at the picture of “{title or 'a result'}” from {source}",
            ),
        ),
        picture,
    )
