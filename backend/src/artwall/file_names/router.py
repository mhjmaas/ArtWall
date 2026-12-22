"""HTTP routes that tell whether file names are read, and switch that."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import asdict
from typing import Any

from fastapi import APIRouter

from artwall.catalog.file_names import FileNameStore
from artwall.file_names.schemas import SwitchInput


def create_file_name_router(
    store: FileNameStore, on_filled_in: Callable[[], None]
) -> APIRouter:
    """Build the routes for reading details from the names of files."""
    router = APIRouter(prefix="/api/file-names", tags=["file names"])

    @router.get("")
    def read_state() -> dict[str, Any]:
        """Tell whether file names are read, and how many tell anything."""
        return asdict(store.get())

    @router.put("")
    def switch(payload: SwitchInput) -> dict[str, Any]:
        """Switch it on, also for the art that is there already, or off."""
        names = store.switch(payload.read)
        if names.read:
            on_filled_in()
        return asdict(names)

    return router
