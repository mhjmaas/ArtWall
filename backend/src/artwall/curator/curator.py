"""The Curator: runs its tasks on the stored model, in the way that the model's test
found, and keeps what they did."""

from __future__ import annotations

import time
import uuid
from collections.abc import AsyncIterator, Callable
from contextlib import AbstractAsyncContextManager, asynccontextmanager

from fastapi.concurrency import run_in_threadpool
from pydantic_ai.models import Model

from artwall.curator.at_once import AtOnce
from artwall.curator.connection import Connection, Limits, chat_model, open_client
from artwall.curator.engine import run_task
from artwall.curator.exceptions import NoModelError
from artwall.curator.log import CuratorLog, LoggedTask
from artwall.curator.store import ModelStore, StoredModel
from artwall.curator.task import Task, TaskOutcome, Ways
from artwall.curator.workbench import Library

Connect = Callable[[Connection], AbstractAsyncContextManager[Model]]


def connected_model(limits: Limits) -> Connect:
    """Return what connects to a model, and closes the connection afterwards."""

    @asynccontextmanager
    async def connect(connection: Connection) -> AsyncIterator[Model]:
        client = open_client(connection.address, connection.key, limits)
        try:
            yield chat_model(connection, client)
        finally:
            await client.close()

    return connect


def ways_of(stored: StoredModel) -> Ways:
    """Return how to work with a model, by what its last test found."""
    test = stored.test
    return Ways(
        code=test is not None and test.passed("steps"),
        pictures=stored.connection.show_pictures
        and test is not None
        and test.passed("pictures"),
    )


class Curator:
    """One for as long as Artwall runs. #58's queue gives it its tasks."""

    def __init__(
        self,
        library: Library,
        store: ModelStore,
        limits: Limits,
        log: CuratorLog,
        *,
        connect: Connect | None = None,
    ) -> None:
        self.library = library
        self.log = log
        self._store = store
        self._connect = connect or connected_model(limits)
        self._at_once = AtOnce()

    def connected(self) -> bool:
        """Tell whether there is a model to run tasks on."""
        return self._store.get().connection.complete

    async def run(
        self,
        task: Task,
        *,
        on_step: Callable[[str], None] | None = None,
        seen: dict[str, str] | None = None,
    ) -> TaskOutcome:
        """Run a task on the stored model, telling every step as it is taken, and
        keeping the works of art that it sees in seen."""
        stored = await run_in_threadpool(self._store.get)
        if not stored.connection.complete:
            raise NoModelError
        async with (
            self._at_once.turn(stored.connection.at_once),
            self._connect(stored.connection) as model,
        ):
            started_at, started = time.time(), time.monotonic()
            outcome = await run_task(
                task,
                model,
                ways_of(stored),
                self.library,
                on_step=on_step,
                seen=seen,
            )
            seconds = time.monotonic() - started
        await run_in_threadpool(self._keep, task, outcome, started_at, seconds)
        return outcome

    def _keep(
        self, task: Task, outcome: TaskOutcome, started_at: float, seconds: float
    ) -> None:
        """Keep the steps with the artwork, and the record in the log if it is on."""
        title = task.name
        if task.artwork_id is not None:
            catalog = self.library.catalog
            catalog.keep_curator_steps(task.artwork_id, outcome.steps)
            artwork = catalog.find(task.artwork_id)
            title = artwork.title if artwork is not None else title
        self.log.keep(
            LoggedTask(
                id=uuid.uuid4().hex,
                started_at=started_at,
                title=title,
                result=outcome.result,
                seconds=round(seconds, 1),
                entries=outcome.entries,
            )
        )
