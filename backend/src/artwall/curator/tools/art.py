"""The tools that read the art. They see only art: never an AI image or another
picture, nor the name of its file or folder."""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import PurePosixPath
from typing import Annotated

from fastapi.concurrency import run_in_threadpool
from pydantic import Field
from pydantic_ai import RunContext

from artwall.artworks.record import ArtworkRecord, CurationStatus
from artwall.catalog.active_filters import ActiveFilters
from artwall.catalog.store import Catalog
from artwall.curator.exceptions import NOT_THERE, RefusedError, ToolProblemError
from artwall.curator.tools.answers import Answer
from artwall.curator.tools.pictures import UNREADABLE_ERRORS, small_copy
from artwall.curator.workbench import Workbench
from artwall.wall.pages import origins_payload

PAGE_SIZE = 20
FOLDER_PAGE_SIZE = 200
Page = Annotated[int, Field(ge=1, le=10_000)]
NO_ART = "There is no work of art with this ID."
FINDING = "Looking through your art"
UNREADABLE = "The picture could not be read."
Words = Annotated[str, Field(max_length=200)]
Names = Annotated[list[Words], Field(max_length=20)]
ArtworkId = Annotated[str, Field(max_length=2_000)]


def place_of(record: ArtworkRecord) -> dict[str, str]:
    """Return the file name and the folder of an artwork, "" for the art root."""
    path = PurePosixPath(record.relative_path)
    folder = path.parent.as_posix()
    return {"file": path.name, "folder": "" if folder == "." else folder}


def _saw(ctx: RunContext[Workbench], records: Iterable[ArtworkRecord]) -> None:
    """Keep that the task has seen these works, for a task that has to see most."""
    for record in records:
        ctx.deps.seen[record.id] = place_of(record)["folder"]


def _works(count: int) -> str:
    return "no work" if count == 0 else f"{count} work{'s' if count != 1 else ''}"


def _pages(total: int, size: int) -> int:
    return -(-total // size)


async def look_through_art_folders(
    ctx: RunContext[Workbench], page: Page = 1
) -> Answer:
    """Return the folders that hold art, with their number of works, 200 to a
    page."""
    ctx.deps.doing("Looking through the art folders")
    folders = await run_in_threadpool(ctx.deps.library.catalog.art_folders)
    start = (page - 1) * FOLDER_PAGE_SIZE
    value = {
        "folders": [
            {"folder": folder["folder"], "works": folder["count"]}
            for folder in folders[start : start + FOLDER_PAGE_SIZE]
        ],
        "total": len(folders),
        "page": page,
        "pages": _pages(len(folders), FOLDER_PAGE_SIZE),
    }
    return Answer(value, ("Looked through the art folders",))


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
    ctx.deps.doing(f"Looking for “{words}” in your art" if words else FINDING)
    filters = ActiveFilters(
        query=words,
        folders=folders or (),
        artists=artists or (),
        years=years or (),
        styles=styles or (),
        tags=tags or (),
        collections=collections or (),
        statuses=statuses or (),
        kinds=("art",),
    )
    found = await run_in_threadpool(
        ctx.deps.library.catalog.snapshot_page,
        PAGE_SIZE,
        (page - 1) * PAGE_SIZE,
        filters,
    )
    _saw(ctx, found.records)
    value = {
        "works": [
            {
                "id": record.id,
                "title": record.title,
                "artist": record.artist,
                "year": record.year,
                **place_of(record),
            }
            for record in found.records
        ],
        "total": found.total,
        "page": page,
        "pages": _pages(found.total, PAGE_SIZE),
    }
    step = f"Found {_works(found.total)}" + (f" for “{words}”" if words else "")
    return Answer(value, (step,))


def art_of(catalog: Catalog, artwork_id: str) -> ArtworkRecord | None:
    """Return an artwork, unless it is no art."""
    record = catalog.find(artwork_id)
    return record if record is not None and record.kind == "art" else None


async def _art(
    ctx: RunContext[Workbench], artwork_id: str, doing: str
) -> ArtworkRecord:
    record = await run_in_threadpool(art_of, ctx.deps.library.catalog, artwork_id)
    if record is None:
        raise RefusedError(NOT_THERE, NO_ART)
    return record


async def picture_of(
    ctx: RunContext[Workbench], artwork_id: str, doing: str
) -> tuple[ArtworkRecord, bytes]:
    """Return a work of art with its picture, or refuse."""
    record = await _art(ctx, artwork_id, doing)
    try:
        picture = await run_in_threadpool(ctx.deps.library.thumbnails.get, record)
    except UNREADABLE_ERRORS as error:
        raise ToolProblemError(doing, UNREADABLE) from error
    return record, picture


async def read_artwork(ctx: RunContext[Workbench], id: ArtworkId) -> Answer:
    """Return everything stored about a work of art: its details, where each came
    from, what the user removed, its status, the Curator's notes, and its file."""
    ctx.deps.doing("Reading the file name and details")
    record = await _art(ctx, id, "read an artwork")
    _saw(ctx, [record])
    value = {
        "id": record.id,
        **place_of(record),
        "title": record.title,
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
        "notes": record.curators_notes,
    }
    return Answer(value, (f"Read the details of “{record.title}”",))


async def look_at_picture(ctx: RunContext[Workbench], id: ArtworkId) -> Answer:
    """Look at a small copy of the picture of a work of art."""
    ctx.deps.doing("Looking at your picture")
    record, thumbnail = await picture_of(ctx, id, "look at a picture")
    _saw(ctx, [record])
    try:
        picture = await run_in_threadpool(small_copy, thumbnail)
    except UNREADABLE_ERRORS as error:
        raise ToolProblemError("look at a picture", UNREADABLE) from error
    ctx.deps.showing[record.id] = picture
    return Answer(
        {"picture": place_of(record)["file"]},
        (f"Looked at the picture of “{record.title}”",),
        picture,
    )
