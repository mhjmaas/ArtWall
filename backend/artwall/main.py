from __future__ import annotations

import asyncio
import json
import mimetypes
from collections.abc import Sequence
from contextlib import asynccontextmanager
from pathlib import Path, PurePosixPath
from typing import Annotated, Any
from urllib.parse import urlencode

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

from artwall.catalog import Catalog, CollectionIdentity
from artwall.collection_filters import InvalidCollectionFilter, parse_collection_filters
from artwall.config import Settings
from artwall.favorite_api import create_favorite_router
from artwall.saved_searches import (
    DuplicateSavedSearchError,
    SavedSearch,
    SavedSearchNotFoundError,
)
from artwall.scan_lifecycle import ScanManager
from artwall.scanner import ArtworkRecord
from artwall.thumbnails import ArtworkSourceNotFoundError, ThumbnailStore

STATIC_DIR = Path(__file__).parent / "static"
DEFAULT_PAGE_SIZE = 48
MAX_PAGE_SIZE = 100


class SavedSearchInput(BaseModel):
    """Validated public representation of a saved-search predicate."""

    name: str = Field(min_length=1)
    query: str = ""
    folders: list[str] = Field(default_factory=list)
    collections: list[str] = Field(default_factory=list)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        """Normalize and validate the public saved-search name."""
        name = value.strip()
        if not name:
            raise ValueError("Saved search name must not be empty")
        return name

    @field_validator("collections")
    @classmethod
    def validate_collections(cls, values: list[str]) -> list[str]:
        """Validate source-qualified sidecar collection references."""
        try:
            parse_collection_filters(values, frozenset({"sidecar"}))
        except InvalidCollectionFilter as error:
            raise ValueError(str(error)) from error
        return values


def saved_search_record(search: SavedSearchInput) -> SavedSearch:
    """Convert validated input to the saved-search storage record."""
    return SavedSearch(
        name=search.name,
        query=search.query,
        folders=search.folders,
        collections=search.collections,
    )


def public_artwork(record: ArtworkRecord) -> dict[str, Any]:
    """Serialize a catalog record with public file metadata and media URLs."""
    artwork = record.as_dict()
    path = PurePosixPath(record.relative_path)
    artwork["filename"] = path.name
    artwork["folder"] = (
        "" if path.parent == PurePosixPath(".") else path.parent.as_posix()
    )
    artwork["thumbnail_url"] = "/api/art/thumbnail?" + urlencode({"id": record.id})
    artwork["original_url"] = "/api/art/original?" + urlencode({"id": record.id})
    return artwork


def page_payload(
    records: Sequence[ArtworkRecord],
    total: int,
    limit: int,
    offset: int,
    folders: Sequence[str] = (),
    collections: Sequence[CollectionIdentity] = (),
) -> dict[str, Any]:
    next_offset = offset + len(records) if offset + len(records) < total else None
    return {
        "items": [public_artwork(record) for record in records],
        "total": total,
        "limit": limit,
        "offset": offset,
        "next_offset": next_offset,
        "has_more": next_offset is not None,
        "folders": list(folders),
        "collections": list(collections),
    }


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create the standalone Artwall application."""
    settings = settings or Settings.from_env()
    catalog = Catalog(settings.data_dir)
    thumbnails = ThumbnailStore(settings.art_root, settings.data_dir)
    scan_manager = ScanManager(settings, catalog)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        scan_manager.start()
        try:
            yield
        finally:
            scan_manager.close()

    app = FastAPI(title="Artwall", lifespan=lifespan)
    app.state.settings = settings
    app.state.catalog = catalog
    app.state.scan_manager = scan_manager
    app.include_router(create_favorite_router(catalog, public_artwork))

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/api/saved-searches")
    def list_saved_searches() -> dict[str, list[SavedSearch]]:
        """List all saved-search predicates."""
        return {"items": catalog.saved_searches.list()}

    @app.post("/api/saved-searches", status_code=201)
    def create_saved_search(search: SavedSearchInput) -> SavedSearch:
        """Create a named saved-search predicate."""
        try:
            return catalog.saved_searches.create(saved_search_record(search))
        except DuplicateSavedSearchError as error:
            raise HTTPException(
                status_code=409, detail="Saved search already exists"
            ) from error

    @app.put("/api/saved-searches/{name:path}")
    def update_saved_search(name: str, search: SavedSearchInput) -> SavedSearch:
        """Replace an existing saved-search predicate."""
        if search.name != name:
            raise HTTPException(
                status_code=422, detail="Saved search name must match the URL"
            )
        try:
            return catalog.saved_searches.update(name, saved_search_record(search))
        except SavedSearchNotFoundError as error:
            raise HTTPException(
                status_code=404, detail="Saved search not found"
            ) from error

    @app.delete("/api/saved-searches/{name:path}", status_code=204)
    def delete_saved_search(name: str) -> None:
        """Delete a saved-search predicate by its full name."""
        try:
            catalog.saved_searches.delete(name)
        except SavedSearchNotFoundError as error:
            raise HTTPException(
                status_code=404, detail="Saved search not found"
            ) from error

    @app.get("/api/art")
    def list_artwork(
        limit: int = Query(DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE),
        offset: int = Query(0, ge=0),
        q: str = Query(""),
        folder: Annotated[list[str] | None, Query()] = None,
        collection: Annotated[list[str] | None, Query()] = None,
        favorite: bool | None = Query(None),
    ) -> dict[str, Any]:
        try:
            records, total, folders, collections = catalog.snapshot_page(
                limit, offset, q, folder or [], collection or [], favorite=favorite
            )
        except InvalidCollectionFilter as error:
            raise HTTPException(status_code=422, detail=str(error)) from error
        payload = page_payload(records, total, limit, offset, folders, collections)
        scan_status = scan_manager.status()
        if scan_status["error"] is not None:
            payload["error"] = scan_status["error"]
        return payload

    @app.get("/api/scan/status")
    def scan_status() -> dict[str, Any]:
        return scan_manager.status()

    @app.get("/api/scan/events")
    async def scan_events() -> StreamingResponse:
        subscriber, unsubscribe = scan_manager.subscribe()

        async def events():
            try:
                yield "retry: 3000\n\n"
                while True:
                    try:
                        event = await asyncio.wait_for(subscriber.get(), timeout=15)
                    except TimeoutError:
                        yield ": heartbeat\n\n"
                        continue
                    if event["data"] is None:
                        return
                    yield f"data: {json.dumps(event['data'])}\n\n"
            finally:
                unsubscribe()

        return StreamingResponse(
            events(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            },
        )

    @app.post("/api/rescan")
    def rescan(
        limit: int = Query(DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE),
    ) -> dict[str, Any]:
        execution = scan_manager.request_execution("manual")
        scan_status = scan_manager.wait_for_execution(execution)
        if scan_status["status"] == "failed":
            raise HTTPException(
                status_code=400,
                detail=scan_status["error"] or "Scan failed",
            )
        records, total, folders, collections = catalog.snapshot_page(limit, 0)
        payload = page_payload(records, total, limit, 0, folders, collections)
        payload.update(
            status="completed",
            count=total,
            scanned=scan_status["scanned"],
            committed_at=scan_status["committed_at"],
            scan_id=scan_status["scan_id"],
            last_trigger=scan_status["last_trigger"],
        )
        return payload

    @app.get("/api/art/thumbnail")
    def thumbnail(id: str = Query(..., min_length=1)) -> FileResponse:
        record = catalog.get(id)
        if record is None:
            raise HTTPException(status_code=404, detail="Artwork not found")
        try:
            path = thumbnails.get(record)
        except ArtworkSourceNotFoundError as error:
            raise HTTPException(
                status_code=404, detail="Thumbnail source not found"
            ) from error
        except (OSError, EOFError, ValueError, SyntaxError) as error:
            raise HTTPException(
                status_code=422, detail="Thumbnail could not be generated"
            ) from error
        return FileResponse(
            path, media_type="image/webp", headers={"Cache-Control": "no-cache"}
        )

    @app.get("/api/art/original")
    def original(id: str = Query(..., min_length=1)) -> FileResponse:
        record = catalog.get(id)
        if record is None:
            raise HTTPException(status_code=404, detail="Artwork not found")
        try:
            path = thumbnails.source_path(record)
        except (OSError, ValueError) as error:
            raise HTTPException(status_code=404, detail="Original not found") from error
        media_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        return FileResponse(path, media_type=media_type)

    @app.get("/api/art/{artwork_id:path}")
    def artwork_detail(artwork_id: str) -> dict[str, Any]:
        record = catalog.get(artwork_id)
        if record is None:
            raise HTTPException(status_code=404, detail="Artwork not found")
        return public_artwork(record)

    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

    @app.get("/artwork/{artwork_id:path}", include_in_schema=False)
    def artwork_detail_page(artwork_id: str) -> FileResponse:
        """Serve the app shell for direct artwork detail navigation."""
        return FileResponse(STATIC_DIR / "index.html", media_type="text/html")

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html", media_type="text/html")

    return app


app = create_app()
