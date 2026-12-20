"""HTTP routes for persisted artwork favorite attributes."""

from collections.abc import Callable
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from artwall.artworks.record import ArtworkRecord
from artwall.catalog.store import Catalog


class FavoriteInput(BaseModel):
    """Validated favorite toggle payload."""

    favorite: bool


def create_favorite_router(
    catalog: Catalog,
    serialize: Callable[[ArtworkRecord], dict[str, Any]],
) -> APIRouter:
    """Build favorite routes using the application's artwork serializer."""
    router = APIRouter()

    @router.put("/api/art/{artwork_id:path}/favorite")
    def set_favorite(artwork_id: str, payload: FavoriteInput) -> dict[str, Any]:
        record = catalog.set_favorite(artwork_id, payload.favorite)
        if record is None:
            raise HTTPException(status_code=404, detail="Artwork not found")
        return serialize(record)

    return router
