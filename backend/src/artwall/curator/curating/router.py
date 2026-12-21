"""HTTP routes that have the Curator curate one artwork now, and follow it."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Body, HTTPException
from fastapi.responses import StreamingResponse

from artwall.catalog.curation import NotArtError
from artwall.core.form_input import validated
from artwall.core.status_feed import EVENT_HEADERS, events
from artwall.curator.curating.background import (
    AlreadyCuratingError,
    Curating,
    NoArtworkError,
)
from artwall.curator.curating.schemas import CurateInput
from artwall.curator.exceptions import NoModelError


def create_curating_router(curating: Curating) -> APIRouter:
    """Build the routes that curate one artwork now."""
    router = APIRouter(prefix="/api/curator/curating")

    @router.get("")
    def read_status() -> dict[str, Any]:
        """Tell how the Curator does with each work that it curates or did."""
        return curating.status()

    @router.get("/events")
    async def follow() -> StreamingResponse:
        """Tell every change of the status as it happens."""
        return StreamingResponse(
            events(*curating.subscribe()),
            media_type="text/event-stream",
            headers=EVENT_HEADERS,
        )

    @router.post("", status_code=202)
    async def start(payload: Annotated[Any, Body()]) -> dict[str, Any]:
        """Start curating an artwork in the background."""
        asked = validated(CurateInput, payload)
        try:
            return await curating.start(asked.id)
        except NoArtworkError as error:
            raise HTTPException(404, "Artwork not found") from error
        except NotArtError as error:
            raise HTTPException(422, "Only art is curated.") from error
        except NoModelError as error:
            raise HTTPException(409, "Connect the Curator’s model first.") from error
        except AlreadyCuratingError as error:
            raise HTTPException(
                409, "The Curator is curating this work already."
            ) from error

    return router
