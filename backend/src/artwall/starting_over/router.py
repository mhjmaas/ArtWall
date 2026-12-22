"""HTTP route for starting over."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Body, HTTPException

from artwall.catalog.emptying import CatalogNotEmptiedError
from artwall.core.form_input import validated
from artwall.starting_over.schemas import StartOverInput
from artwall.starting_over.starting_over import NotEverythingRemovedError, StartingOver


def create_starting_over_router(starting_over: StartingOver) -> APIRouter:
    """Build the route that empties the catalog."""
    router = APIRouter()

    @router.post("/api/start-over", status_code=204)
    async def start_over(payload: Annotated[Any, Body()]) -> None:
        """Empty the catalog and scan the art again, without waiting for the scan."""
        settings_too = validated(StartOverInput, payload).settings_too
        try:
            await starting_over.start_over(settings_too=settings_too)
        except CatalogNotEmptiedError as error:
            raise HTTPException(
                500,
                "Artwall could not save a copy of your catalog, so it did not start"
                " over. Your catalog, settings and keys are as they were. The disk"
                " may be full.",
            ) from error
        except NotEverythingRemovedError as error:
            raise HTTPException(
                500,
                "Your catalog is empty now, but Artwall could not remove everything"
                " else. Try again.",
            ) from error

    return router
