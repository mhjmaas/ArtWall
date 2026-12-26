"""HTTP route for permanent artwork deletion."""

from __future__ import annotations

from collections.abc import Callable

from fastapi import APIRouter, HTTPException

from artwall.core.addresses import Addressed
from artwall.deleting.schemas import DeleteInput
from artwall.deleting.service import (
    ArtworkChangedError,
    ArtworkDeleter,
    ArtworkNotFoundError,
    DeleteExpectation,
    DeletionRecoveryError,
)


def create_deleting_router(
    deleter: ArtworkDeleter, on_deleted: Callable[[], None]
) -> APIRouter:
    """Build the route that deletes one confirmed artwork."""
    router = APIRouter()

    @router.delete("/api/art/{artwork_id:path}", status_code=204)
    def delete_artwork(artwork_id: Addressed, payload: DeleteInput) -> None:
        try:
            deleter.delete(
                artwork_id,
                DeleteExpectation(payload.sha256, tuple(payload.places)),
            )
        except ArtworkNotFoundError as error:
            raise HTTPException(404, "Artwork not found") from error
        except (ArtworkChangedError, DeletionRecoveryError) as error:
            raise HTTPException(
                409,
                "The artwork or its files changed, so nothing was deleted. Try again.",
            ) from error
        except OSError as error:
            raise HTTPException(
                409,
                "Artwall could not delete the artwork because its files could not be changed.",
            ) from error
        finally:
            on_deleted()

    return router
