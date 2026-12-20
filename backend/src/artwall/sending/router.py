"""HTTP routes for sending artwork and for what the sender offers."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from fastapi import APIRouter, HTTPException
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel

from artwall.catalog.store import Catalog
from artwall.sending.sender import (
    Mat,
    Sender,
    SenderDescription,
    SendError,
    SendOptions,
)


class MatInput(BaseModel):
    """The IDs of a mat type and a mat color."""

    type: str
    color: str


class SendInput(BaseModel):
    """Validated send options. No mat is a choice too, so it has to be said."""

    mat: MatInput | None


def _has_mat(description: SenderDescription, mat: MatInput) -> bool:
    return any(mat.type == known.id for known in description.mat_types) and any(
        mat.color == known.id for known in description.mat_colors
    )


def create_sending_router(catalog: Catalog, sender: Sender) -> APIRouter:
    """Build the routes that describe the sender and send with it."""
    router = APIRouter()

    async def describe() -> SenderDescription:
        try:
            return await sender.describe()
        except SendError as error:
            raise HTTPException(status_code=502, detail=str(error)) from error

    @router.get("/api/sender")
    async def sender_description() -> dict[str, Any]:
        """Tell where artwork is sent to and which mats exist there."""
        return asdict(await describe())

    @router.post("/api/art/{artwork_id:path}/send")
    async def send_artwork(artwork_id: str, payload: SendInput) -> dict[str, Any]:
        """Send an artwork, and return what came of it once that is known."""
        record = await run_in_threadpool(catalog.get, artwork_id)
        if record is None:
            raise HTTPException(status_code=404, detail="Artwork not found")
        mat = payload.mat
        if mat is not None and not _has_mat(await describe(), mat):
            raise HTTPException(status_code=422, detail="This mat does not exist")
        options = SendOptions(mat=mat and Mat(type=mat.type, color=mat.color))
        try:
            return asdict(await sender.send(record, options))
        except SendError as error:
            raise HTTPException(status_code=502, detail=str(error)) from error

    return router
