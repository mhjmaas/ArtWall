"""What the tools that find results have in common to compare their pictures with that
of the user's work."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Annotated

from pydantic import Field

from artwall.artworks.record import ArtworkRecord
from artwall.core.codes import told
from artwall.curator.exceptions import CouldNotError, ToolProblemError
from artwall.curator.steps import UNREADABLE, CouldNot, pictures_not_compared
from artwall.curator.tools.art import ArtworkId, picture_of
from artwall.curator.workbench import Workbench
from artwall.lookup.by_artist.comparing import Close, Compared, compare
from artwall.lookup.results.picture import UnusablePictureError
from artwall.lookup.results.result import SourceResult
from artwall.lookup.sources.source import Source

SEARCH_SECONDS = 20.0
"""How long the pictures of what one source found are compared, at most."""
Like = Annotated[
    ArtworkId | None,
    Field(
        description="The ID of the user's work to compare pictures with. Leave it out"
        " for the work of this task."
    ),
]
Users = tuple[ArtworkRecord, bytes]
"""A work of the user, with its picture."""
ComparedResult = tuple[SourceResult, Close | None]
"""A result with how close its picture is to the user's, if they were compared."""


async def users_work(
    workbench: Workbench, like: str | None, could_not: CouldNot = pictures_not_compared
) -> Users | None:
    """Return the user's work to compare with: the one that is given, or else that of
    the task, if it has one. Only one that is given is refused when it has no picture,
    because a search can do without."""
    if like:
        return await picture_of(workbench, like, could_not)
    if workbench.artwork_id is None:
        return None
    try:
        return await picture_of(workbench, workbench.artwork_id, could_not)
    except ToolProblemError:
        return None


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
            workbench.recognized[pair] = close.closeness


async def compared_results(
    workbench: Workbench, source: Source, results: Sequence[SourceResult], users: Users
) -> list[ComparedResult]:
    """Compare the pictures of what a source found with the user's. Return each result
    with how close it is, or with nothing when its picture could not be had."""
    if not any(result.picture for result in results):
        return [(result, None) for result in results]
    record, picture = users
    workbench.doing(told("comparing-with-source", source=source.name))
    works = [(source, result) for result in results]
    # Near the end of the task, most of the time is for looking and saving.
    seconds = max(0.0, min(SEARCH_SECONDS, workbench.seconds_left() / 4))
    try:
        compared = await compare(
            picture, works, workbench.library.courtesy, seconds=seconds
        )
    except UnusablePictureError as error:
        raise CouldNotError(pictures_not_compared, UNREADABLE) from error
    remember_compared(workbench, record, works, compared)
    close_by_number = {close.number: close for close in compared.closest}
    return [
        (result, close_by_number.get(number)) for number, result in enumerate(results)
    ]
