"""The tool that goes through the works of an artist, for a work whose file has a wrong
title: it lists them, or finds those whose pictures are closest to the user's."""

from __future__ import annotations

import time
from dataclasses import replace

from pydantic_ai import RunContext

from artwall.artworks.record import ArtworkRecord
from artwall.core.codes import told
from artwall.curator.exceptions import CouldNotError
from artwall.curator.situations import Situation
from artwall.curator.steps import UNREADABLE, Step, artist_not_listed
from artwall.curator.tools.answers import Answer
from artwall.curator.tools.art import Page
from artwall.curator.tools.compared import (
    Like,
    Users,
    passed_by,
    remember_compared,
    users_work,
)
from artwall.curator.tools.listing import Works, works_in
from artwall.curator.tools.own_titles import own_titles
from artwall.curator.tools.searching import FoundAnswer, Told
from artwall.curator.tools.where import GivenWhere, looking
from artwall.curator.tools.words import Artist
from artwall.curator.workbench import Workbench
from artwall.lookup.by_artist.comparing import Compared, compare
from artwall.lookup.by_artist.likely import likely_first
from artwall.lookup.results.picture import UnusablePictureError
from artwall.lookup.sources.source import Source

PAGE_SIZE = 50
ON_A_PAGE = ("source", "reference", "title", "artist", "year", "has_picture")
"""What tells the works on a page apart, of which there is no room for the rest."""
CLOSEST = 10
COMPARE_SECONDS = 90.0
"""How long one call compares pictures. A task has several times as much."""
TELL_SECONDS = 0.5
"""How often users see how many pictures it has compared, at most."""


async def list_artist_works(
    ctx: RunContext[Workbench],
    artist: Artist,
    like: Like = None,
    where: GivenWhere = None,
    page: Page = 1,
) -> Answer:
    """List the works of an artist, for a work that a search does not find.

    Artwall compares their pictures with that of the user's work, and returns the 10
    closest: one with same_picture shows the same work. Any other can be another work,
    however high its closeness. When some are left, ask again to go on with those.
    Without a work to compare with, it returns all works, 50 to a page.
    """
    workbench = ctx.deps
    look = await looking(workbench, artist, where, artist_not_listed, by_artist=True)
    users = await users_work(workbench, like, artist_not_listed)
    return await listed_works(workbench, look.sources, look.words, users, page)


async def listed_works(
    workbench: Workbench,
    sources: list[Source],
    artist: str,
    users: Users | None,
    page: int = 1,
    most_seconds: float | None = None,
) -> FoundAnswer:
    """List the works of an artist in these sources, a page of them or those that are
    closest to the user's work. With the most seconds that a source may take, each has
    to answer within those, and within its share of the time that is left."""
    # Before asking the sources, which can take long.
    workbench.doing(told("looking-up-artist", artist=artist))
    artwork_id = users[0].id if users else None
    listed = await works_in(workbench, sources, artist, artwork_id, most_seconds)
    works, steps = listed.works, listed.steps
    if users is None:
        value = {"sources": listed.about, **_on_page(workbench, works, page)}
        return FoundAnswer(value, tuple(steps))
    compared, closest = await _closest(workbench, works, *users, artist)
    steps += [_compared_with(compared)] if works else []
    goes_on = workbench.seconds_to_spare() > COMPARE_SECONDS / 3
    return FoundAnswer(
        {
            "sources": listed.about,
            "works": [one.with_source for one in closest],
            "pictures": _counted(compared, goes_on),
        },
        tuple(steps),
        situations=_situations(compared, goes_on),
        results=tuple(closest),
    )


def _on_page(workbench: Workbench, works: Works, page: int) -> dict[str, object]:
    """Return a page of the works."""
    start = (page - 1) * PAGE_SIZE
    shown = _remembered(workbench, works[start : start + PAGE_SIZE])
    return {
        "works": [
            {
                name: value
                for name, value in one.with_source.items()
                if name in ON_A_PAGE
            }
            for one in shown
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
) -> tuple[Compared, list[Told]]:
    """Return what came of comparing the works, and those whose pictures are closest.

    It starts with those whose titles are most like the user's, and stops when it
    recognizes the work, for the model to look at. When the model asks again, it goes
    on past that one.
    """
    told_at = 0.0

    def tell(done: int, of: int) -> None:
        nonlocal told_at
        if of and time.monotonic() - told_at >= TELL_SECONDS:
            told_at = time.monotonic()
            workbench.doing(told("comparing-with-artist", artist=artist), done, of)

    titles = [" ".join(one.words()) for one in own_titles(record)]
    works = likely_first(works, titles, artist, record.year)
    try:
        compared = await compare(
            picture,
            works,
            workbench.library.courtesy,
            seconds=workbench.seconds_for(COMPARE_SECONDS),
            passed=passed_by(workbench, record),
            on_compared=tell,
        )
    except UnusablePictureError as error:
        raise CouldNotError(artist_not_listed, UNREADABLE) from error
    remember_compared(workbench, record, works, compared)
    closest = compared.closest[:CLOSEST]
    shown = _remembered(workbench, [works[close.number] for close in closest])
    return compared, [
        replace(one, close=close) for one, close in zip(shown, closest, strict=True)
    ]


def _remembered(workbench: Workbench, works: Works) -> list[Told]:
    """Give each work a reference, by which the task knows it."""
    given = [
        Told(source, workbench.library.recent.remember(source, [result])[0], result)
        for source, result in works
    ]
    workbench.references.update(one.reference for one in given)
    return given


def _situations(compared: Compared, goes_on: bool) -> tuple[Situation, ...]:
    if compared.recognized:
        return ("recognized",)
    if not compared.left:
        return ()
    return ("works left",) if goes_on else ("no time left",)


def _counted(compared: Compared, goes_on: bool) -> dict[str, object]:
    """Tell what was compared, and what was not, so that nothing goes unnoticed."""
    counted: dict[str, object] = {"compared": len(compared.closest)}
    if compared.without_picture:
        counted["works_without_a_picture"] = compared.without_picture
    if compared.unusable:
        counted["could_not_be_fetched_or_read"] = compared.unusable
    if compared.left:
        counted |= {"left": compared.left, "time_to_go_on": goes_on}
    return counted


def _compared_with(compared: Compared) -> Step:
    count, left = len(compared.closest), compared.left
    step = f"Compared the picture with {count} other{'' if count == 1 else 's'}"
    if compared.recognized:
        return Step(
            told("pictures-compared-and-recognized", others=count),
            f"{step}, and recognized the work",
        )
    if left:
        return Step(
            told("pictures-compared-in-part", others=count, left=left),
            f"{step}, with {left} left",
        )
    return Step(told("pictures-compared", others=count), step)
