"""HTTP route for starting over."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Body

from artwall.catalog.emptying import CatalogNotEmptiedError
from artwall.core.codes import refused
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
            raise refused(500, "catalog-not-copied") from error
        except NotEverythingRemovedError as error:
            raise refused(500, "not-everything-removed") from error

    return router
