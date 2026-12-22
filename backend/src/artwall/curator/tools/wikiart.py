"""The tool that asks WikiArt for the description of a work that another source found.

It takes three requests at most. When WikiArt cannot be asked any more in this hour,
the work does not wait for it: it has its match, and only goes without a description.
"""

from __future__ import annotations

from pydantic_ai import RunContext

from artwall.artworks.search_text import searchable
from artwall.curator.exceptions import NOT_THERE, RefusedError, ToolProblemError
from artwall.curator.tools.answers import Answer
from artwall.curator.tools.references import (
    UNKNOWN_REFERENCE,
    Reference,
    reference_in,
    result_of,
)
from artwall.curator.tools.searching import result_for_model, switched_on
from artwall.curator.workbench import Workbench
from artwall.lookup.by_artist.listed import artist_key
from artwall.lookup.client import SourceError
from artwall.lookup.pace import Priority
from artwall.lookup.search import SourceResult, search
from artwall.lookup.source import WIKIART_ID
from artwall.lookup.spent import SourceSpentError

READING = "look for a description in WikiArt"
SWITCHED_OFF = "WikiArt is switched off."
FROM_WIKIART = "This result is from WikiArt itself, so it has its description already."
TOO_LITTLE = "This result has no title or no artist to find it by."
SPENT = (
    "WikiArt was asked as often as it allows in an hour. Do not wait for it: save the"
    " match with the description that you have, or without one."
)
NOTHING_MORE = (
    "WikiArt has no description of this work. Use the description that you have, or"
    " leave it out."
)
USE_IT = (
    "When one of these is the same work, rewrite the description from its text, with"
    " its reference as description_from. The result itself stays the match."
)
LOOK_FIRST = (
    " Another title, another year, or several works with this title: only the pictures"
    " tell which is the same work. Look at the user's picture and at those that say"
    " “look_first” before you use their description."
)


async def read_wikiart(ctx: RunContext[Workbench], reference: Reference) -> Answer:
    """Look for a description in WikiArt of a result that is the same work as the
    user's, when it still has none. It finds the work by its title and artist."""
    workbench = ctx.deps
    wikiart = (await switched_on(workbench)).wikiart
    if wikiart is None:
        raise ToolProblemError(READING, SWITCHED_OFF)
    # An article that was read stands for its result.
    reference = reference_in(workbench, reference)
    reference = workbench.articles.get(reference, reference)
    match = result_of(workbench, reference)
    if match is None:
        raise RefusedError(NOT_THERE, UNKNOWN_REFERENCE)
    if match.source.id == WIKIART_ID:
        raise ToolProblemError(READING, FROM_WIKIART)
    title, artist = match.result.title, match.result.artist
    if not title or not artist:
        raise ToolProblemError(READING, TOO_LITTLE)
    workbench.doing(f"Looking for a description of “{title}” in WikiArt")
    try:
        results = await search(
            wikiart,
            f"{title} {artist}",
            workbench.library.courtesy,
            priority=Priority.CURATOR,
        )
    except SourceSpentError as spent:
        raise ToolProblemError(READING, SPENT) from spent
    except SourceError as error:
        raise ToolProblemError(READING, str(error)) from error
    by_artist = [
        one for one in results if artist_key(one.artist or "") == artist_key(artist)
    ]
    alone = sum(_has_title(match.result, one) for one in by_artist) == 1
    described = [
        (one, alone and _has_title(match.result, one) and _fits_year(match.result, one))
        for one in by_artist
        if one.description
    ]
    if not workbench.sees_pictures:
        described = [(one, sure) for one, sure in described if sure]
    if not described:
        return Answer(
            {"works": [], "why": NOTHING_MORE},
            (f"Found no description of “{title}” in WikiArt",),
        )
    references = workbench.library.recent.remember(
        wikiart, [one for one, _ in described]
    )
    works = []
    for own, (one, sure) in zip(references, described, strict=True):
        workbench.references.add(own)
        workbench.articles[own] = reference
        if not sure:
            workbench.to_compare.add(own)
        works.append(
            {**result_for_model(own, one), **({} if sure else {"look_first": True})}
        )
    unsure = any(not sure for _, sure in described)
    return Answer(
        {"works": works, "next": USE_IT + (LOOK_FIRST if unsure else "")},
        (f"Looked for a description of “{title}” in WikiArt",),
    )


def _has_title(match: SourceResult, other: SourceResult) -> bool:
    """Tell whether another result has the title of the match, in some language."""
    titles = {searchable(one) for one in (match.title, *match.names) if one}
    return searchable(other.title or "") in titles


def _fits_year(match: SourceResult, other: SourceResult) -> bool:
    """Tell whether the years are the same, or one of them is not known."""
    return not match.year or not other.year or match.year == other.year
