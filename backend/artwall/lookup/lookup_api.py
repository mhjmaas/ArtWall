"""HTTP routes for looking up an artwork: one source's results, and their pictures."""

from __future__ import annotations

import asyncio
from dataclasses import asdict
from typing import Annotated, Any

from fastapi import APIRouter, Body, HTTPException
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import Response

from artwall.form_input import validated
from artwall.lookup.api import store_problems
from artwall.lookup.client import SourceError
from artwall.lookup.picture import UnusablePictureError, fetch_small_picture
from artwall.lookup.recent_results import RecentResults
from artwall.lookup.search import SourceResult, search
from artwall.lookup.source_input import SearchInput
from artwall.lookup.store import SourceStore

PICTURES_AT_ONCE = 4


def _payload(reference: str, result: SourceResult) -> dict[str, Any]:
    """Return a result with Artwall's own address in place of the picture's."""
    shown = asdict(result)
    picture = shown.pop("picture")
    return {
        "reference": reference,
        **shown,
        "picture_url": picture and f"/api/lookup/pictures/{reference}",
    }


def create_lookup_router(store: SourceStore, recent: RecentResults) -> APIRouter:
    """Build the routes that contact a source because a user looks something up."""
    router = APIRouter()
    turns = asyncio.Semaphore(PICTURES_AT_ONCE)

    @router.post("/api/sources/{source_id}/search")
    async def search_source(
        source_id: str, payload: Annotated[Any, Body()]
    ) -> dict[str, Any]:
        """Search one source, so that a slow one does not hold up the others."""
        words = validated(SearchInput, payload).words
        with store_problems():
            source = await run_in_threadpool(store.get, source_id)
        if not source.enabled:
            raise HTTPException(409, "This source is switched off.")
        try:
            results = await search(source, words)
        except SourceError as error:
            raise HTTPException(502, str(error)) from error
        references = recent.remember(source, results)
        return {"results": list(map(_payload, references, results))}

    @router.get("/api/lookup/pictures/{reference}")
    async def found_picture(reference: str) -> Response:
        """Return a small picture of a result to recognize it by."""
        found = recent.get(reference)
        if found is None or found.result.picture is None:
            raise HTTPException(404, "There is no such picture.")
        try:
            async with turns:
                content = await fetch_small_picture(found.source, found.result.picture)
        except (SourceError, UnusablePictureError) as error:
            raise HTTPException(502, str(error)) from error
        return Response(
            content,
            media_type="image/webp",
            headers={"Cache-Control": "private, max-age=3600"},
        )

    return router
