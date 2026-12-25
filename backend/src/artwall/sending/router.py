"""HTTP routes for sending artwork and for what can be chosen for it."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import asdict
from typing import Any

from fastapi import APIRouter, HTTPException
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel

from artwall.catalog.store import Catalog
from artwall.core.addresses import Addressed
from artwall.sending.frames.router import frame_problems
from artwall.sending.sender import Mat, Sender, SenderDescription, SendOptions


class MatInput(BaseModel):
    """The IDs of a mat type and a mat color."""

    type: str
    color: str


class SendInput(BaseModel):
    """Validated send options. No mat is a choice too, so it has to be said, and so
    does no Frame, which is a practice send."""

    frame: str | None
    mat: MatInput | None


def _has_mat(description: SenderDescription, mat: MatInput) -> bool:
    return any(mat.type == known.id for known in description.mat_types) and any(
        mat.color == known.id for known in description.mat_colors
    )


def create_sending_router(
    catalog: Catalog, practice: Sender, sender_for: Callable[[str], Sender]
) -> APIRouter:
    """Build the routes that describe the sender for a Frame and send with it. The
    one for practice stands in while no Frame is connected."""
    router = APIRouter()

    def chosen(frame: str | None) -> Sender:
        return practice if frame is None else sender_for(frame)

    @router.get("/api/sender")
    async def sender_description(
        frame: str | None = None, artwork: Addressed | None = None
    ) -> dict[str, Any]:
        """Tell which mats a Frame has, or a sample of them without one, and the mat
        that an artwork starts with on it."""
        with frame_problems():
            record = None
            if artwork is not None:
                record = await run_in_threadpool(catalog.get, artwork)
                if record is None:
                    raise HTTPException(status_code=404, detail="Artwork not found")
            return asdict(await chosen(frame).describe(record))

    @router.post("/api/art/{artwork_id:path}/send")
    async def send_artwork(artwork_id: Addressed, payload: SendInput) -> dict[str, Any]:
        """Send an artwork, and return what came of it once that is known."""
        record = await run_in_threadpool(catalog.get, artwork_id)
        if record is None:
            raise HTTPException(status_code=404, detail="Artwork not found")
        sender, mat = chosen(payload.frame), payload.mat
        with frame_problems():
            if mat is not None and not _has_mat(await sender.describe(), mat):
                raise HTTPException(status_code=422, detail="This mat does not exist")
            options = SendOptions(mat=mat and Mat(type=mat.type, color=mat.color))
            return asdict(await sender.send(record, options))

    return router
