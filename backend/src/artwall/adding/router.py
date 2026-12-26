"""HTTP routes for the pictures to add: receiving one, asking about it again, its
preview, the works that it shows too, dropping it, whether any can be added, the folders
to choose from, the name of a new one, its own name there, and saving it."""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated, Any

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import Response
from starlette.requests import ClientDisconnect

from artwall.adding.alike.recognizing import Recognizer
from artwall.adding.exceptions import (
    PICTURE_GONE,
    PictureGoneError,
    PictureRefusedError,
    RefusalKind,
    SavingProblemError,
    SavingProblemKind,
)
from artwall.adding.folders import Destination
from artwall.adding.saving import Saving, TypedName
from artwall.adding.schemas import (
    ArtFolderOut,
    FoldersToChooseOut,
    NamedFolderOut,
    NameToGetOut,
    PictureToAddOut,
    SavedPictureOut,
    SaveInput,
    WorksLikeOut,
)
from artwall.adding.waiting import PicturesToAdd, PictureToAdd
from artwall.artworks.record import ArtworkRecord
from artwall.core.addresses import Addressed

_STATUS = {
    RefusalKind.FORMAT: 415,
    RefusalKind.DAMAGED: 422,
    RefusalKind.TOO_LARGE: 413,
    RefusalKind.TOO_MANY_PIXELS: 413,
    RefusalKind.DISK_FULL: 507,
    RefusalKind.ART_FOLDER_EMPTY: 409,
}
# Every other problem is one with what is there now.
_PROBLEM_STATUS = {
    SavingProblemKind.FOLDER_REFUSED: 422,
    SavingProblemKind.FOLDER_NAME_REFUSED: 422,
    SavingProblemKind.KIND_MISSING: 422,
    SavingProblemKind.HOLDS_MISSING: 422,
    SavingProblemKind.CROP_REFUSED: 422,
    SavingProblemKind.FOLDER_FULL: 507,
    SavingProblemKind.OWN_DISK_FULL: 507,
}


def _told_size(request: Request) -> int | None:
    """Return the size that a request tells. Home Assistant leaves it out."""
    told = request.headers.get("content-length", "")
    return int(told) if told.isascii() and told.isdigit() else None


def _gone() -> HTTPException:
    return HTTPException(
        404,
        {"kind": PICTURE_GONE, "message": "This picture is not there any more"},
    )


def _problem(problem: SavingProblemError) -> HTTPException:
    return HTTPException(
        status_code=_PROBLEM_STATUS.get(problem.kind, 409),
        detail={"kind": problem.kind, "message": str(problem)},
    )


def create_adding_router(
    pictures: PicturesToAdd,
    saving: Saving,
    recognizer: Recognizer,
    serialize: Callable[[ArtworkRecord], dict[str, Any]],
) -> APIRouter:
    """Build the routes about the pictures to add, with the app's artwork serializer."""
    router = APIRouter(prefix="/api/pictures-to-add", tags=["adding"])

    def told(picture: PictureToAdd) -> PictureToAddOut:
        return PictureToAddOut.of(picture, saving.known(picture.stored), serialize)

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
        answer = await run_in_threadpool(told, picture)
        if answer.known is None or answer.known.was_in is not None:
            # The page asks for what comes of it later, so that nothing waits for it.
            recognizer.begin(picture.id)
        return answer

    @router.get("/{picture_id}/preview")
    def preview(picture_id: str) -> Response:
        try:
            content = pictures.preview(picture_id)
        except PictureGoneError as error:
            raise _gone() from error
        return Response(
            content, media_type="image/jpeg", headers={"Cache-Control": "no-cache"}
        )

    @router.delete("/{picture_id}", status_code=204)
    def drop(picture_id: str) -> None:
        """Remove a picture. One that is gone already is no error."""
        pictures.drop(picture_id)

    @router.get("/art-folder")
    def art_folder(response: Response) -> ArtFolderOut:
        """Tell whether Artwall can write in the art root, which it tries now."""
        response.headers["Cache-Control"] = "no-store"
        return ArtFolderOut(read_only=saving.is_read_only())

    @router.get("/folders")
    def folders() -> FoldersToChooseOut:
        """List the folders on the disk, which can take long on a network share."""
        return FoldersToChooseOut(folders=saving.folders())

    @router.get("/folder-name")
    def folder_name(
        folder: Annotated[Addressed, Query(max_length=4096)],
        name: Annotated[Addressed, Query(max_length=4096)],
    ) -> NamedFolderOut:
        """Tell what a new folder in another one would be called, or which one is there
        already, and make nothing."""
        try:
            found = saving.folder_named(folder, name)
        except SavingProblemError as problem:
            raise _problem(problem) from problem
        return NamedFolderOut(
            name=found.name,
            problem=found.problem,
            folder=found.folder,
            is_new=found.is_new,
        )

    # After the addresses above, which it would take for an ID.
    @router.get("/{picture_id}")
    def waiting(picture_id: str) -> PictureToAddOut:
        """Tell again what was told when the picture arrived. It counts as using it."""
        try:
            return told(pictures.waiting(picture_id))
        except PictureGoneError as error:
            raise _gone() from error

    @router.get("/{picture_id}/alike")
    async def alike(picture_id: str) -> WorksLikeOut:
        """Tell which works on the wall show the same in another file. While that is not
        known, the answer waits a while, and is then to be asked for again."""
        try:
            await run_in_threadpool(pictures.waiting, picture_id)
        except PictureGoneError as error:
            raise _gone() from error
        works = await recognizer.works_like(picture_id)
        return WorksLikeOut(
            works=[serialize(work) for work in works or ()], done=works is not None
        )

    @router.get("/{picture_id}/name")
    def name(
        picture_id: str,
        folder: Annotated[Addressed | None, Query(max_length=4096)] = None,
        title: Annotated[Addressed | None, Query(max_length=4096)] = None,
        artist: Annotated[Addressed | None, Query(max_length=4096)] = None,
        year: Annotated[Addressed | None, Query(max_length=100)] = None,
        cropped: bool = False,
    ) -> NameToGetOut:
        """Tell the name that a picture would get in a folder, or in any without one,
        with these details, whole or cropped. One that is left out is as the picture
        came."""
        try:
            found = saving.name_in(
                picture_id, folder, TypedName(title, artist, year), cropped
            )
        except PictureGoneError as error:
            raise _gone() from error
        except SavingProblemError as problem:
            raise _problem(problem) from problem
        return NameToGetOut(name=found.name, numbered=found.numbered)

    @router.post("/{picture_id}/save")
    def save(picture_id: str, wanted: SaveInput) -> SavedPictureOut:
        """Add a picture to a folder, or return the work that it is already."""
        details = {**wanted.details}
        details.pop("kind", None)
        if "kind" in wanted.model_fields_set:
            details["kind"] = wanted.kind
        try:
            saved = saving.save(
                picture_id,
                Destination(wanted.folder, wanted.new_folder, wanted.holds),
                details,
                wanted.crop and wanted.crop.as_crop(),
                returns=wanted.returns,
            )
        except PictureGoneError as error:
            raise _gone() from error
        except SavingProblemError as problem:
            raise _problem(problem) from problem
        return SavedPictureOut(
            artwork=serialize(saved.work),
            already=saved.already,
            returned=saved.returned,
            waits=saved.work.curation_status == "waiting",
        )

    return router
