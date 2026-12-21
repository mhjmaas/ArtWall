"""HTTP routes for the Curator's model: its settings, its names, and testing it."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict
from typing import Annotated, Any

from fastapi import APIRouter, Body, HTTPException
from fastapi.concurrency import run_in_threadpool

from artwall.core.form_input import validated
from artwall.curator.connection import Limits
from artwall.curator.log import CuratorLog
from artwall.curator.names import look_up_names
from artwall.curator.problems import Problem
from artwall.curator.schemas import LogSwitch, ModelInput, NamesInput
from artwall.curator.settings import applied, key_for
from artwall.curator.store import (
    ModelStore,
    NothingToChooseError,
    StoredModel,
    UnreadableModelError,
)
from artwall.curator.trial import NAMES, TrialResult, try_model


def _public_result(result: TrialResult) -> dict[str, Any]:
    """Return a test's lines with their names, and what they mean together."""
    return {
        "ready": result.ready,
        "summary": result.summary,
        "problem": result.problem and result.problem.part,
        "lines": [
            {
                "id": line.id,
                "name": NAMES[line.id],
                "passed": line.passed,
                "note": line.note,
            }
            for line in result.lines
        ],
    }


def _public(stored: StoredModel) -> dict[str, Any]:
    """Return what is stored, without the key."""
    connection = stored.connection
    return {
        "connected": connection.complete,
        "address": connection.address,
        "model": connection.model,
        "has_key": connection.key is not None,
        "show_pictures": connection.show_pictures,
        "at_once": connection.at_once,
        "test": stored.test and _public_result(stored.test),
        "use_anyway": stored.use_anyway,
    }


@contextmanager
def store_problems() -> Iterator[None]:
    """Tell what went wrong with the stored model."""
    try:
        yield
    except NothingToChooseError as error:
        raise HTTPException(
            409, "Only a model that missed something in its test can be used anyway."
        ) from error
    except UnreadableModelError as error:
        raise HTTPException(500, str(error)) from error
    except OSError as error:
        raise HTTPException(500, "The Curator's model could not be stored.") from error


def create_curator_model_router(
    store: ModelStore, limits: Limits, lookup_limits: Limits
) -> APIRouter:
    """Build the routes for the Curator's model. Only its test and the names of
    its models contact it."""
    router = APIRouter(prefix="/api/curator/model")

    @router.get("")
    def get_model() -> dict[str, Any]:
        """Return the model's settings and its last test, without its key."""
        with store_problems():
            return _public(store.get())

    @router.put("")
    def save_model(payload: Annotated[Any, Body()]) -> dict[str, Any]:
        """Store the model's settings. Its key stays unless another is given."""
        settings = validated(ModelInput, payload)
        with store_problems():
            return _public(
                store.change(
                    lambda stored: stored.with_connection(
                        applied(settings, stored.connection)
                    )
                )
            )

    @router.delete("", status_code=204)
    def remove_model() -> None:
        """Remove the model with its key."""
        with store_problems():
            store.remove()

    @router.post("/names")
    async def list_names(payload: Annotated[Any, Body()]) -> dict[str, Any]:
        """Look up the names of the address's models, or tell what is wrong."""
        settings = validated(NamesInput, payload)
        if "key" in settings.model_fields_set:
            key = settings.key
        else:
            with store_problems():
                stored = await run_in_threadpool(store.get)
            key = key_for(settings.address, stored.connection)
        found = await look_up_names(settings.address, key, lookup_limits)
        if isinstance(found, Problem):
            return {"names": [], "problem": asdict(found)}
        return {"names": found, "problem": None}

    @router.post("/test")
    async def run_test() -> dict[str, Any]:
        """Try the stored model out, and keep what came of it."""
        with store_problems():
            stored = await run_in_threadpool(store.get)
        if not stored.connection.complete:
            raise HTTPException(409, "Enter an address and a model first.")
        tested = stored.connection
        result = await try_model(tested, limits)
        with store_problems():
            await run_in_threadpool(
                store.change, lambda now: now.with_test(tested, result)
            )
        return _public_result(result)

    @router.post("/use-anyway")
    def use_anyway() -> dict[str, Any]:
        """Use the model despite what its test found."""
        with store_problems():
            return _public(store.change(lambda stored: stored.used_anyway()))

    return router


def create_curator_log_router(log: CuratorLog) -> APIRouter:
    """Build the routes of the Curator's log, which only this computer reads."""
    router = APIRouter(prefix="/api/curator/log")

    def listed() -> dict[str, Any]:
        return {
            "on": log.on,
            "tasks": [
                {
                    "id": task.id,
                    "started_at": task.started_at,
                    "title": task.title,
                    "result": task.result,
                    "seconds": task.seconds,
                }
                for task in log.tasks()
            ],
        }

    @router.get("")
    def read_log() -> dict[str, Any]:
        """Tell whether the log is on, and list its tasks, the latest first."""
        return listed()

    @router.get("/{task_id}")
    def read_task(task_id: str) -> dict[str, Any]:
        """Return one task in full."""
        task = log.task(task_id)
        if task is None:
            raise HTTPException(404, "This task is not in the log.")
        return asdict(task)

    @router.put("")
    def switch_log(payload: LogSwitch) -> dict[str, Any]:
        """Switch the log on, or off, which removes what it kept."""
        try:
            log.switch(payload.on)
        except OSError as error:
            raise HTTPException(
                500, "The Curator's log could not be changed."
            ) from error
        return listed()

    return router
