"""HTTP routes for the browser app's page at each of its addresses, and whether the
server is up."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import FileResponse

# The built frontend.
STATIC_DIR = Path(__file__).parent.parent / "static"


def create_shell_router() -> APIRouter:
    """Build the routes that serve the app shell, which reads the address itself."""
    router = APIRouter()

    @router.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @router.get("/artwork/{artwork_id:path}", include_in_schema=False)
    def artwork_detail_page(artwork_id: str) -> FileResponse:
        """Serve the app shell for direct artwork detail navigation."""
        return FileResponse(STATIC_DIR / "index.html", media_type="text/html")

    @router.get("/", include_in_schema=False)
    @router.get("/sources", include_in_schema=False)
    @router.get("/setup", include_in_schema=False)
    @router.get("/curator", include_in_schema=False)
    @router.get("/first-setup", include_in_schema=False)
    def index() -> FileResponse:
        """Serve the app shell for the wall, the metadata sources, the setup, the
        Curator, and the first-time setup."""
        return FileResponse(STATIC_DIR / "index.html", media_type="text/html")

    return router
