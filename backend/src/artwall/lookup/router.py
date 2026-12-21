"""HTTP routes for the metadata sources, their settings and trying one out, and for
looking up an artwork: one source's results, and their pictures."""

from __future__ import annotations

import math
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict, fields, replace
from typing import Annotated, Any

from fastapi import APIRouter, Body, HTTPException
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import Response
from pydantic import BaseModel

from artwall.catalog.store import Catalog
from artwall.core.form_input import refused_field, validated
from artwall.lookup.client import SourceBusyError, SourceError
from artwall.lookup.considered import considered_by_source, remembered
from artwall.lookup.contact import UnreadableContactError
from artwall.lookup.courtesy import Courtesy
from artwall.lookup.etiquette import (
    etiquette_of,
    is_known,
    limits_of,
    receives_contact,
)
from artwall.lookup.picture import UnusablePictureError, fetch_small_picture
from artwall.lookup.recent_results import RecentResults
from artwall.lookup.search import SourceResult, search
from artwall.lookup.settings import applied, blank, paced
from artwall.lookup.source import WIKIDATA_ID, FieldMapping, Source
from artwall.lookup.source_input import (
    BuiltInTestInput,
    ConsideredInput,
    ContactInput,
    LimitsInput,
    SearchInput,
    SourceInput,
    SourceTestInput,
)
from artwall.lookup.store import (
    BuiltInSourceError,
    DuplicateSourceNameError,
    SourceNotFoundError,
    SourceStore,
    UnreadableSourcesError,
)


class EnabledInput(BaseModel):
    """Whether a source is on."""

    enabled: bool


def _public(source: Source) -> dict[str, Any]:
    """Return a source without its key, with what it allows and what it receives."""
    shown = asdict(source)
    del shown["key"]
    del shown["limits"]
    etiquette = etiquette_of(source.id)
    return {
        **shown,
        "built_in": source.built_in,
        "has_key": source.key is not None,
        **asdict(limits_of(source)),
        "default_per_minute": etiquette.limits.per_minute,
        "default_at_once": etiquette.limits.at_once,
        "limits_note": etiquette.allows,
        "known": is_known(source.id),
        "receives_contact": receives_contact(source),
    }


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
    except BuiltInSourceError as error:
        raise HTTPException(409, "Wikidata is built in, so it stays.") from error
    except DuplicateSourceNameError as error:
        raise refused_field("name", "Another source has this name.") from error
    except UnreadableSourcesError as error:
        raise HTTPException(500, str(error)) from error
    except OSError as error:
        raise HTTPException(500, "The sources could not be stored.") from error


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
            return {"sources": [_public(source) for source in store.list()]}

    @router.post("/api/sources", status_code=201)
    def add_source(payload: Annotated[Any, Body()]) -> dict[str, Any]:
        """Add a source at the end, switched on."""
        settings = validated(SourceInput, payload)
        source = applied(settings, blank(uuid.uuid4().hex, settings.name))
        with store_problems():
            store.add(source)
        return _public(source)

    @router.put("/api/sources/{source_id}")
    def save_source(source_id: str, payload: Annotated[Any, Body()]) -> dict[str, Any]:
        """Replace the settings of a source. Of Wikidata, only its limits."""
        with store_problems():
            if store.get(source_id).built_in:
                limits = validated(LimitsInput, payload)
                return _public(
                    store.change(source_id, lambda stored: paced(limits, stored))
                )
        settings = validated(SourceInput, payload)
        with store_problems():
            return _public(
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
            return _public(store.set_enabled(source_id, payload.enabled))

    @router.delete("/api/sources/{source_id}", status_code=204)
    def remove_source(source_id: str) -> None:
        """Remove a source with its key."""
        with store_problems():
            store.remove(source_id)

    @router.post("/api/sources/test")
    async def test_source(payload: Annotated[Any, Body()]) -> dict[str, Any]:
        """Search with the given settings, and tell what came of it."""
        settings: SourceTestInput | BuiltInTestInput
        if isinstance(payload, dict) and payload.get("id") == WIKIDATA_ID:
            settings = validated(BuiltInTestInput, payload)
            with store_problems():
                stored = await run_in_threadpool(store.get, WIKIDATA_ID)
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
            found = await search(source, settings.words, courtesy, fresh=True)
        except SourceError as error:
            return {"problem": error.part, "message": str(error), "first": None}
        return {
            "problem": None,
            "message": _report(source, settings.words, found),
            "first": asdict(found[0]) if found else None,
        }

    return router


def _payload(reference: str, result: SourceResult) -> dict[str, Any]:
    """Return a result with Artwall's own address in place of the picture's."""
    shown = asdict(result)
    picture = shown.pop("picture")
    return {
        "reference": reference,
        **shown,
        "picture_url": picture and f"/api/lookup/pictures/{reference}",
    }


def _busy(error: SourceBusyError) -> HTTPException:
    """Tell the user how long the source asked to wait."""
    return HTTPException(
        503, str(error), headers={"Retry-After": str(math.ceil(error.seconds))}
    )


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
                    "results": list(map(_payload, references, results)),
                }
                for source, references, results in remembered(considered, recent)
            ]
        }

    @router.post("/api/sources/{source_id}/search")
    async def search_source(
        source_id: str, payload: Annotated[Any, Body()]
    ) -> dict[str, Any]:
        """Search one source, so that a slow one does not hold up the others."""
        asked = validated(SearchInput, payload)
        with store_problems():
            source = await run_in_threadpool(store.get, source_id)
        if not source.enabled:
            raise HTTPException(409, "This source is switched off.")
        try:
            results = await search(source, asked.words, courtesy, fresh=asked.fresh)
        except SourceBusyError as error:
            raise _busy(error) from error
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
            content = await fetch_small_picture(
                found.source, found.result.picture, courtesy
            )
        except SourceBusyError as error:
            raise _busy(error) from error
        except (SourceError, UnusablePictureError) as error:
            raise HTTPException(502, str(error)) from error
        return Response(
            content,
            media_type="image/webp",
            headers={"Cache-Control": "private, max-age=3600"},
        )

    return router
