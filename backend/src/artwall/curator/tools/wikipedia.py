"""The tools that ask Wikipedia, which comes after the other sources: mainly for a
better description of a work that they found, and to find one that none of them has."""

from __future__ import annotations

from dataclasses import replace

from pydantic_ai import RunContext

from artwall.curator.exceptions import (
    NOT_THERE,
    WIKIPEDIA_LAST,
    RefusedError,
    ToolProblemError,
)
from artwall.curator.tools.answers import Answer
from artwall.curator.tools.compared import Like, users_work
from artwall.curator.tools.references import (
    UNKNOWN_REFERENCE,
    Reference,
    reference_in,
    result_of,
)
from artwall.curator.tools.searching import result_for_model, searched, switched_on
from artwall.curator.tools.sources import (
    Words,
    with_details,
)
from artwall.curator.workbench import Workbench
from artwall.lookup.client import SourceClient, SourceError
from artwall.lookup.pace import Priority
from artwall.lookup.source import WIKIART_ID
from artwall.lookup.wikipedia.article import article_about, item_of

SWITCHED_OFF = "Wikipedia is switched off."
SEARCHING = "search Wikipedia"
READING = "read about this work in Wikipedia"
OTHERS_FIRST = "Search the other sources first, with search_sources."
WIKIART_FIRST = "Search WikiArt first, with search_wikiart."
NOTHING_MORE = (
    "Wikipedia has no article about this work, or one that hardly tells anything. Use"
    " the description of the result, or leave the description out."
)
TRY_WIKIART = (
    "Wikipedia has no article about this work, or one that hardly tells anything. Use"
    " the description of the result. When that says little, look for one with"
    " read_wikiart."
)
USE_IT = (
    "When the result is the same work, rewrite the description from this text, with"
    " this reference as description_from. The result itself stays the match."
)


async def read_wikipedia(ctx: RunContext[Workbench], reference: Reference) -> Answer:
    """Read what Wikipedia tells about a result that is the same work as the user's,
    to write a more accurate description. It finds the article by itself."""
    workbench = ctx.deps
    in_use = await switched_on(workbench)
    wikipedia = in_use.wikipedia
    if wikipedia is None:
        raise ToolProblemError(READING, SWITCHED_OFF)
    # An article that was read already stands for its result.
    reference = reference_in(workbench, reference)
    reference = workbench.articles.get(reference, reference)
    before = result_of(workbench, reference)
    if before is None:
        raise RefusedError(NOT_THERE, UNKNOWN_REFERENCE)
    # A result of WikiArt has the link to its page only with its details.
    found = await with_details(ctx, before)
    more: dict[str, object] = (
        {}
        if found.result == before.result
        else {"result": result_for_model(reference, found.result)}
    )
    name = found.result.title or "a result"
    workbench.doing(f"Reading about “{name}” in Wikipedia")
    courtesy = workbench.library.courtesy
    try:
        async with SourceClient(
            wikipedia, courtesy, priority=Priority.CURATOR
        ) as client:
            item = await item_of(client.fetch, courtesy.wikidata, found.result)
            article = (
                await article_about(client.fetch, courtesy.wikidata, item)
                if item
                else None
            )
    except SourceError as error:
        raise ToolProblemError(READING, str(error)) from error
    if article is None:
        step = f"Found nothing more about “{name}” in Wikipedia"
        asks_wikiart = in_use.wikiart is not None and before.source.id != WIKIART_ID
        why = TRY_WIKIART if asks_wikiart else NOTHING_MORE
        return Answer({"article": None, "why": why, **more}, (step,))
    result = replace(
        found.result, description=article.text, link=article.link, details_id=None
    )
    [own] = workbench.library.recent.remember(wikipedia, [result])
    workbench.references.add(own)
    workbench.articles[own] = reference
    return Answer(
        {
            "reference": own,
            "article": article.title,
            "language": article.language,
            "text": article.text,
            "next": USE_IT,
            **more,
        },
        (f"Read about “{name}” in Wikipedia",),
    )


async def search_wikipedia(
    ctx: RunContext[Workbench], words: Words, like: Like = None
) -> Answer:
    """Search Wikipedia for a work of art. Use it only as a last resort, when no
    other source has the same work.

    Each result has a reference, by which you can look at its picture. With like,
    their pictures are compared, as search_sources does.
    """
    users = await users_work(ctx, like)
    in_use = await switched_on(ctx.deps)
    if in_use.wikipedia is None:
        raise ToolProblemError(SEARCHING, SWITCHED_OFF)
    if in_use.first and not ctx.deps.searched_others:
        raise RefusedError(WIKIPEDIA_LAST, OTHERS_FIRST)
    if in_use.wikiart is not None and not ctx.deps.searched_wikiart:
        raise RefusedError(WIKIPEDIA_LAST, WIKIART_FIRST)
    return await searched(ctx.deps, [in_use.wikipedia], words, users)
