"""The Curator: runs its tasks on the stored model, in the way that the model's test
found, and keeps what they did. A model that was never tested is tested first."""

from __future__ import annotations

import asyncio
import logging
import time
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from copy import copy

from fastapi.concurrency import run_in_threadpool
from pydantic_ai.exceptions import UnexpectedModelBehavior
from pydantic_ai.models import Model

from artwall.core.codes import told
from artwall.curator.at_once import AtOnce
from artwall.curator.engine import run_task
from artwall.curator.exceptions import NoModelError
from artwall.curator.log import CuratorLog, LoggedTask
from artwall.curator.model.connection import Connection, Limits, chat_model, open_client
from artwall.curator.model.problems import FAILURES
from artwall.curator.model.store import ModelStore, StoredModel, UnreadableModelError
from artwall.curator.model.trial import TrialResult, say_ready
from artwall.curator.steps import Step
from artwall.curator.task import Task, TaskOutcome, Ways
from artwall.curator.workbench import Doing, Library, OnDoing, OnStep

logger = logging.getLogger(__name__)

Connect = Callable[[Connection], AbstractAsyncContextManager[Model]]
TryOut = Callable[[Connection], Awaitable[TrialResult]]

PICTURES_OFF = Step(
    told("pictures-switched-off"),
    "Works without pictures, because “Show it the pictures” is off",
)
PICTURES_MISSED = Step(
    told("pictures-missed-in-test"),
    "Works without pictures, because the model did not pass “It can see pictures”",
)
NOT_TESTED = Step(
    told("pictures-not-tested"),
    "Works without pictures, because the model could not be tested",
)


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
    without = None
    if not stored.connection.show_pictures:
        without = PICTURES_OFF
    elif test is None:
        without = NOT_TESTED
    elif not test.passed("pictures"):
        without = PICTURES_MISSED
    return Ways(
        code=test is not None and test.passed("steps"),
        pictures=without is None,
        without_pictures=without,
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
        try_out: TryOut | None = None,
    ) -> None:
        self.library = library
        self.log = log
        self._store = store
        self._connect = connect or connected_model(limits)
        self._at_once = AtOnce()
        self._try_out = try_out
        self._testing = asyncio.Lock()

    def reading(self, library: Library) -> Curator:
        """Return the same Curator, with the same model, for another library."""
        other = copy(self)
        other.library = library
        return other

    async def ways(self) -> Ways:
        """Return how to work with the stored model, by what its last test found."""
        return ways_of(await self._tested())

    async def _tested(self, on_doing: OnDoing | None = None) -> StoredModel:
        """Return the stored model, tested first if it never was. Otherwise it would
        work without pictures, although it can see them."""
        stored = await run_in_threadpool(self._store.get)
        if self._try_out is None or stored.test or not stored.connection.complete:
            return stored
        async with self._testing:
            # Another task may have tested it while this one waited.
            stored = await run_in_threadpool(self._store.get)
            tested = stored.connection
            if stored.test or not tested.complete:
                return stored
            if on_doing is not None:
                on_doing(Doing(told("testing-model")))
            try:
                result = await self._try_out(tested)
            finally:
                if on_doing is not None:
                    on_doing(None)
            if not result.passed("answers"):
                # It tells nothing about the model, so the next task tests it again.
                return stored
            try:
                return await run_in_threadpool(
                    self._store.change, lambda now: now.with_test(tested, result)
                )
            except OSError:
                logger.exception("The test of the Curator’s model could not be stored")
                return stored.with_test(tested, result)

    def connected(self) -> bool:
        """Tell whether there is a model to run tasks on."""
        return self._store.get().connection.complete

    async def answers(self, seconds: float) -> bool:
        """Tell whether the stored model answers a tiny question in so many seconds,
        beside whatever else it does. Nothing of the collection is in it."""
        try:
            stored = await run_in_threadpool(self._store.get)
        except (OSError, UnreadableModelError):
            return False  # Settings tells what is wrong.
        if not stored.connection.complete:
            return False
        try:
            async with (
                asyncio.timeout(seconds),
                self._connect(stored.connection) as model,
            ):
                await say_ready(model)
        except UnexpectedModelBehavior:
            return True  # It said something, which is all that counts.
        except (*FAILURES, TimeoutError):
            return False
        except Exception:  # Whoever asks has to go on, whatever goes wrong here.
            logger.exception(
                "The Curator’s model could not be asked whether it is there"
            )
            return False
        return True

    def at_once(self) -> int:
        """Tell how many works the user wants curated at the same time."""
        return self._store.get().connection.at_once

    async def run(
        self,
        task: Task,
        *,
        on_step: OnStep | None = None,
        on_doing: OnDoing | None = None,
        seen: dict[str, tuple[str, ...]] | None = None,
        ways: Ways | None = None,
        keep_steps: bool = True,
    ) -> TaskOutcome:
        """Run a task on the stored model, telling every step as it is taken and what
        it does now, and keeping the works of art that it sees in seen.

        It works with the model in the ways that its test found, unless told
        others. Unless told not to, the steps are kept with the task's artwork.
        """
        stored = await self._tested(on_doing)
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
                ways or ways_of(stored),
                self.library,
                on_step=on_step,
                on_doing=on_doing,
                seen=seen,
            )
            seconds = time.monotonic() - started
        await run_in_threadpool(
            self._keep, task, outcome, started_at, seconds, keep_steps
        )
        return outcome

    def _keep(
        self,
        task: Task,
        outcome: TaskOutcome,
        started_at: float,
        seconds: float,
        steps: bool,
    ) -> None:
        """Keep the steps with the artwork, and the record in the log if it is on."""
        title = ""
        catalog = self.library.catalog
        if task.artwork_id is not None:
            # A work that waits starts over, so what it did before still counts.
            if steps and not outcome.waits:
                catalog.keep_curator_steps(
                    task.artwork_id, [step.told for step in outcome.steps]
                )
            artwork = catalog.find(task.artwork_id)
            title = artwork.title if artwork is not None else ""
        self.log.keep(
            LoggedTask(
                id=uuid.uuid4().hex,
                started_at=started_at,
                title=title or task.name,
                result=outcome.result,
                seconds=round(seconds, 1),
                entries=outcome.entries,
            )
        )
