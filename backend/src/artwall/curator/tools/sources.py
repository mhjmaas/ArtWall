"""The tools that search the user's metadata sources and look at what they found.

Results are referred to by references that Artwall gives out, so the model never
hands Artwall an address. Only the references of its own task are accepted.
"""

from __future__ import annotations

import asyncio
from typing import Annotated

from fastapi.concurrency import run_in_threadpool
from pydantic import Field
from pydantic_ai import RunContext

from artwall.artworks.search_text import name_key
from artwall.curator.exceptions import (
    NOT_THERE,
    WIKIART_LAST,
    RefusedError,
    ToolProblemError,
)
from artwall.curator.tools.answers import Answer
from artwall.curator.tools.compared import SECONDS_TO_DECIDE, Like, users_work
from artwall.curator.tools.pictures import small_copy
from artwall.curator.tools.references import (
    UNKNOWN_REFERENCE,
    Reference,
    result_of,
)
from artwall.curator.tools.searching import (
    SEARCHING_WIKIART,
    answer_of,
    ask_each,
    searched,
    switched_on,
    waiting,
)
from artwall.curator.tools.title_alone import words_key
from artwall.curator.tools.title_search import with_title_search
from artwall.curator.workbench import Workbench
from artwall.lookup.client import SourceError
from artwall.lookup.pace import Priority
from artwall.lookup.picture import UnusablePictureError, fetch_small_picture
from artwall.lookup.recent_results import FoundResult
from artwall.lookup.spent import SourceSpentError
from artwall.lookup.wikiart.details import completed

SECONDS_FOR_MORE = 20.0
"""How long details may take that a task can do without."""
Words = Annotated[str, Field(min_length=1, max_length=200)]
OTHERS_FIRST = "Search the other sources first, with search_sources."
ASK_WIKIART = (
    "Not searched. Only when none of these results is the same work, search it with"
    " search_wikiart. When one is, but nothing describes it well enough, look for a"
    " description with read_wikiart."
)
ASK_WIKIPEDIA = (
    "Not searched. It is mainly for a better description: read about the result that"
    " is the same work with read_wikipedia. Only when no other source has the work,"
    " search it with search_wikipedia."
)


async def search_sources(
    ctx: RunContext[Workbench], words: Words, like: Like = None
) -> Answer:
    """Search every metadata source that is switched on, in the user's order.

    Each result has a reference, by which you can look at its picture. With like,
    Artwall compares their pictures with that of the user's work: one with
    same_picture shows the same work. Any other can be another work, however close it
    is. When none has it, Artwall also searches for the title of that work, once and
    without the artist if it knows them, and tells what is new as title_search.
    """
    users = await users_work(ctx, like)
    in_use = await switched_on(ctx.deps)
    if in_use.none:
        raise ToolProblemError("search the sources", "No source is switched on.")
    ctx.deps.searched_names.add(name_key(words))
    if users is not None:
        ctx.deps.compared_words.add((users[0].id, words_key(words)))
    asked = await ask_each(ctx.deps, in_use.first, words, users)
    found = answer_of(ctx.deps, asked, words)
    if users is not None:
        ctx.deps.done_comparing.add((users[0].id, words_key(words)))
        found = await with_title_search(ctx.deps, found, asked, users)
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


async def with_more_details(
    ctx: RunContext[Workbench], found: FoundResult
) -> FoundResult:
    """Return a result with all its details when they are quick to get, and otherwise as
    it is. It is for details that a task can do without, so it never ends the task: not
    when an hour is spent, and not for a slow source."""
    library = ctx.deps.library
    seconds = min(SECONDS_FOR_MORE, ctx.deps.seconds_left() - SECONDS_TO_DECIDE)
    try:
        async with asyncio.timeout(max(0.0, seconds)):
            full = await completed(
                found.reference,
                library.sources,
                library.recent,
                library.courtesy,
                priority=Priority.CURATOR,
            )
    except (SourceError, TimeoutError):  # A spent hour is a SourceError too.
        return found
    return full or found


async def look_at_found_picture(
    ctx: RunContext[Workbench], reference: Reference
) -> Answer:
    """Look at a small copy of the picture of a result that you found."""
    library = ctx.deps.library
    found = result_of(ctx.deps, reference)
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
    ctx.deps.showing[found.reference] = picture
    return Answer(
        {"picture": title, "source": source},
        (f"Looked at the picture of “{title or 'a result'}” from {source}",),
        picture,
    )
