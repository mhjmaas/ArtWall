"""HTTP routes for the metadata sources, their settings and trying one out, and for
looking up an artwork: one source's results, and their pictures."""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict, fields, replace
from typing import Annotated, Any

from fastapi import APIRouter, Body, HTTPException
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import Response
from pydantic import BaseModel

from artwall.core.form_input import refused_field, validated
from artwall.lookup.client import SourceError
from artwall.lookup.picture import UnusablePictureError, fetch_small_picture
from artwall.lookup.recent_results import RecentResults
from artwall.lookup.search import SourceResult, search
from artwall.lookup.source import FieldMapping, Source
from artwall.lookup.source_input import (
    SearchInput,
    SourceInput,
    SourceTestInput,
    TriedSourceInput,
)
from artwall.lookup.store import (
    DuplicateSourceNameError,
    SourceNotFoundError,
    SourceStore,
    UnreadableSourcesError,
)


class EnabledInput(BaseModel):
    """Whether a source is on."""

    enabled: bool


def _applied(settings: TriedSourceInput, source: Source) -> Source:
    """Return the source with the settings. Its key stays with its server."""
    changed = replace(
        source,
        search_address=settings.search_address,
        results_path=settings.results_path,
        details_address=settings.details_address,
        fields=FieldMapping(**settings.fields.model_dump()),
    )
    if "key" in settings.model_fields_set:
        return replace(changed, key=settings.key)
    if source.key and not changed.servers() <= source.servers():
        raise refused_field(
            "key",
            "The address goes to another server now. Enter the key again, or remove it.",
        )
    return changed


def _public(source: Source) -> dict[str, Any]:
    """Return a source without its key."""
    shown = asdict(source)
    del shown["key"]
    return {**shown, "has_key": source.key is not None}


def _report(source: Source, words: str, found: list[SourceResult]) -> str:
    """Tell the first result, and which details no result had."""
    if not found:
        return f"It answers, but found nothing for “{words}”. Try other words."
    first = found[0]
    facts = [first.title or "Untitled", first.artist, first.year and str(first.year)]
    report = f"It works. First result: {', '.join(filter(None, facts))}."
    empty = [
        one.name
        for one in fields(FieldMapping)
        if getattr(source.fields, one.name)
        and not any(getattr(result, one.name) for result in found)
    ]
    return f"{report} No result has this: {', '.join(empty)}." if empty else report


@contextmanager
def store_problems() -> Iterator[None]:
    """Tell what went wrong with the stored sources."""
    try:
        yield
    except SourceNotFoundError as error:
        raise HTTPException(404, "This source was removed.") from error
    except DuplicateSourceNameError as error:
        raise refused_field("name", "Another source has this name.") from error
    except UnreadableSourcesError as error:
        raise HTTPException(500, str(error)) from error
    except OSError as error:
        raise HTTPException(500, "The sources could not be stored.") from error


def create_source_router(store: SourceStore) -> APIRouter:
    """Build the routes for the sources. Only the test contacts one."""
    router = APIRouter()

    @router.get("/api/sources")
    def list_sources() -> dict[str, Any]:
        """List the sources in the order in which they are searched."""
        with store_problems():
            return {"sources": [_public(source) for source in store.list()]}

    @router.post("/api/sources", status_code=201)
    def add_source(payload: Annotated[Any, Body()]) -> dict[str, Any]:
        """Add a source at the end, switched on."""
        settings = validated(SourceInput, payload)
        source = _applied(settings, _blank(uuid.uuid4().hex, settings.name))
        with store_problems():
            store.add(source)
        return _public(source)

    @router.put("/api/sources/{source_id}")
    def save_source(source_id: str, payload: Annotated[Any, Body()]) -> dict[str, Any]:
        """Replace the settings of a source."""
        settings = validated(SourceInput, payload)
        with store_problems():
            return _public(
                store.change(
                    source_id,
                    lambda stored: _applied(
                        settings, replace(stored, name=settings.name)
                    ),
                )
            )

    @router.put("/api/sources/{source_id}/enabled")
    def switch_source(source_id: str, payload: EnabledInput) -> dict[str, Any]:
        """Turn a source on or off."""
        with store_problems():
            return _public(store.set_enabled(source_id, payload.enabled))

    @router.delete("/api/sources/{source_id}", status_code=204)
    def remove_source(source_id: str) -> None:
        """Remove a source with its key."""
        with store_problems():
            store.remove(source_id)

    @router.post("/api/sources/test")
    async def test_source(payload: Annotated[Any, Body()]) -> dict[str, Any]:
        """Search with the given settings, and tell what came of it."""
        settings = validated(SourceTestInput, payload)
        stored = _blank("", "")
        if settings.id is not None:
            with store_problems():
                stored = await run_in_threadpool(store.get, settings.id)
        source = _applied(settings, stored)
        try:
            found = await search(source, settings.words)
        except SourceError as error:
            return {"problem": error.part, "message": str(error), "first": None}
        return {
            "problem": None,
            "message": _report(source, settings.words, found),
            "first": asdict(found[0]) if found else None,
        }

    return router


def _blank(source_id: str, name: str) -> Source:
    """Return a source that is still to be set up."""
    return Source(
        id=source_id,
        name=name,
        enabled=True,
        search_address="",
        results_path="",
        details_address="",
        fields=FieldMapping(title=""),
    )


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
