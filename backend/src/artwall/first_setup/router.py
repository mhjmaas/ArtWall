"""HTTP routes of the first-time setup: how far it is, and changing that."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Body
from fastapi.concurrency import run_in_threadpool

from artwall.catalog.store import Catalog
from artwall.core.codes import refused
from artwall.core.form_input import validated
from artwall.curator.exceptions import NoModelError
from artwall.curator.queue.runner import CuratorQueue
from artwall.first_setup.only_picture import added_to
from artwall.first_setup.schemas import StepInput
from artwall.first_setup.store import SetupProgress, SetupStore

# How many works the Curator tries first.
TRIED = 12


def create_first_setup_router(
    store: SetupStore, queue: CuratorQueue, catalog: Catalog
) -> APIRouter:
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
            raise refused(409, "no-model") from error
        return _shown(await run_in_threadpool(store.tried, tried))

    @router.post("/finish")
    async def finish() -> dict[str, Any]:
        """Keep that the setup is finished. Without any art, the Curator starts with the
        first work that comes."""
        await queue.start_without_art()
        return _shown(await run_in_threadpool(store.finish))

    @router.get("/art")
    def read_art() -> dict[str, str | None]:
        """Tell the folder that the only picture there is was added to in Artwall, which
        is empty for the art root. None when it was copied, or there are others."""
        return {"added_to": added_to(catalog, store.get().added)}

    return router


def _shown(progress: SetupProgress) -> dict[str, Any]:
    # What was added is told by /art.
    return {
        "finished": progress.finished,
        "step": progress.step,
        "tried": list(progress.tried),
    }
