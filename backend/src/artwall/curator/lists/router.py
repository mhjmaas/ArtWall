"""HTTP routes that ask the Curator to propose the lists, follow it, and stop it."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from artwall.core.status_feed import EVENT_HEADERS, events
from artwall.curator.exceptions import NoModelError
from artwall.curator.lists.proposing import AlreadyProposingError, ListProposing


def create_proposing_router(proposing: ListProposing) -> APIRouter:
    """Build the routes of the Curator's proposal of the lists. What it proposes
    waits under /api/lists."""
    router = APIRouter(prefix="/api/curator/lists")

    @router.get("")
    def read_status() -> dict[str, Any]:
        """Tell how far the proposal is, and how the last one ended."""
        return proposing.status()

    @router.get("/events")
    async def follow() -> StreamingResponse:
        """Tell every change of the status as it happens."""
        return StreamingResponse(
            events(*proposing.subscribe()),
            media_type="text/event-stream",
            headers=EVENT_HEADERS,
        )

    @router.post("", status_code=202)
    async def start() -> dict[str, Any]:
        """Start proposing the lists in the background."""
        try:
            return await proposing.start()
        except NoModelError as error:
            raise HTTPException(409, "Connect the Curator’s model first.") from error
        except AlreadyProposingError as error:
            raise HTTPException(
                409, "The Curator is suggesting lists already."
            ) from error

    @router.post("/stop")
    async def stop() -> dict[str, Any]:
        """Stop proposing. The lists stay as they are."""
        return await proposing.stop()

    return router
