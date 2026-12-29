"""HTTP routes for translations: what is lacking, ordering it, and following that."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Body, HTTPException
from fastapi.responses import StreamingResponse

from artwall.core.form_input import validated
from artwall.core.status_feed import EVENT_HEADERS, events
from artwall.curator.translating.runner import TranslationOrders
from artwall.curator.translating.schemas import OrderInput
from artwall.lookup.sources.store import UnreadableSourcesError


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
        """Fetch the titles and artists in a language that the sources have, for all
        works that lack something in it."""
        language = validated(OrderInput, payload).language
        try:
            return await orders.order(language)
        except UnreadableSourcesError as error:
            raise HTTPException(500, error.reason) from error

    @router.delete("")
    async def stop() -> dict[str, Any]:
        """Stop every order. What was found stays."""
        return await orders.stop()

    return router
