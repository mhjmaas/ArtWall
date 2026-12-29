"""HTTP routes for the wall and an artwork's page: pages of the Active result set,
what can filter it, an artwork's place in it, random work, and Favorites."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import asdict
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from artwall.artworks.record import ArtworkRecord
from artwall.catalog.exceptions import AfterNotOnWallError
from artwall.catalog.filters.active import ActiveFilters
from artwall.catalog.filters.collections import InvalidCollectionFilter
from artwall.catalog.store import Catalog
from artwall.catalog.wall.grouping import Grouping
from artwall.core.addresses import Addressed
from artwall.core.codes import refused
from artwall.languages.asked import AskedLanguage
from artwall.wall.dependencies import active_filters
from artwall.wall.pages import (
    options_payload,
    page_payload,
    random_payload,
    titles_payload,
)

DEFAULT_PAGE_SIZE = 48
MAX_PAGE_SIZE = 100


class FavoriteInput(BaseModel):
    """Validated favorite toggle payload."""

    favorite: bool


def create_wall_router(
    catalog: Catalog, public_detail: Callable[[ArtworkRecord], dict[str, Any]]
) -> APIRouter:
    """Build the routes of the wall. Public_detail tells everything about an artwork. An
    artwork's details come last, because their address takes any path under /api/art/,
    so include this router after the others that read one."""
    router = APIRouter()

    @router.put("/api/art/{artwork_id:path}/favorite")
    def set_favorite(artwork_id: Addressed, payload: FavoriteInput) -> dict[str, Any]:
        record = catalog.set_favorite(artwork_id, payload.favorite)
        if record is None:
            raise refused(404, "artwork-not-found")
        return public_detail(record)

    @router.get("/api/art")
    def list_artwork(
        limit: int = Query(DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE),
        offset: int | None = Query(None, ge=0),
        after: Addressed | None = None,
        filters: ActiveFilters = Depends(active_filters),
        group: Grouping = "folder",
    ) -> dict[str, Any]:
        if offset is not None and after is not None:
            raise refused(422, "not-accepted")
        try:
            page = catalog.snapshot_page(limit, offset, filters, after, group)
        except InvalidCollectionFilter as error:
            raise refused(422, "collections-not-accepted") from error
        except AfterNotOnWallError as error:
            raise refused(422, "after-not-accepted") from error
        return page_payload(page)

    @router.get("/api/art/titles")
    def titles(
        limit: int = Query(DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE),
        filters: ActiveFilters = Depends(active_filters),
    ) -> dict[str, Any]:
        """List the works with the words of `title` in a title, first those that show
        them."""
        try:
            return titles_payload(catalog.titles.find(limit, filters))
        except InvalidCollectionFilter as error:
            raise refused(422, "collections-not-accepted") from error

    @router.get("/api/art/options")
    def filter_options() -> JSONResponse:
        """List everything that can filter the wall, counted over the catalog."""
        # As for the sections, there may be thousands.
        return JSONResponse(options_payload(catalog.filter_options()))

    @router.get("/api/art/position")
    def artwork_position(
        id: Annotated[Addressed, Query(min_length=1)],
        filters: ActiveFilters = Depends(active_filters),
        group: Grouping = "folder",
        section: str | None = None,
    ) -> dict[str, Any]:
        """Find where an artwork hangs on the wall; null when it does not match."""
        try:
            return asdict(catalog.place_of(id, filters, group, section))
        except InvalidCollectionFilter as error:
            raise refused(422, "collections-not-accepted") from error

    @router.get("/api/art/random")
    def random_artwork(
        leave_out: Addressed | None = None,
        filters: ActiveFilters = Depends(active_filters),
        group: Grouping = "folder",
    ) -> dict[str, Any] | None:
        """Choose any artwork of the Active result set; null when it is empty."""
        try:
            return random_payload(catalog.choose_random(filters, leave_out, group))
        except InvalidCollectionFilter as error:
            raise refused(422, "collections-not-accepted") from error

    @router.get("/api/art/sections")
    def artwork_sections(
        filters: ActiveFilters = Depends(active_filters),
        group: Grouping = "folder",
    ) -> JSONResponse:
        """List the sections of the wall in their order."""
        try:
            sections = catalog.sections(filters, group)
        except InvalidCollectionFilter as error:
            raise refused(422, "collections-not-accepted") from error
        # Skips FastAPI's encoder, which is slow for thousands of sections.
        return JSONResponse(asdict(sections))

    @router.get("/api/art/{artwork_id:path}")
    def artwork_detail(
        artwork_id: Addressed, language: AskedLanguage | None = None
    ) -> dict[str, Any]:
        """Return everything about an artwork. With a language, its texts and its artist
        are as they show in that, for a form that was begun in it."""
        record = catalog.get(artwork_id, language)
        if record is None:
            raise refused(404, "artwork-not-found")
        return public_detail(record)

    return router
