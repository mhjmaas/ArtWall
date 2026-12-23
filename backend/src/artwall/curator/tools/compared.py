"""What the tools that find results have in common to compare their pictures with that
of the user's work."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Annotated

from pydantic import Field
from pydantic_ai import RunContext

from artwall.artworks.record import ArtworkRecord
from artwall.curator.exceptions import ToolProblemError
from artwall.curator.tools.art import UNREADABLE, ArtworkId, picture_of
from artwall.curator.workbench import Workbench
from artwall.lookup.by_artist.comparing import Close, Compared, compare
from artwall.lookup.picture import UnusablePictureError
from artwall.lookup.search import SourceResult
from artwall.lookup.source import Source

DOING = "compare pictures"
SEARCH_SECONDS = 20.0
"""How long the pictures of what one source found are compared, at most."""
SECONDS_TO_DECIDE = 150.0
"""What is left of the task for the model, to look at the closest and to save."""
Like = Annotated[
    ArtworkId | None,
    Field(description="The ID of a work of art of the user, to compare pictures with."),
]
Users = tuple[ArtworkRecord, bytes]
"""A work of the user, with its picture."""


async def users_work(
    ctx: RunContext[Workbench], like: str | None, doing: str = DOING
) -> Users | None:
    """Return the user's work to compare with, if there is one, or refuse."""
    return None if like is None else await picture_of(ctx, like, doing)


def how_close(close: Close) -> dict[str, object]:
    """Tell the model how close the picture of a result is to the user's."""
    told: dict[str, object] = {"closeness": round(close.closeness, 2)}
    return {**told, "same_picture": True} if close.same else told


def passed_by(workbench: Workbench, record: ArtworkRecord) -> set[str]:
    """Return the addresses of the pictures in which the work was recognized before,
    which the model knows about."""
    return {
        address
        for artwork_id, address in workbench.recognized
        if artwork_id == record.id
    }


def remember_compared(
    workbench: Workbench,
    record: ArtworkRecord,
    works: Sequence[tuple[Source, SourceResult]],
    compared: Compared,
) -> None:
    """Keep in which pictures the work was looked for by their details, and in which it
    was recognized. One of which only the print was compared could not be recognized."""
    for close in compared.closest:
        if not close.checked:
            continue
        pair = (record.id, works[close.number][1].picture or "")
        workbench.compared.add(pair)
        if close.same:
            workbench.recognized.add(pair)


async def compared_results(
    workbench: Workbench, source: Source, results: Sequence[SourceResult], users: Users
) -> dict[int, Close]:
    """Compare the pictures of what a source found with the user's. Return how close
    they are, by their place among the results, without those that could not be had."""
    if not any(result.picture for result in results):
        return {}
    record, picture = users
    workbench.doing(f"Comparing your picture with what {source.name} found")
    works = [(source, result) for result in results]
    # Near the end of the task, most of the time is for looking and saving.
    seconds = max(0.0, min(SEARCH_SECONDS, workbench.seconds_left() / 4))
    try:
        compared = await compare(
            picture, works, workbench.library.courtesy, seconds=seconds
        )
    except UnusablePictureError as error:
        raise ToolProblemError(DOING, UNREADABLE) from error
    remember_compared(workbench, record, works, compared)
    return {close.number: close for close in compared.closest}
