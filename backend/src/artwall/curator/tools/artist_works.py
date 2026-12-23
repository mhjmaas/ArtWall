"""The tools that go through the works of an artist, for a work whose file has a wrong
title: listing them, and finding those whose pictures are closest to the user's."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Annotated

from pydantic import Field
from pydantic_ai import RunContext

from artwall.artworks.record import ArtworkRecord
from artwall.curator.exceptions import WIKIART_LAST, RefusedError, ToolProblemError
from artwall.curator.tools.answers import Answer
from artwall.curator.tools.art import UNREADABLE, Page
from artwall.curator.tools.compared import (
    SECONDS_TO_DECIDE,
    Like,
    how_close,
    passed_by,
    remember_compared,
    users_work,
)
from artwall.curator.tools.listing import Works, works_in
from artwall.curator.tools.places import file_names_of
from artwall.curator.tools.searching import result_for_model, switched_on, waiting
from artwall.curator.workbench import Workbench
from artwall.lookup.by_artist.comparing import Compared, compare
from artwall.lookup.by_artist.likely import likely_first
from artwall.lookup.by_artist.listed import artist_key
from artwall.lookup.picture import UnusablePictureError
from artwall.lookup.source import Source
from artwall.lookup.spent import SourceSpentError

DOING = "list an artist’s works"
PAGE_SIZE = 50
CLOSEST = 10
COMPARE_SECONDS = 90.0
"""How long one call compares pictures. A task has several times as much."""
Artist = Annotated[
    str, Field(min_length=1, max_length=200, description="The artist’s full name.")
]
OTHERS_FIRST = "Ask the other sources first, with list_artist_works."
TELL_SECONDS = 0.5
"""How often users see how many pictures it has compared, at most."""
GO_ON = (
    "There was no time to compare the rest. When one of these is clearly the same"
    " work, save it now. Only when none is, ask again with the same artist and picture"
    " to go on."
)
LOOK_NOW = (
    "The first picture shows the same work, so the rest was not compared. Look at it"
    " and at the user's picture, and save it now. Only when you see that it is another"
    " work after all, ask again with the same artist and picture to go on."
)
SAVE_NOW = (
    "The first picture shows the same work, so the rest was not compared. When it is by"
    " the same artist, it is the same work, also when its title differs: save it now."
    " Only when the artist is another, ask again to go on."
)
DECIDE = (
    "This task has no time to compare the rest. Decide with those that were compared,"
    " and say in the notes how many are left."
)


@dataclass(frozen=True)
class ListAnswer(Answer):
    """What the sources have of an artist, and which works those are."""

    value: dict[str, object]


async def list_artist_works(
    ctx: RunContext[Workbench], artist: Artist, like: Like = None, page: Page = 1
) -> Answer:
    """List the works of an artist that the sources have, 50 to a page.

    With like, Artwall compares their pictures with that of the user's work, and
    returns only the 10 closest, the closest first. One with same_picture shows the
    same work. Any other can be another work, however close it is, so look at both
    before you say that it is the same.
    """
    in_use = await switched_on(ctx.deps)
    if in_use.none:
        raise ToolProblemError(DOING, "No source is switched on.")
    answer = await listed_works(ctx, in_use.first, artist, like, page)
    # Not before they answered, because a model may ask WikiArt in the same turn.
    ctx.deps.listed_others.add(artist_key(artist))
    return answer


async def list_artist_works_in_wikiart(
    ctx: RunContext[Workbench], artist: Artist, like: Like = None, page: Page = 1
) -> Answer:
    """List the works of an artist that WikiArt has, as list_artist_works does for
    the other sources. Use it only when none of those has the same work."""
    in_use = await switched_on(ctx.deps)
    if in_use.wikiart is None:
        raise ToolProblemError(DOING, "WikiArt is switched off.")
    if in_use.first and artist_key(artist) not in ctx.deps.listed_others:
        raise RefusedError(WIKIART_LAST, OTHERS_FIRST)
    try:
        return await listed_works(ctx, [in_use.wikiart], artist, like, page)
    except SourceSpentError as spent:
        raise waiting(ctx.deps, spent) from spent


async def listed_works(
    ctx: RunContext[Workbench],
    sources: list[Source],
    artist: str,
    like: str | None,
    page: int = 1,
    seconds: float | None = None,
) -> ListAnswer:
    """List the works of an artist in these sources, as the tools do. With seconds, each
    has to answer within those."""
    # Before asking the sources, which can take long.
    ctx.deps.doing(f"Looking up the works by {artist}")
    compared_with = await users_work(ctx, like, DOING)
    artwork_id = compared_with[0].id if compared_with else None
    listed = await works_in(ctx.deps, sources, artist, artwork_id, seconds)
    works, steps = listed.works, listed.steps
    if compared_with is None:
        found = _on_page(ctx.deps, works, page)
    else:
        found, step = await _closest(ctx.deps, works, *compared_with, artist)
        steps += [step] if works else []
    return ListAnswer(
        {"sources": listed.told, **found},
        tuple(steps),
        failed=frozenset(listed.failed),
    )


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
    workbench: Workbench,
    works: Works,
    record: ArtworkRecord,
    picture: bytes,
    artist: str,
) -> tuple[dict[str, object], str]:
    """Return the works whose pictures are closest, and the step that it took.

    It starts with those whose titles are most like the user's, and stops when it
    recognizes the work, for the model to look at. When the model asks again, it goes
    on past that one.
    """
    told_at = 0.0

    def tell(done: int, of: int) -> None:
        nonlocal told_at
        if of and time.monotonic() - told_at >= TELL_SECONDS:
            told_at = time.monotonic()
            workbench.doing(f"Comparing your picture with works by {artist}", done, of)

    titles = (record.title, *file_names_of(record))
    works = likely_first(works, titles, artist, record.year)
    seconds = min(COMPARE_SECONDS, workbench.seconds_left() - SECONDS_TO_DECIDE)
    try:
        compared = await compare(
            picture,
            works,
            workbench.library.courtesy,
            seconds=max(0.0, seconds),
            passed=passed_by(workbench, record),
            on_compared=tell,
        )
    except UnusablePictureError as error:
        raise ToolProblemError(DOING, UNREADABLE) from error
    can_go_on = workbench.seconds_left() - SECONDS_TO_DECIDE > COMPARE_SECONDS / 3
    remember_compared(workbench, record, works, compared)
    look = LOOK_NOW if workbench.sees_pictures else SAVE_NOW
    what_next = look if compared.recognized else GO_ON if can_go_on else DECIDE
    closest = compared.closest[:CLOSEST]
    shown = [works[close.number] for close in closest]
    found: dict[str, object] = {
        "works": [
            {
                "source": source.name,
                **how_close(close),
                **result_for_model(reference, result),
            }
            for close, reference, (source, result) in zip(
                closest, _remembered(workbench, shown), shown, strict=True
            )
        ],
        "pictures": _counted(compared, what_next),
    }
    return found, f"Compared the picture with {_number(compared)}"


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
    if compared.recognized:
        return f"{others}, and recognized the work"
    return f"{others}, with {compared.left} left" if compared.left else others
