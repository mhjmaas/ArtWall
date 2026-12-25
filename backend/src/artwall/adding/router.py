"""HTTP routes for the pictures to add: receiving one, its preview, and dropping it."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import Response
from starlette.requests import ClientDisconnect

from artwall.adding.exceptions import (
    PictureGoneError,
    PictureRefusedError,
    RefusalKind,
)
from artwall.adding.schemas import PictureToAddOut
from artwall.adding.waiting import PicturesToAdd
from artwall.core.addresses import Addressed

_STATUS = {
    RefusalKind.FORMAT: 415,
    RefusalKind.DAMAGED: 422,
    RefusalKind.TOO_LARGE: 413,
    RefusalKind.TOO_MANY_PIXELS: 413,
    RefusalKind.DISK_FULL: 507,
}


def _told_size(request: Request) -> int | None:
    """Return the size that a request tells. Home Assistant leaves it out."""
    told = request.headers.get("content-length", "")
    return int(told) if told.isascii() and told.isdigit() else None


def create_adding_router(pictures: PicturesToAdd) -> APIRouter:
    """Build the routes about the pictures to add."""
    router = APIRouter(prefix="/api/pictures-to-add", tags=["adding"])

    @router.post("", status_code=201)
    async def receive(
        request: Request, name: Annotated[Addressed, Query(max_length=4096)]
    ) -> PictureToAddOut:
        """Receive a file, which is the body as it is."""
        try:
            picture = await pictures.receive(
                request.stream(), name, _told_size(request)
            )
        except PictureRefusedError as refusal:
            # The kind tells this from what a proxy answers with the same status.
            raise HTTPException(
                status_code=_STATUS[refusal.kind],
                detail={
                    "kind": refusal.kind,
                    "title": refusal.title,
                    "advice": refusal.advice,
                    "note": refusal.note,
                },
            ) from refusal
        except ClientDisconnect as error:
            # Nobody hears it. Artwall's own log need not have it as a failure.
            raise HTTPException(400, "The file did not arrive whole") from error
        if await request.is_disconnected():
            # The page was left before it heard the ID, so nobody could drop it.
            await run_in_threadpool(pictures.drop, picture.id)
        return PictureToAddOut.of(picture)

    @router.get("/{picture_id}/preview")
    def preview(picture_id: str) -> Response:
        try:
            content = pictures.preview(picture_id)
        except PictureGoneError as error:
            raise HTTPException(404, "This picture is not there any more") from error
        return Response(
            content, media_type="image/jpeg", headers={"Cache-Control": "no-cache"}
        )

    @router.delete("/{picture_id}", status_code=204)
    def drop(picture_id: str) -> None:
        """Remove a picture. One that is gone already is no error."""
        pictures.drop(picture_id)

    return router
