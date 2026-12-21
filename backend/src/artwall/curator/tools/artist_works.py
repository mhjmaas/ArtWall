"""The tools that go through the works of an artist, for a work whose file has a wrong
title: listing them, and finding those whose pictures are closest to the user's."""

from __future__ import annotations

from typing import Annotated

from pydantic import Field
from pydantic_ai import RunContext

from artwall.curator.exceptions import ToolProblemError
from artwall.curator.tools.answers import Answer
from artwall.curator.tools.art import UNREADABLE, ArtworkId, Page, picture_of
from artwall.curator.tools.sources import result_for_model, switched_on, waiting
from artwall.curator.workbench import Workbench
from artwall.lookup.by_artist.comparing import Compared, compare
from artwall.lookup.by_artist.listed import artist_key
from artwall.lookup.by_artist.listing import can_list, works_by
from artwall.lookup.client import SourceError
from artwall.lookup.picture import UnusablePictureError
from artwall.lookup.search import SourceResult
from artwall.lookup.source import Source
from artwall.lookup.spent import SourceSpentError

DOING = "list an artist’s works"
PAGE_SIZE = 50
CLOSEST = 10
COMPARE_SECONDS = 90.0
"""How long one call compares pictures. A task has several times as much."""
SECONDS_TO_DECIDE = 150.0
"""What a comparison leaves of the task, to look at the closest and to save."""
Artist = Annotated[
    str, Field(min_length=1, max_length=200, description="The artist’s full name.")
]
Like = Annotated[
    ArtworkId | None,
    Field(description="The ID of a work of art of the user, to compare pictures with."),
]
CANNOT_LIST = "It cannot list works by artist."
NOT_FOUND = "It does not know an artist with this name."
OTHERS_FIRST = "Ask the other sources first, with list_artist_works."
GO_ON = (
    "There was no time to compare the rest. Ask again with the same artist and"
    " picture to go on."
)
DECIDE = (
    "This task has no time to compare the rest. Decide with those that were compared,"
    " and say in the notes how many are left."
)

Works = list[tuple[Source, SourceResult]]


async def list_artist_works(
    ctx: RunContext[Workbench], artist: Artist, like: Like = None, page: Page = 1
) -> Answer:
    """List the works of an artist that the sources have, 50 to a page.

    With like, Artwall compares their pictures with that of the user's work, and
    returns only the 10 closest, the closest first. A close picture can still be
    another work, so look at both before you say that it is the same.
    """
    sources, wikiart = await switched_on(ctx.deps)
    if not sources and wikiart is None:
        raise ToolProblemError(DOING, "No source is switched on.")
    answer = await _listed(ctx, sources, artist, like, page)
    # Not before they answered, because a model may ask WikiArt in the same turn.
    ctx.deps.listed_others.add(artist_key(artist))
    return answer


async def list_artist_works_in_wikiart(
    ctx: RunContext[Workbench], artist: Artist, like: Like = None, page: Page = 1
) -> Answer:
    """List the works of an artist that WikiArt has, as list_artist_works does for
    the other sources. Use it only when none of those has the same work."""
    sources, wikiart = await switched_on(ctx.deps)
    if wikiart is None:
        raise ToolProblemError(DOING, "WikiArt is switched off.")
    if sources and artist_key(artist) not in ctx.deps.listed_others:
        raise ToolProblemError(DOING, OTHERS_FIRST)
    try:
        return await _listed(ctx, [wikiart], artist, like, page)
    except SourceSpentError as spent:
        raise waiting(ctx.deps, spent) from spent


async def _listed(
    ctx: RunContext[Workbench],
    sources: list[Source],
    artist: str,
    like: str | None,
    page: int,
) -> Answer:
    # Before asking the sources, which can take long.
    picture = None if like is None else (await picture_of(ctx, like, DOING))[1]
    told, steps, works = await _works(ctx.deps, sources, artist)
    if picture is None:
        found = _on_page(ctx.deps, works, page)
    else:
        found, step = await _closest(ctx.deps, works, picture)
        steps += [step] if works else []
    return Answer({"sources": told, **found}, tuple(steps))


def _on_page(workbench: Workbench, works: Works, page: int) -> dict[str, object]:
    """Return a page of the works, with what tells them apart."""
    start = (page - 1) * PAGE_SIZE
    shown = works[start : start + PAGE_SIZE]
    return {
        "works": [
            {
                "reference": reference,
                "source": source.name,
                "title": result.title,
                "artist": result.artist,
                "year": result.year,
                "has_picture": result.picture is not None,
            }
            for reference, (source, result) in zip(
                _remembered(workbench, shown), shown, strict=True
            )
        ],
        "page": page,
        "pages": -(-len(works) // PAGE_SIZE),
    }


async def _closest(
    workbench: Workbench, works: Works, picture: bytes
) -> tuple[dict[str, object], str]:
    """Return the works whose pictures are closest, and the step that it took."""
    seconds = min(COMPARE_SECONDS, workbench.seconds_left() - SECONDS_TO_DECIDE)
    try:
        compared = await compare(
            picture, works, workbench.library.courtesy, seconds=max(0.0, seconds)
        )
    except UnusablePictureError as error:
        raise ToolProblemError(DOING, UNREADABLE) from error
    can_go_on = workbench.seconds_left() - SECONDS_TO_DECIDE > COMPARE_SECONDS / 3
    closest = compared.closest[:CLOSEST]
    shown = [works[close.number] for close in closest]
    found: dict[str, object] = {
        "works": [
            {
                "closeness": round(close.closeness, 2),
                "source": source.name,
                **result_for_model(reference, result),
            }
            for close, reference, (source, result) in zip(
                closest, _remembered(workbench, shown), shown, strict=True
            )
        ],
        "pictures": _counted(compared, GO_ON if can_go_on else DECIDE),
    }
    return found, f"Compared the picture with {_number(compared)}"


async def _works(
    workbench: Workbench, sources: list[Source], artist: str
) -> tuple[list[dict[str, object]], list[str], Works]:
    """Ask the sources one after the other. Return what each has, the steps, and all
    the works. One that fails tells why, except that an hour that is spent ends it."""
    told: list[dict[str, object]] = []
    steps: list[str] = []
    works: Works = []
    for source in sources:
        if not can_list(source):
            told.append({"source": source.name, "problem": CANNOT_LIST})
            continue
        try:
            found = await works_by(source, artist, workbench.library.courtesy)
        except SourceSpentError:
            raise
        except SourceError as error:
            told.append({"source": source.name, "problem": str(error)})
            steps.append(f"Could not list works in {source.name}: {error}")
            continue
        if not found.results and found.complete:
            told.append({"source": source.name, "problem": NOT_FOUND})
            steps.append(f"Found no works by {artist} in {source.name}")
            continue
        count = len(found.results)
        about: dict[str, object] = {"source": source.name, "works": count}
        if not found.complete:
            about["not_all"] = (
                f"It has more, of which these are {count}."
                if found.total is None
                else f"It has {found.total}, of which these are {count}."
            )
        told.append(about)
        works += [(source, result) for result in found.results]
        noun = "work" if count == 1 else "works"
        steps.append(f"Looked through {count} {noun} by {artist} in {source.name}")
    return told, steps or [f"Found no source that lists works by {artist}"], works


def _remembered(workbench: Workbench, works: Works) -> list[str]:
    """Give each work a reference, which the task can save it by."""
    references = [
        workbench.library.recent.remember(source, [result])[0]
        for source, result in works
    ]
    workbench.references.update(references)
    return references


def _counted(compared: Compared, what_next: str) -> dict[str, object]:
    """Tell what was compared, and what was not, so that nothing goes unnoticed."""
    counted: dict[str, object] = {"compared": len(compared.closest)}
    if compared.without_picture:
        counted["works_without_a_picture"] = compared.without_picture
    if compared.unusable:
        counted["could_not_be_fetched_or_read"] = compared.unusable
    if compared.left:
        counted |= {"left": compared.left, "next": what_next}
    return counted


def _number(compared: Compared) -> str:
    count = len(compared.closest)
    others = f"{count} other{'' if count == 1 else 's'}"
    return f"{others}, with {compared.left} left" if compared.left else others
