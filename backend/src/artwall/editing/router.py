"""The HTTP routes of the edit form: saving what a user changed about an artwork, and
the artists to choose from while typing one."""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated, Any

from fastapi import APIRouter, Body, HTTPException, Query

from artwall.artworks.record import ArtworkRecord
from artwall.catalog.edit import MAX_LENGTHS
from artwall.catalog.store import Catalog
from artwall.core.addresses import Addressed
from artwall.editing.details import checked_details
from artwall.lookup.recent_results import RecentResults


def create_edit_router(
    catalog: Catalog,
    serialize: Callable[[ArtworkRecord], dict[str, Any]],
    on_saved: Callable[[], None],
    recent: RecentResults,
) -> APIRouter:
    """Build the routes of the edit form, with the app's artwork serializer."""
    router = APIRouter()

    @router.get("/api/artists/like")
    def artists_like(
        q: Annotated[str, Query(max_length=MAX_LENGTHS["artist"])],
    ) -> dict[str, list[str]]:
        """List the artists whose names are like what was typed, but without its
        words, the most alike first."""
        return {"artists": catalog.artists_like(q)}

    @router.patch("/api/art/{artwork_id:path}")
    def save_details(
        artwork_id: Addressed, payload: Annotated[dict[str, Any], Body()]
    ) -> dict[str, Any]:
        """Save the given details, also by an Artwork ID from before its
        file changed."""
        stored = catalog.find(artwork_id)
        if stored is None:
            raise HTTPException(status_code=404, detail="Artwork not found")
        edit = checked_details(catalog, recent, payload, stored=stored)
        if not edit.changes:
            raise HTTPException(status_code=422, detail="There is nothing to save")
        record = catalog.save_edit(stored.id, edit)
        if record is None:
            raise HTTPException(status_code=404, detail="Artwork not found")
        on_saved()
        return serialize(record)

    return router
