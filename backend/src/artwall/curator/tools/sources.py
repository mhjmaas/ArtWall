"""The tools that search the user's metadata sources and look at what they found.

Results are referred to by references that Artwall gives out, so the model never
hands Artwall an address. Only the references of its own task are accepted.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Annotated

from fastapi.concurrency import run_in_threadpool
from pydantic import Field
from pydantic_ai import RunContext

from artwall.curator.exceptions import (
    NOT_THERE,
    WIKIART_LAST,
    RefusedError,
    ToolProblemError,
)
from artwall.curator.tools.answers import Answer
from artwall.curator.tools.compared import (
    Like,
    Users,
    compared_results,
    how_close,
    users_work,
)
from artwall.curator.tools.pictures import small_copy
from artwall.curator.workbench import Workbench
from artwall.lookup.client import SourceError
from artwall.lookup.found_text import shortened
from artwall.lookup.pace import Priority
from artwall.lookup.picture import UnusablePictureError, fetch_small_picture
from artwall.lookup.recent_results import FoundResult
from artwall.lookup.search import SourceResult, search
from artwall.lookup.source import WIKIART_ID, WIKIPEDIA_ID, Source
from artwall.lookup.spent import SourceSpentError
from artwall.lookup.wikiart.details import completed

Words = Annotated[str, Field(min_length=1, max_length=200)]
Reference = Annotated[str, Field(max_length=100)]
UNKNOWN_REFERENCE = "There is no found result with this reference."
OTHERS_FIRST = "Search the other sources first, with search_sources."
ASK_WIKIART = (
    "Not searched. Only when none of these results is the same work, search it with"
    " search_wikiart. When one is, but nothing describes it well enough, look for a"
    " description with read_wikiart."
)
WAITS = "WikiArt was asked as often as it allows in an hour, so this work waits."
SEARCHING_WIKIART = "search WikiArt"
ASK_WIKIPEDIA = (
    "Not searched. It is mainly for a better description: read about the result that"
    " is the same work with read_wikipedia. Only when no other source has the work,"
    " search it with search_wikipedia."
)
MAX_DESCRIPTION = 1_500
"""How much of a description a model gets with each result. Some museums tell pages
about a work, and ten of those would leave no room for the rest."""


@dataclass(frozen=True)
class SwitchedOn:
    """The sources that are on, by when they are asked."""

    first: list[Source]
    """Those that are searched first, in the user's order."""
    wikiart: Source | None
    wikipedia: Source | None

    @property
    def none(self) -> bool:
        """Whether every source is off."""
        return not self.first and self.wikiart is None and self.wikipedia is None


@dataclass(frozen=True)
class SearchAnswer(Answer):
    """What the sources answered, by source."""

    value: dict[str, object]


def result_for_model(reference: str, result: SourceResult) -> dict[str, object]:
    return {
        "reference": reference,
        "title": result.title,
        "artist": result.artist,
        "year": result.year,
        "style": result.style,
        "description": result.description
        and shortened(result.description, MAX_DESCRIPTION),
        "tags": list(result.tags),
        "link": result.link,
        "has_picture": result.picture is not None,
    }


async def search_sources(
    ctx: RunContext[Workbench], words: Words, like: Like = None
) -> Answer:
    """Search every metadata source that is switched on, in the user's order.

    Each result has a reference, by which you can look at its picture. With like,
    Artwall compares their pictures with that of the user's work: one with
    same_picture shows the same work. Any other can be another work, however close it
    is.
    """
    users = await users_work(ctx, like)
    in_use = await switched_on(ctx.deps)
    if in_use.none:
        raise ToolProblemError("search the sources", "No source is switched on.")
    found = await searched(ctx.deps, in_use.first, words, users)
    # Not before they answered, because a model may search WikiArt in the same turn.
    ctx.deps.searched_others = True
    later: dict[str, object] = {}
    if in_use.wikiart is not None:
        # It answers only so many requests in an hour, so it is asked by itself.
        later["wikiart"] = ASK_WIKIART
    if in_use.wikipedia is not None:
        later["wikipedia"] = ASK_WIKIPEDIA
    if not later:
        return found
    only = "WikiArt" if in_use.wikiart is not None else "Wikipedia"
    steps = found.steps or (f"Found no other source than {only} to search",)
    return Answer({**found.value, **later}, steps, failed=found.failed)


async def search_wikiart(
    ctx: RunContext[Workbench], words: Words, like: Like = None
) -> Answer:
    """Search WikiArt, which knows many well-known artists. Use it only when no
    result of search_sources is the same work.

    Each result has a reference, by which you can look at its picture. With like,
    their pictures are compared, as search_sources does.
    """
    users = await users_work(ctx, like)
    in_use = await switched_on(ctx.deps)
    if in_use.wikiart is None:
        raise ToolProblemError(SEARCHING_WIKIART, "WikiArt is switched off.")
    if in_use.first and not ctx.deps.searched_others:
        raise RefusedError(WIKIART_LAST, OTHERS_FIRST)
    try:
        found = await searched(ctx.deps, [in_use.wikiart], words, users)
    except SourceSpentError as spent:
        raise waiting(ctx.deps, spent) from spent
    ctx.deps.searched_wikiart = True
    return found


async def with_details(ctx: RunContext[Workbench], found: FoundResult) -> FoundResult:
    """Return a result with all its details, which a search leaves out for some.
    Without an answer to that, it stays as it is."""
    library = ctx.deps.library
    try:
        full = await completed(
            found.reference,
            library.sources,
            library.recent,
            library.courtesy,
            priority=Priority.CURATOR,
        )
    except SourceSpentError as spent:
        raise waiting(ctx.deps, spent) from spent
    except SourceError:
        return found
    return full or found


def waiting(workbench: Workbench, spent: SourceSpentError) -> ToolProblemError:
    """End the task, because its work waits for WikiArt."""
    workbench.waits_until = spent.again_at
    return ToolProblemError(SEARCHING_WIKIART, WAITS)


async def switched_on(workbench: Workbench) -> SwitchedOn:
    """Return the sources that are on, with WikiArt and Wikipedia by themselves."""
    sources = {
        source.id: source
        for source in await run_in_threadpool(workbench.library.sources.list)
        if source.enabled
    }
    wikiart = sources.pop(WIKIART_ID, None)
    wikipedia = sources.pop(WIKIPEDIA_ID, None)
    return SwitchedOn(list(sources.values()), wikiart, wikipedia)


async def searched(
    workbench: Workbench,
    sources: list[Source],
    words: str,
    users: Users | None = None,
) -> SearchAnswer:
    """Search the sources one after the other, and compare what they find with the
    user's work, if given. One that fails tells why, except that an hour that is spent
    ends the search."""
    library = workbench.library
    answers: list[dict[str, object]] = []
    steps: list[str] = []
    failed: list[str] = []
    for source in sources:
        workbench.doing(f"Searching {source.name} for “{words}”")
        try:
            results = await search(
                source, words, library.courtesy, priority=Priority.CURATOR
            )
        except SourceSpentError:
            raise
        except SourceError as error:
            answers.append({"source": source.name, "problem": str(error)})
            failed.append(f"Could not search {source.name}: {error}")
            steps.append(failed[-1])
            continue
        references = library.recent.remember(source, results)
        workbench.references.update(references)
        told = list(map(result_for_model, references, results))
        steps.append(f"Searched {source.name} for “{words}”")
        if users is not None:
            close = await compared_results(workbench, source, results, users)
            for number, one in close.items():
                told[number] |= how_close(one)
            if any(one.same for one in close.values()):
                steps.append(f"Recognized the work in a picture from {source.name}")
        answers.append({"source": source.name, "results": told})
    return SearchAnswer({"sources": answers}, tuple(steps), failed=frozenset(failed))


async def look_at_found_picture(
    ctx: RunContext[Workbench], reference: Reference
) -> Answer:
    """Look at a small copy of the picture of a result that you found."""
    library = ctx.deps.library
    found = library.recent.get(reference) if reference in ctx.deps.references else None
    doing = "look at a found picture"
    if found is None:
        raise RefusedError(NOT_THERE, UNKNOWN_REFERENCE)
    if found.result.picture is None:
        raise ToolProblemError(doing, "This result has no picture.")
    title, source = found.result.title, found.source.name
    ctx.deps.doing(f"Looking at the picture of “{title or 'a result'}” from {source}")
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
    ctx.deps.showing[reference] = picture
    return Answer(
        {"picture": title, "source": source},
        (f"Looked at the picture of “{title or 'a result'}” from {source}",),
        picture,
    )
