"""HTTP routes for the metadata sources, their settings and trying one out, and for
looking up an artwork: one source's results, and their pictures."""

from __future__ import annotations

import uuid
from dataclasses import replace
from typing import Annotated, Any

from fastapi import APIRouter, Body, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import Response
from pydantic import BaseModel

from artwall.catalog.store import Catalog
from artwall.core.form_input import validated
from artwall.lookup.considered import considered_by_source, remembered
from artwall.lookup.contact import UnreadableContactError
from artwall.lookup.courtesy import Courtesy
from artwall.lookup.exceptions import SourceBusyError, SourceError
from artwall.lookup.leaving import unless_left
from artwall.lookup.picture import UnusablePictureError, fetch_small_picture
from artwall.lookup.recent_results import RecentResults
from artwall.lookup.search import search
from artwall.lookup.settings import applied, blank, paced
from artwall.lookup.shown import (
    busy_problem,
    payload_of,
    public_source,
    report_of,
    shown_result,
    store_problems,
)
from artwall.lookup.source import BUILT_IN_IDS
from artwall.lookup.source_input import (
    BuiltInTestInput,
    ConsideredInput,
    ContactInput,
    LimitsInput,
    SearchInput,
    SourceInput,
    SourceTestInput,
)
from artwall.lookup.spent import told
from artwall.lookup.store import (
    SourceStore,
)
from artwall.lookup.wikiart.details import completed


class EnabledInput(BaseModel):
    """Whether a source is on."""

    enabled: bool


def create_source_router(store: SourceStore, courtesy: Courtesy) -> APIRouter:
    """Build the routes for the sources. Only the test contacts one."""
    router = APIRouter()

    @router.get("/api/lookup/contact")
    def get_contact() -> dict[str, Any]:
        """Return the user's contact address, or null."""
        try:
            return {"address": courtesy.contact.get()}
        except UnreadableContactError as error:
            raise HTTPException(500, str(error)) from error

    @router.put("/api/lookup/contact")
    def set_contact(payload: Annotated[Any, Body()]) -> dict[str, Any]:
        """Store the user's contact address, or remove it when it is empty."""
        address = validated(ContactInput, payload).address
        try:
            courtesy.contact.set(address)
        except OSError as error:
            raise HTTPException(
                500, "The contact address could not be stored."
            ) from error
        return {"address": address}

    @router.get("/api/sources")
    def list_sources() -> dict[str, Any]:
        """List the sources in the order in which they are searched."""
        with store_problems():
            return {"sources": [public_source(source) for source in store.list()]}

    @router.post("/api/sources", status_code=201)
    def add_source(payload: Annotated[Any, Body()]) -> dict[str, Any]:
        """Add a source at the end, switched on."""
        settings = validated(SourceInput, payload)
        source = applied(settings, blank(uuid.uuid4().hex, settings.name))
        with store_problems():
            store.add(source)
        return public_source(source)

    @router.put("/api/sources/{source_id}")
    def save_source(source_id: str, payload: Annotated[Any, Body()]) -> dict[str, Any]:
        """Replace the settings of a source. Of a built-in one, its limits."""
        with store_problems():
            if store.get(source_id).built_in:
                limits = validated(LimitsInput, payload)
                return public_source(
                    store.change(source_id, lambda stored: paced(limits, stored))
                )
        settings = validated(SourceInput, payload)
        with store_problems():
            return public_source(
                store.change(
                    source_id,
                    lambda stored: applied(
                        settings, replace(stored, name=settings.name)
                    ),
                )
            )

    @router.put("/api/sources/{source_id}/enabled")
    def switch_source(source_id: str, payload: EnabledInput) -> dict[str, Any]:
        """Turn a source on or off."""
        with store_problems():
            return public_source(store.set_enabled(source_id, payload.enabled))

    @router.delete("/api/sources/{source_id}", status_code=204)
    def remove_source(source_id: str) -> None:
        """Remove a source with its key."""
        with store_problems():
            store.remove(source_id)

    @router.post("/api/sources/test")
    async def test_source(
        request: Request, payload: Annotated[Any, Body()]
    ) -> dict[str, Any]:
        """Search with the given settings, and tell what came of it."""
        settings: SourceTestInput | BuiltInTestInput
        if isinstance(payload, dict) and payload.get("id") in BUILT_IN_IDS:
            settings = validated(BuiltInTestInput, payload)
            with store_problems():
                stored = await run_in_threadpool(store.get, settings.id)
            source = paced(settings, stored)
        else:
            settings = validated(SourceTestInput, payload)
            stored = blank("", "This source")
            if settings.id is not None:
                with store_problems():
                    stored = await run_in_threadpool(store.get, settings.id)
            source = applied(settings, stored)
        try:
            # A test always asks the source itself.
            found = await unless_left(
                request, search(source, settings.words, courtesy, fresh=True)
            )
        except SourceError as error:
            return {"problem": error.part, "message": told(error), "first": None}
        return {
            "problem": None,
            "message": report_of(source, settings.words, found),
            "first": shown_result(found[0]) if found else None,
        }

    return router


def create_lookup_router(
    store: SourceStore, recent: RecentResults, courtesy: Courtesy, catalog: Catalog
) -> APIRouter:
    """Build the routes that contact a source because a user looks something up."""
    router = APIRouter()

    @router.post("/api/lookup/considered")
    def look_at_considered(payload: Annotated[Any, Body()]) -> dict[str, Any]:
        """Return the results that the Curator considered for an artwork, by
        source, to choose from as from a search."""
        asked = validated(ConsideredInput, payload)
        record = catalog.find(asked.id)
        if record is None:
            raise HTTPException(404, "Artwork not found")
        with store_problems():
            considered = considered_by_source(record.curator_candidates, store)
        return {
            "sources": [
                {
                    "id": source.id,
                    "name": source.name,
                    "results": list(map(payload_of, references, results)),
                }
                for source, references, results in remembered(considered, recent)
            ]
        }

    @router.post("/api/sources/{source_id}/search")
    async def search_source(
        request: Request, source_id: str, payload: Annotated[Any, Body()]
    ) -> dict[str, Any]:
        """Search one source, so that a slow one does not hold up the others."""
        asked = validated(SearchInput, payload)
        with store_problems():
            source = await run_in_threadpool(store.get, source_id)
        if not source.enabled:
            raise HTTPException(409, "This source is switched off.")
        try:
            results = await unless_left(
                request, search(source, asked.words, courtesy, fresh=asked.fresh)
            )
        except SourceBusyError as error:
            raise busy_problem(error) from error
        except SourceError as error:
            raise HTTPException(502, str(error)) from error
        references = recent.remember(source, results)
        return {"results": list(map(payload_of, references, results))}

    @router.post("/api/lookup/results/{reference}/details")
    async def complete_result(request: Request, reference: str) -> dict[str, Any]:
        """Return a result with the details that its search did not ask for."""
        with store_problems():
            try:
                found = await unless_left(
                    request, completed(reference, store, recent, courtesy)
                )
            except SourceBusyError as error:
                raise busy_problem(error) from error
            except SourceError as error:
                raise HTTPException(502, str(error)) from error
        if found is None:
            raise HTTPException(404, "There is no such result. Search again.")
        return payload_of(reference, found.result)

    @router.get("/api/lookup/pictures/{reference}")
    async def found_picture(request: Request, reference: str) -> Response:
        """Return a small picture of a result to recognize it by."""
        found = recent.get(reference)
        if found is None or found.result.picture is None:
            raise HTTPException(404, "There is no such picture.")
        try:
            content = await unless_left(
                request,
                fetch_small_picture(found.source, found.result.picture, courtesy),
            )
        except SourceBusyError as error:
            raise busy_problem(error) from error
        except (SourceError, UnusablePictureError) as error:
            raise HTTPException(502, str(error)) from error
        return Response(
            content,
            media_type="image/webp",
            headers={"Cache-Control": "private, max-age=3600"},
        )

    return router
