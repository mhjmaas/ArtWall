"""The tools that search the user's metadata sources and look at what they found.

Results are referred to by references that Artwall gives out, so the model never
hands Artwall an address. Only the references of its own task are accepted.
"""

from __future__ import annotations

from typing import Annotated

from fastapi.concurrency import run_in_threadpool
from pydantic import Field
from pydantic_ai import RunContext

from artwall.curator.exceptions import ToolProblemError
from artwall.curator.tools.answers import Answer
from artwall.curator.tools.pictures import small_copy
from artwall.curator.workbench import Workbench
from artwall.lookup.client import SourceError
from artwall.lookup.pace import Priority
from artwall.lookup.picture import UnusablePictureError, fetch_small_picture
from artwall.lookup.search import SourceResult, search

Words = Annotated[str, Field(min_length=1, max_length=200)]
Reference = Annotated[str, Field(max_length=100)]
UNKNOWN_REFERENCE = "There is no found result with this reference."


def _result(reference: str, result: SourceResult) -> dict[str, object]:
    return {
        "reference": reference,
        "title": result.title,
        "artist": result.artist,
        "year": result.year,
        "style": result.style,
        "description": result.description,
        "tags": list(result.tags),
        "link": result.link,
        "has_picture": result.picture is not None,
    }


async def search_sources(ctx: RunContext[Workbench], words: Words) -> Answer:
    """Search every metadata source that is switched on, in the user's order.

    Each result has a reference, by which you can look at its picture.
    """
    library = ctx.deps.library
    sources = [
        source
        for source in await run_in_threadpool(library.sources.list)
        if source.enabled
    ]
    if not sources:
        raise ToolProblemError("search the sources", "No source is switched on.")
    answers: list[dict[str, object]] = []
    steps: list[str] = []
    for source in sources:
        try:
            results = await search(
                source, words, library.courtesy, priority=Priority.CURATOR
            )
        except SourceError as error:
            answers.append({"source": source.name, "problem": str(error)})
            steps.append(f"Could not search {source.name}: {error}")
            continue
        references = library.recent.remember(source, results)
        ctx.deps.references.update(references)
        answers.append(
            {
                "source": source.name,
                "results": list(map(_result, references, results)),
            }
        )
        steps.append(f"Searched {source.name} for “{words}”")
    return Answer({"sources": answers}, tuple(steps))


async def look_at_found_picture(
    ctx: RunContext[Workbench], reference: Reference
) -> Answer:
    """Look at a small copy of the picture of a result that you found."""
    library = ctx.deps.library
    found = library.recent.get(reference) if reference in ctx.deps.references else None
    doing = "look at a found picture"
    if found is None:
        raise ToolProblemError(doing, UNKNOWN_REFERENCE)
    if found.result.picture is None:
        raise ToolProblemError(doing, "This result has no picture.")
    try:
        small = await fetch_small_picture(
            found.source,
            found.result.picture,
            library.courtesy,
            priority=Priority.CURATOR,
        )
        picture = await run_in_threadpool(small_copy, small)
    except (SourceError, UnusablePictureError) as error:
        raise ToolProblemError(doing, str(error)) from error
    title, source = found.result.title, found.source.name
    return Answer(
        {"picture": title, "source": source},
        (f"Looked at the picture of “{title or 'a result'}” from {source}",),
        picture,
    )
