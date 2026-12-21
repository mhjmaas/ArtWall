"""HTTP routes of the Curator's queue: how far it is, starting, pausing, and going
on, and curating one work again, first in line."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import asdict
from typing import Annotated, Any

from fastapi import APIRouter, Body, Depends, HTTPException
from fastapi.responses import StreamingResponse

from artwall.catalog.active_filters import ActiveFilters
from artwall.catalog.choices import chosen
from artwall.catalog.curation import NotArtError
from artwall.core.form_input import validated
from artwall.core.status_feed import EVENT_HEADERS, events
from artwall.curator.exceptions import (
    AlreadyCuratingError,
    NoArtworkError,
    NoModelError,
)
from artwall.curator.queue.runner import CuratorQueue
from artwall.curator.queue.schemas import CurateInput, SelectionInput
from artwall.wall.dependencies import active_filters

NO_MODEL = "Connect the Curator’s model first."


def create_queue_router(queue: CuratorQueue) -> APIRouter:
    """Build the routes of the Curator's queue."""
    router = APIRouter(prefix="/api/curator")

    @router.get("/queue")
    async def read_status() -> dict[str, Any]:
        """Tell how far the queue is, and what the Curator does now."""
        return await queue.current()

    @router.get("/queue/events")
    async def follow() -> StreamingResponse:
        """Tell every change of the status as it happens, from what it is now."""
        await queue.current()
        return StreamingResponse(
            events(*queue.subscribe()),
            media_type="text/event-stream",
            headers=EVENT_HEADERS,
        )

    async def asking(action: Callable[[], Awaitable[dict[str, Any]]]) -> dict[str, Any]:
        try:
            return await action()
        except NoModelError as error:
            raise HTTPException(409, NO_MODEL) from error

    @router.post("/queue/start")
    async def start() -> dict[str, Any]:
        """Start the first run: curate all art that is not curated."""
        return await asking(queue.start_run)

    @router.post("/queue/more")
    async def more() -> dict[str, Any]:
        """Curate the art that is not curated and waits for nothing."""
        return await asking(queue.add_more)

    @router.post("/queue/pause")
    async def pause() -> dict[str, Any]:
        """Finish the works that are busy, and stop."""
        return await queue.pause()

    @router.post("/queue/continue")
    async def go_on() -> dict[str, Any]:
        """Go on from where it paused."""
        return await queue.go_on()

    @router.post("/queue/try-again")
    async def try_again() -> dict[str, Any]:
        """Try the model again now."""
        return await queue.try_again()

    @router.get("/queue/selection")
    def read_selection(
        filters: Annotated[ActiveFilters, Depends(active_filters)],
    ) -> dict[str, int]:
        """Tell how many works the search and filters choose, how many of them are
        art, and how many of those the user checked."""
        return asdict(queue.selection(filters))

    @router.post("/queue/selection")
    async def add_selection(
        payload: Annotated[Any, Body()],
        filters: Annotated[ActiveFilters, Depends(active_filters)],
    ) -> dict[str, Any]:
        """Queue the art that the search and filters choose now, with what the
        Curator is to look at, after the works to curate again."""
        asked = validated(SelectionInput, payload)
        choices = chosen(asked.parts, again=asked.again)
        return await asking(
            lambda: queue.add_selection(filters, choices, checked=asked.checked)
        )

    @router.get("/curating")
    def read_works() -> dict[str, Any]:
        """Tell how the Curator does with each work that it curates or did lately."""
        return queue.works()

    @router.get("/curating/events")
    async def follow_works() -> StreamingResponse:
        """Tell every change of how it does with each work."""
        return StreamingResponse(
            events(*queue.subscribe_works()),
            media_type="text/event-stream",
            headers=EVENT_HEADERS,
        )

    @router.post("/curating", status_code=202)
    async def again(payload: Annotated[Any, Body()]) -> dict[str, Any]:
        """Curate an artwork again, first in the queue."""
        asked = validated(CurateInput, payload)
        try:
            return await queue.again(asked.id)
        except NoArtworkError as error:
            raise HTTPException(404, "Artwork not found") from error
        except NotArtError as error:
            raise HTTPException(422, "Only art is curated.") from error
        except NoModelError as error:
            raise HTTPException(409, NO_MODEL) from error
        except AlreadyCuratingError as error:
            raise HTTPException(
                409, "The Curator is curating this work already."
            ) from error

    return router
