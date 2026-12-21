"""HTTP routes for scans: their status, a stream of it, and scanning on request."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from artwall.core.status_feed import EVENT_HEADERS, events
from artwall.scanning.lifecycle import ScanManager


def create_scan_router(scan_manager: ScanManager) -> APIRouter:
    """Build the routes that tell about scans and start one."""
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
                status_code=400,
                detail=scan_status["error"] or "Scan failed",
            )
        return scan_status

    return router
