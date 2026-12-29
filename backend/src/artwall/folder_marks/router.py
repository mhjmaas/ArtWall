"""HTTP routes that list the folders and mark what each one holds."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import asdict
from pathlib import Path
from typing import Annotated, Any

from fastapi import APIRouter, Body

from artwall.catalog.folder_mark_store import FolderMarkStore, UnknownFolderError
from artwall.catalog.folder_marks import FolderKinds
from artwall.core.codes import refused
from artwall.core.form_input import validated
from artwall.folder_marks.schemas import MarkInput


def _folders_payload(art_root: Path, kinds: FolderKinds) -> dict[str, Any]:
    return {"root": str(art_root), **asdict(kinds)}


def create_folder_mark_router(
    store: FolderMarkStore, art_root: Path, on_marked: Callable[[], None]
) -> APIRouter:
    """Build the routes of the folders in the art root."""
    router = APIRouter(prefix="/api/folders", tags=["folders"])

    @router.get("")
    def list_folders() -> dict[str, Any]:
        """List the art root and every folder in it, with what each one holds."""
        return _folders_payload(art_root, store.folders())

    @router.put("/mark")
    def mark_folder(payload: Annotated[Any, Body()]) -> dict[str, Any]:
        """Mark what a folder holds, and give its artworks that kind at once."""
        mark = validated(MarkInput, payload)
        try:
            kinds = store.mark(mark.folder, mark.kind)
        except UnknownFolderError as error:
            raise refused(404, "folder-not-there", folder=mark.folder) from error
        on_marked()
        return _folders_payload(art_root, kinds)

    return router
