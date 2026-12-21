"""HTTP routes of the first-time setup: how far it is, and changing that."""

from __future__ import annotations

from dataclasses import asdict
from typing import Annotated, Any

from fastapi import APIRouter, Body, HTTPException
from fastapi.concurrency import run_in_threadpool

from artwall.core.form_input import validated
from artwall.curator.exceptions import NO_MODEL, NoModelError
from artwall.curator.queue.runner import CuratorQueue
from artwall.first_setup.schemas import StepInput
from artwall.first_setup.store import SetupProgress, SetupStore

# How many works the Curator tries first.
TRIED = 12


def create_first_setup_router(store: SetupStore, queue: CuratorQueue) -> APIRouter:
    """Build the routes of the first-time setup."""
    router = APIRouter(prefix="/api/first-setup")

    @router.get("")
    def read() -> dict[str, Any]:
        """Tell whether the setup is finished, and the step it is at."""
        return _shown(store.get())

    @router.put("/step")
    def go_to(payload: Annotated[Any, Body()]) -> dict[str, Any]:
        """Keep the step that the user is at."""
        return _shown(store.go_to(validated(StepInput, payload).step))

    @router.post("/try")
    async def try_few() -> dict[str, Any]:
        """Let the Curator curate a few works from different folders, and wait."""
        try:
            tried = await queue.try_few(TRIED)
        except NoModelError as error:
            raise HTTPException(409, NO_MODEL) from error
        return _shown(await run_in_threadpool(store.tried, tried))

    @router.post("/finish")
    def finish() -> dict[str, Any]:
        """Keep that the setup is finished."""
        return _shown(store.finish())

    return router


def _shown(progress: SetupProgress) -> dict[str, Any]:
    shown = asdict(progress)
    return {**shown, "tried": list(shown["tried"])}
