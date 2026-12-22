"""The results of its task that the Curator saves: what a match gives a work, and those
that it considered."""

from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, Field
from pydantic_ai import RunContext

from artwall.artworks.origins import Origin, OriginField
from artwall.artworks.record import Candidate
from artwall.catalog.curation import Value
from artwall.curator.curating.texts import plain
from artwall.curator.curating.titles import NOT_ACCEPTED
from artwall.curator.exceptions import RefusedError
from artwall.curator.tools.sources import Reference
from artwall.curator.workbench import Workbench
from artwall.lookup.recent_results import FoundResult

NOT_FOUND = (
    "There is no result with this reference in this task. A match must be a result"
    " that a source returned in this task."
)


class Considered(BaseModel):
    """A result that the Curator considered, and why it is not the same work."""

    result: Reference
    why: Annotated[
        str,
        Field(
            max_length=200,
            description="In a few plain words, such as “Same place, other boats”.",
        ),
    ]


def found_in_task(ctx: RunContext[Workbench], reference: str | None) -> FoundResult:
    """Return a result that this task found, or refuse."""
    found = (
        ctx.deps.library.recent.get(reference)
        if reference in ctx.deps.references
        else None
    )
    if found is None:
        raise RefusedError(NOT_ACCEPTED, NOT_FOUND)
    return found


def facts_of(found: FoundResult) -> dict[OriginField, tuple[Value, Origin]]:
    """Return the title, artist, and year of a match, from the source."""
    result = found.result
    values: dict[OriginField, Value | None] = {
        "title": result.title,
        "artist": result.artist,
        "year": result.year,
    }
    return {
        name: (value, found.origin)
        for name, value in values.items()
        if value is not None
    }


def candidate(found: FoundResult, why: str) -> Candidate:
    """Return a result as the catalog keeps it, with why it is not the same work."""
    result = found.result
    return Candidate(
        source_id=found.source.id,
        source=found.source.name,
        title=result.title,
        artist=result.artist,
        year=result.year,
        style=result.style,
        description=result.description,
        tags=result.tags,
        picture=result.picture,
        link=result.link,
        why=plain(why),
        details_id=result.details_id,
    )
