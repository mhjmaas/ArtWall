from __future__ import annotations

import asyncio
import json
import mimetypes
from contextlib import asynccontextmanager
from dataclasses import asdict
from pathlib import Path
from typing import Annotated, Any

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles

from artwall.catalog.active_filters import ActiveFilters
from artwall.catalog.collection_filters import InvalidCollectionFilter
from artwall.catalog.store import Catalog
from artwall.core.background_task import BackgroundTask
from artwall.core.config import Settings
from artwall.core.server_log import show_server_log
from artwall.editing.router import create_edit_router
from artwall.lookup.recent_results import RecentResults
from artwall.lookup.router import create_lookup_router, create_source_router
from artwall.lookup.store import SourceStore
from artwall.saved_searches.router import create_saved_search_router
from artwall.scanning.lifecycle import ScanManager
from artwall.sending.mock import MockSender
from artwall.sending.router import create_sending_router
from artwall.sending.sender import Sender
from artwall.thumbnails.store import ArtworkSourceNotFoundError, ThumbnailStore
from artwall.wall.pages import (
    options_payload,
    page_payload,
    public_artwork_detail,
    random_payload,
)
from artwall.wall.router import create_favorite_router

STATIC_DIR = Path(__file__).parent / "static"
DEFAULT_PAGE_SIZE = 48
MAX_PAGE_SIZE = 100


def active_filters(
    q: str = Query(""),
    folder: Annotated[list[str] | None, Query()] = None,
    collection: Annotated[list[str] | None, Query()] = None,
    artist: Annotated[list[str] | None, Query()] = None,
    year: Annotated[list[str] | None, Query()] = None,
    tag: Annotated[list[str] | None, Query()] = None,
    favorite: bool | None = Query(None),
    title: str = Query(""),
) -> ActiveFilters:
    """Read the search and the filters, which every result set request shares."""
    return ActiveFilters(
        query=q,
        folders=folder or [],
        collections=collection or [],
        artists=artist or [],
        years=year or [],
        tags=tag or [],
        favorite=favorite,
        title=title,
    )


def create_app(
    settings: Settings | None = None, sender: Sender | None = None
) -> FastAPI:
    """Create the standalone Artwall application, which only practices sending."""
    show_server_log()
    settings = settings or Settings.from_env()
    catalog = Catalog(settings.data_dir)
    thumbnails = ThumbnailStore(
        settings.art_root, settings.data_dir, catalog.content_hashes
    )

    # Worked out before anyone asks for them, because that takes passes over the
    # whole catalog: at startup for the catalog that is there, and for each snapshot.
    filter_options_task = BackgroundTask(
        "artwall-filter-options", lambda: catalog.filter_options()
    )

    def prepare_snapshot() -> None:
        """Ask for what a new snapshot needs, without waiting for it."""
        thumbnails.files.request_cleanup()
        filter_options_task.request()

    scan_manager = ScanManager(settings, catalog, on_published=prepare_snapshot)

    def follow_edit() -> None:
        """Tell open windows about an edit, and prepare the next filter options."""
        scan_manager.announce_edit()
        filter_options_task.request()

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        # First, because everything else writes to the data directory.
        catalog.initialize()
        thumbnails.files.start()
        filter_options_task.start()
        scan_manager.start()
        try:
            yield
        finally:
            scan_manager.close()
            filter_options_task.close()
            thumbnails.files.close()

    app = FastAPI(title="Artwall", lifespan=lifespan)
    app.state.settings = settings
    app.state.catalog = catalog
    app.state.scan_manager = scan_manager
    app.include_router(create_favorite_router(catalog, public_artwork_detail))
    recent = RecentResults()
    app.include_router(
        create_edit_router(catalog, public_artwork_detail, follow_edit, recent)
    )
    app.include_router(create_saved_search_router(catalog.saved_searches))
    sources = SourceStore(settings.data_dir)
    app.include_router(create_source_router(sources))
    app.include_router(create_lookup_router(sources, recent))
    app.include_router(create_sending_router(catalog, sender or MockSender()))

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/api/art")
    def list_artwork(
        limit: int = Query(DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE),
        offset: int | None = Query(None, ge=0),
        after: str | None = Query(None),
        filters: ActiveFilters = Depends(active_filters),
    ) -> dict[str, Any]:
        if offset is not None and after is not None:
            raise HTTPException(
                status_code=422,
                detail="Offset and after are mutually exclusive",
            )
        try:
            page = catalog.snapshot_page(limit, offset, filters, after)
        except ValueError as error:
            raise HTTPException(status_code=422, detail=str(error)) from error
        return page_payload(page)

    @app.get("/api/art/options")
    def filter_options() -> JSONResponse:
        """List everything that can filter the wall, counted over the catalog."""
        # As for the sections, there may be thousands.
        return JSONResponse(options_payload(catalog.filter_options()))

    @app.get("/api/art/position")
    def artwork_position(
        id: str = Query(..., min_length=1),
        filters: ActiveFilters = Depends(active_filters),
    ) -> dict[str, Any]:
        """Find an artwork in the Active result set; null when it is not in it."""
        try:
            return asdict(catalog.place_of(id, filters))
        except InvalidCollectionFilter as error:
            raise HTTPException(status_code=422, detail=str(error)) from error

    @app.get("/api/art/random")
    def random_artwork(
        leave_out: str | None = Query(None),
        filters: ActiveFilters = Depends(active_filters),
    ) -> dict[str, Any] | None:
        """Choose any artwork of the Active result set; null when it is empty."""
        try:
            return random_payload(catalog.choose_random(filters, leave_out))
        except InvalidCollectionFilter as error:
            raise HTTPException(status_code=422, detail=str(error)) from error

    @app.get("/api/art/sections")
    def artwork_sections() -> JSONResponse:
        """List the folders that directly hold artwork, in wall order."""
        # Skips FastAPI's encoder, which is slow for thousands of sections.
        return JSONResponse(asdict(catalog.sections()))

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
                        status = await asyncio.wait_for(subscriber.get(), timeout=15)
                    except TimeoutError:
                        yield ": heartbeat\n\n"
                        continue
                    if status is None:
                        return
                    yield f"data: {json.dumps(status)}\n\n"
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
    def rescan() -> dict[str, Any]:
        """Scan the art root and return the status of the finished scan."""
        execution = scan_manager.request_execution("manual")
        scan_status = scan_manager.wait_for_execution(execution)
        if scan_status["status"] == "failed":
            raise HTTPException(
                status_code=400,
                detail=scan_status["error"] or "Scan failed",
            )
        return scan_status

    @app.get("/api/art/thumbnail")
    def thumbnail(id: str = Query(..., min_length=1)) -> Response:
        record = catalog.get(id)
        if record is None:
            raise HTTPException(status_code=404, detail="Artwork not found")
        try:
            content = thumbnails.get(record)
        except ArtworkSourceNotFoundError as error:
            raise HTTPException(
                status_code=404, detail="Thumbnail source not found"
            ) from error
        except (OSError, EOFError, ValueError, SyntaxError) as error:
            raise HTTPException(
                status_code=422, detail="Thumbnail could not be generated"
            ) from error
        return Response(
            content, media_type="image/webp", headers={"Cache-Control": "no-cache"}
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
        return public_artwork_detail(record)

    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

    @app.get("/artwork/{artwork_id:path}", include_in_schema=False)
    def artwork_detail_page(artwork_id: str) -> FileResponse:
        """Serve the app shell for direct artwork detail navigation."""
        return FileResponse(STATIC_DIR / "index.html", media_type="text/html")

    @app.get("/", include_in_schema=False)
    @app.get("/sources", include_in_schema=False)
    def index() -> FileResponse:
        """Serve the app shell for the wall and the metadata sources."""
        return FileResponse(STATIC_DIR / "index.html", media_type="text/html")

    return app


app = create_app()
