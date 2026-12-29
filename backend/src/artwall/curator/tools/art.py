"""The tools that read the art. They see only art: never an AI image or another
picture, nor the name of its file or folder."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Annotated

from fastapi.concurrency import run_in_threadpool
from pydantic import Field
from pydantic_ai import RunContext

from artwall.artworks.record import ArtworkRecord, CurationStatus
from artwall.catalog.filters.active import ActiveFilters
from artwall.core.codes import told
from artwall.curator.exceptions import CouldNotError, RefusedError
from artwall.curator.steps import (
    NOT_THERE,
    UNREADABLE,
    CouldNot,
    Step,
    details_read,
    own_picture_not_looked_at,
)
from artwall.curator.tools.answers import Answer
from artwall.curator.tools.pictures import UNREADABLE_ERRORS
from artwall.curator.tools.places import art_folders_of, places_of
from artwall.curator.workbench import Library, Workbench
from artwall.wall.pages import origins_payload

PAGE_SIZE = 20
FOLDER_PAGE_SIZE = 200
Page = Annotated[int, Field(ge=1, le=10_000)]
FOLDERS_LOOKED_THROUGH = Step(
    told("folders-looked-through"), "Looked through the art folders"
)
NO_ART = "There is no work of art with this ID."
Words = Annotated[str, Field(max_length=200)]
Names = Annotated[list[Words], Field(max_length=20)]
ArtworkId = Annotated[str, Field(max_length=2_000)]


def saw(
    workbench: Workbench, records: Iterable[ArtworkRecord], *, with_notes: bool = False
) -> None:
    """Keep that the task has seen these works, for a task that has to see most, and that
    its model hears of them, and of the Curator's notes on them when told so."""
    records = list(records)
    workbench.tells_of(records, with_notes=with_notes)
    for record in records:
        workbench.seen[record.id] = art_folders_of(record)


def _works(count: int) -> str:
    return "no work" if count == 0 else f"{count} work{'s' if count != 1 else ''}"


def _found(count: int, words: str) -> Step:
    if words:
        return Step(
            told("works-found-for", works=count, words=words),
            f"Found {_works(count)} for “{words}”",
        )
    return Step(told("works-found", works=count), f"Found {_works(count)}")


def _pages(total: int, size: int) -> int:
    return -(-total // size)


async def look_through_art_folders(
    ctx: RunContext[Workbench], page: Page = 1
) -> Answer:
    """Return the folders that hold art, with their number of works, 200 to a
    page. A work can be in several folders."""
    ctx.deps.doing(told("looking-through-folders"))
    folders = await run_in_threadpool(ctx.deps.library.catalog.curators_art.folders)
    start = (page - 1) * FOLDER_PAGE_SIZE
    shown = folders[start : start + FOLDER_PAGE_SIZE]
    ctx.deps.tells_of_folders(folder["folder"] for folder in shown)
    value = {
        "folders": [
            {"folder": folder["folder"], "works": folder["count"]} for folder in shown
        ],
        "total": len(folders),
        "page": page,
        "pages": _pages(len(folders), FOLDER_PAGE_SIZE),
    }
    return Answer(value, (FOLDERS_LOOKED_THROUGH,))


async def find_art(
    ctx: RunContext[Workbench],
    words: Words = "",
    folders: Names | None = None,
    artists: Names | None = None,
    years: Names | None = None,
    styles: Names | None = None,
    tags: Names | None = None,
    collections: Names | None = None,
    statuses: Annotated[list[CurationStatus], Field(max_length=5)] | None = None,
    page: Page = 1,
) -> Answer:
    """Find works of art as the wall's search and filters do, 20 to a page.

    Words are searched in every name. Filters of one kind are alternatives, and
    the kinds narrow each other. Years are periods such as "1880s" or "1600s".
    """
    ctx.deps.doing(
        told("looking-for-art", words=words) if words else told("looking-through-art")
    )
    filters = ActiveFilters(
        query=words,
        folders=folders or (),
        artists=artists or (),
        years=years or (),
        styles=styles or (),
        tags=tags or (),
        collections=collections or (),
        statuses=statuses or (),
    )
    found = await run_in_threadpool(
        ctx.deps.library.catalog.curators_art.page,
        PAGE_SIZE,
        (page - 1) * PAGE_SIZE,
        filters,
    )
    saw(ctx.deps, found.records)
    value = {
        "works": [
            {
                "id": record.id,
                "title": record.title or None,
                "artist": record.artist,
                "year": record.year,
                **places_of(record),
            }
            for record in found.records
        ],
        "total": found.total,
        "page": page,
        "pages": _pages(found.total, PAGE_SIZE),
    }
    return Answer(value, (_found(found.total, words),))


async def _art(workbench: Workbench, artwork_id: str) -> ArtworkRecord:
    find = workbench.library.catalog.curators_art.find
    record = await run_in_threadpool(find, artwork_id)
    if record is None:
        raise RefusedError(NOT_THERE, NO_ART)
    workbench.tells_of([record], with_notes=False)
    return record


def _thumbnail(library: Library, artwork_id: str) -> bytes:
    """Return the picture of a work, which can be in a file that the Curator may not
    know."""
    stored = library.catalog.find(artwork_id)
    if stored is None:
        raise FileNotFoundError(artwork_id)
    return library.thumbnails.get(stored)


async def picture_of(
    workbench: Workbench,
    artwork_id: str,
    could_not: CouldNot = own_picture_not_looked_at,
) -> tuple[ArtworkRecord, bytes]:
    """Return a work of art with its picture, or refuse."""
    record = await _art(workbench, artwork_id)
    try:
        picture = await run_in_threadpool(_thumbnail, workbench.library, record.id)
    except UNREADABLE_ERRORS as error:
        raise CouldNotError(could_not, UNREADABLE) from error
    return record, picture


async def read_artwork(ctx: RunContext[Workbench], id: ArtworkId) -> Answer:
    """Return everything stored about a work of art: its details, where each came
    from, what the user removed, its status, the Curator's notes, and its file."""
    return await read_work(ctx.deps, id)


async def read_work(workbench: Workbench, artwork_id: str) -> Answer:
    """Read a work of art, as the tool does."""
    workbench.doing(told("reading-details"))
    record = await _art(workbench, artwork_id)
    saw(workbench, [record], with_notes=True)
    value = {
        "id": record.id,
        **places_of(record),
        "title": record.title or None,
        "artist": record.artist,
        "year": record.year,
        "style": record.style,
        "description": record.description,
        "tags": list(record.tags),
        "collections": list(record.collections),
        "origins": origins_payload(record),
        "removed_tags": list(record.removed_tags),
        "removed_collections": list(record.removed_collections),
        "status": record.curation_status,
        **({"match_not_confirmed": True} if record.match_not_confirmed else {}),
        "notes": record.curators_notes,
    }
    return Answer(value, (details_read(record.title),))
