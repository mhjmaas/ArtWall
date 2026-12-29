"""HTTP routes for an artwork's pictures: its thumbnail and its original file."""

from __future__ import annotations

import mimetypes
from typing import Annotated

from fastapi import APIRouter, Query
from fastapi.responses import FileResponse, Response

from artwall.catalog.store import Catalog
from artwall.core.addresses import Addressed
from artwall.core.codes import refused
from artwall.thumbnails.store import (
    READING_ERRORS,
    ArtworkSourceNotFoundError,
    ThumbnailSize,
    ThumbnailStore,
)


def create_thumbnail_router(catalog: Catalog, thumbnails: ThumbnailStore) -> APIRouter:
    """Build the routes that serve an artwork's thumbnail and original."""
    router = APIRouter()

    @router.get("/api/art/thumbnail")
    def thumbnail(
        id: Annotated[Addressed, Query(min_length=1)],
        size: ThumbnailSize = ThumbnailSize.LARGE,
    ) -> Response:
        record = catalog.get(id)
        if record is None:
            raise refused(404, "artwork-not-found")
        try:
            content = thumbnails.get(record, size)
        except ArtworkSourceNotFoundError as error:
            raise refused(404, "picture-file-missing") from error
        except READING_ERRORS as error:
            raise refused(422, "thumbnail-not-made") from error
        return Response(
            content, media_type="image/webp", headers={"Cache-Control": "no-cache"}
        )

    @router.get("/api/art/original")
    def original(id: Annotated[Addressed, Query(min_length=1)]) -> FileResponse:
        record = catalog.get(id)
        if record is None:
            raise refused(404, "artwork-not-found")
        try:
            path = thumbnails.source_path(record)
        except (OSError, ValueError) as error:
            raise refused(404, "picture-file-missing") from error
        media_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        return FileResponse(path, media_type=media_type)

    return router
