"""HTTP routes for scans: their status, a stream of it, and scanning on request."""

from __future__ import annotations

import asyncio
import json
from typing import Any

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from artwall.scanning.lifecycle import ScanManager


def create_scan_router(scan_manager: ScanManager) -> APIRouter:
    """Build the routes that tell about scans and start one."""
    router = APIRouter()

    @router.get("/api/scan/status")
    def scan_status() -> dict[str, Any]:
        return scan_manager.status()

    @router.get("/api/scan/events")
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
