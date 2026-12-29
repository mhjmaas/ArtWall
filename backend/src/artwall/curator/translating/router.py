"""HTTP routes for translations: what is lacking, ordering it, and following that."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Body, Depends, HTTPException
from fastapi.responses import StreamingResponse

from artwall.catalog.filters.active import ActiveFilters
from artwall.catalog.translating.by_curator import NotTranslatedError
from artwall.core.codes import refused
from artwall.core.form_input import validated
from artwall.core.status_feed import EVENT_HEADERS, events
from artwall.curator.exceptions import NoArtworkError, NoModelError
from artwall.curator.translating.runner import TranslationOrders
from artwall.curator.translating.schemas import (
    AgainInput,
    EverythingInput,
    OrderInput,
    WorkInput,
)
from artwall.lookup.sources.store import UnreadableSourcesError
from artwall.wall.dependencies import active_filters


def create_translating_router(orders: TranslationOrders) -> APIRouter:
    """Build the routes of the orders for translations."""
    router = APIRouter(prefix="/api/translations", tags=["translations"])

    @router.get("")
    async def read() -> dict[str, Any]:
        """Tell how many works lack something in the language of Artwall, and how far
        the orders are."""
        return await orders.current()

    @router.get("/events")
    async def follow() -> StreamingResponse:
        """Tell every change of that as it happens, from what it is now."""
        return StreamingResponse(
            events(*await orders.subscribe()),
            media_type="text/event-stream",
            headers=EVENT_HEADERS,
        )

    @router.post("", status_code=202)
    async def order(payload: Annotated[Any, Body()]) -> dict[str, Any]:
        """Order all that lacks something in a language: from the sources, and from the
        Curator when it has a model, also again what that translated before."""
        asked = validated(EverythingInput, payload)
        try:
            return await orders.order(asked.language, again=asked.again)
        except NoModelError as error:
            raise refused(409, "no-model") from error
        except UnreadableSourcesError as error:
            raise HTTPException(500, error.reason) from error

    @router.get("/selection")
    async def read_selection(
        filters: Annotated[ActiveFilters, Depends(active_filters)],
    ) -> dict[str, Any]:
        """Tell how many of the works that the search and filters choose lack something
        in the language of Artwall. That is none for who never switched."""
        return await orders.selection(filters)

    @router.post("/selection", status_code=202)
    async def order_selection(
        payload: Annotated[Any, Body()],
        filters: Annotated[ActiveFilters, Depends(active_filters)],
    ) -> dict[str, int]:
        """Have the Curator translate the works that the search and filters choose now,
        and tell how many of them lack something."""
        language = validated(OrderInput, payload).language
        try:
            return await orders.order_selection(language, filters)
        except NoModelError as error:
            raise refused(409, "no-model") from error
        except UnreadableSourcesError as error:
            raise HTTPException(500, error.reason) from error

    @router.post("/again", status_code=202)
    async def order_again(payload: Annotated[Any, Body()]) -> dict[str, int]:
        """Have the Curator translate once more what did not work, and tell how many
        works or names that are."""
        asked = validated(AgainInput, payload)
        try:
            return await orders.order_again(asked.language, asked.what, asked.source)
        except NoModelError as error:
            raise refused(409, "no-model") from error
        except UnreadableSourcesError as error:
            raise HTTPException(500, error.reason) from error

    @router.post("/work", status_code=202)
    async def order_work(payload: Annotated[Any, Body()]) -> dict[str, bool]:
        """Have the Curator translate one work, first in its queue, and tell whether it
        waits for that now."""
        asked = validated(WorkInput, payload)
        try:
            return {"waits": await orders.order_work(asked.id, asked.language)}
        except NoArtworkError as error:
            raise refused(404, "artwork-not-found") from error
        except NotTranslatedError as error:
            raise refused(422, "only-curated-translated") from error
        except NoModelError as error:
            raise refused(409, "no-model") from error
        except UnreadableSourcesError as error:
            raise HTTPException(500, error.reason) from error

    @router.delete("")
    async def stop() -> dict[str, Any]:
        """Stop every order, and all that waits for a translation. What was found
        stays."""
        return await orders.stop()

    return router
