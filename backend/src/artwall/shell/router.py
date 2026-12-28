"""HTTP routes for the browser app's page at each of its addresses, and whether the
server is up."""

from __future__ import annotations

from collections.abc import Callable

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

from artwall.shell.gateway import HEALTH_PATH, prefix_of
from artwall.shell.page import page_under


def create_shell_router(language: Callable[[], str]) -> APIRouter:
    """Build the routes that serve the app shell, which reads the address itself, in the
    language that Artwall is in."""
    router = APIRouter()

    def page(request: Request) -> HTMLResponse:
        # An update of Artwall names other files, so the page is always asked for.
        return HTMLResponse(
            page_under(prefix_of(request.scope), language()),
            headers={"Cache-Control": "no-cache"},
        )

    @router.get(HEALTH_PATH)
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @router.get("/artwork/{artwork_id:path}", include_in_schema=False)
    def artwork_detail_page(artwork_id: str, request: Request) -> HTMLResponse:
        """Serve the app shell for direct artwork detail navigation."""
        return page(request)

    @router.get("/", include_in_schema=False)
    @router.get("/sources", include_in_schema=False)
    @router.get("/sources/{place:path}", include_in_schema=False)
    @router.get("/setup", include_in_schema=False)
    @router.get("/setup/{place:path}", include_in_schema=False)
    @router.get("/curator", include_in_schema=False)
    @router.get("/first-setup", include_in_schema=False)
    @router.get("/first-setup/add", include_in_schema=False)
    @router.get("/add", include_in_schema=False)
    def index(request: Request) -> HTMLResponse:
        """Serve the app shell for the wall, Settings with its parts and sources, the
        Curator, the first-time setup, and adding a picture, also from that setup."""
        return page(request)

    return router
