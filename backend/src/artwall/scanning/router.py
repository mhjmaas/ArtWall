"""HTTP routes for scans: their status, a stream of it, scanning on request, and
forgetting the works and copies that they miss."""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated, Any

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import StreamingResponse

from artwall.catalog.missing import Missing, OtherWorksMissingError
from artwall.core.codes import told
from artwall.core.status_feed import EVENT_HEADERS, events
from artwall.scanning.lifecycle import ScanManager


def create_scan_router(
    scan_manager: ScanManager, on_removed: Callable[[], None]
) -> APIRouter:
    """Build the routes that tell about scans, start one, and forget the works that
    they miss."""
    router = APIRouter()

    @router.get("/api/scan/status")
    def scan_status() -> dict[str, Any]:
        return scan_manager.status()

    @router.get("/api/scan/events")
    async def scan_events() -> StreamingResponse:
        return StreamingResponse(
            events(*scan_manager.subscribe()),
            media_type="text/event-stream",
            headers=EVENT_HEADERS,
        )

    @router.post("/api/rescan")
    def rescan() -> dict[str, Any]:
        """Scan the art root and return the status of the finished scan."""
        execution = scan_manager.request_execution("manual")
        scan_status = scan_manager.wait_for_execution(execution)
        if scan_status["status"] == "failed":
            raise HTTPException(
                status_code=400, detail=scan_status["error"] or told("scan-failed")
            )
        return scan_status

    @router.delete("/api/scan/missing", status_code=204)
    def remove_missing(
        works: Annotated[int, Query(ge=0)], copies: Annotated[int, Query(ge=0)]
    ) -> None:
        """Forget the missing works, and the missing copies of other works, for good,
        when there are as many of both as the user was told."""
        try:
            scan_manager.remove_missing(Missing(works, copies))
        except OtherWorksMissingError as error:
            raise HTTPException(status_code=409, detail=error.reason) from error
        on_removed()

    return router
