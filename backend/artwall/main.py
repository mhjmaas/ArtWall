from __future__ import annotations

import mimetypes
import threading
import time
from collections.abc import Sequence
from contextlib import asynccontextmanager
from pathlib import Path, PurePosixPath
from typing import Annotated, Any
from urllib.parse import urlencode

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from artwall.catalog import Catalog
from artwall.config import Settings
from artwall.scanner import ArtworkRecord, scan_art_root
from artwall.thumbnails import ArtworkSourceNotFoundError, ThumbnailStore

STATIC_DIR = Path(__file__).parent / "static"
DEFAULT_PAGE_SIZE = 48
MAX_PAGE_SIZE = 100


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
    }


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create the standalone Artwall application."""
    settings = settings or Settings.from_env()
    catalog = Catalog(settings.data_dir)
    thumbnails = ThumbnailStore(settings.art_root, settings.data_dir)
    scan_lock = threading.Lock()
    scan_state: dict[str, str | None] = {"error": None}

    def run_scan(limit: int = DEFAULT_PAGE_SIZE) -> dict[str, Any]:
        with scan_lock:
            records = scan_art_root(settings.art_root)
            catalog.replace_all(records)
            page_records, total = catalog.list_page(limit, 0)
            scan_state["error"] = None
            payload = page_payload(
                page_records, total, limit, 0, catalog.folder_options()
            )
            payload.update(
                status="completed",
                count=total,
                scanned=len(records),
                committed_at=time.time(),
            )
            return payload

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        try:
            run_scan()
        except Exception as error:  # noqa: BLE001 - retain last good catalog.
            scan_state["error"] = str(error)
        yield

    app = FastAPI(title="Artwall", lifespan=lifespan)
    app.state.settings = settings
    app.state.catalog = catalog

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/api/art")
    def list_artwork(
        limit: int = Query(DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE),
        offset: int = Query(0, ge=0),
        q: str = Query(""),
        folder: Annotated[list[str] | None, Query()] = None,
    ) -> dict[str, Any]:
        records, total = catalog.list_page(limit, offset, q, folder or [])
        payload = page_payload(records, total, limit, offset, catalog.folder_options())
        if scan_state["error"] is not None:
            payload["error"] = scan_state["error"]
        return payload

    @app.post("/api/rescan")
    def rescan(
        limit: int = Query(DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE),
    ) -> dict[str, Any]:
        try:
            return run_scan(limit)
        except (OSError, ValueError) as error:
            raise HTTPException(status_code=400, detail=str(error)) from error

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
