"""Running the Curator's queue with a fake way of curating a work, so that tests of
its bookkeeping need no model."""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable, Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from artwall.artworks.record import ArtworkRecord, make_artwork_id
from artwall.catalog.queue.entries import Queued
from artwall.catalog.saving.curation import Curation
from artwall.catalog.store import Catalog
from artwall.core.codes import ToldCode, told
from artwall.curator.curating.work import WorkResult
from artwall.curator.queue.runner import CuratorQueue
from artwall.curator.steps import Step
from artwall.curator.translating.work import Outcome
from artwall.curator.workbench import Doing, OnDoing, OnStep


def record(relative_path: str) -> ArtworkRecord:
    sha256 = relative_path.encode().hex().ljust(64, "0")[:64]
    return ArtworkRecord(
        id=make_artwork_id(sha256),
        sha256=sha256,
        relative_path=relative_path,
        title=relative_path.rpartition("/")[2].removesuffix(".png"),
        artist=None,
        year=None,
        width=10,
        height=20,
        orientation=None,
        format="PNG",
        file_size=1,
        modified_at=0,
    )


def art_catalog(data_dir: Path, paths: Iterable[str]) -> Catalog:
    """A catalog of these files, which are all art."""
    catalog = Catalog(data_dir)
    catalog.replace_all([record(path) for path in paths])
    catalog.folder_marks.mark("", "art")
    return catalog


@dataclass
class FakeCurating:
    """Curates works as the queue asks, saving them as curated, unless told to
    answer otherwise for a work's title. Works wait while the gate is closed."""

    catalog: Catalog
    # What to answer for the works at these paths, in turn, before saving.
    answers: dict[str, list[WorkResult]] = field(default_factory=dict)
    gate: asyncio.Event | None = None
    # Only these paths wait for the gate, when there are any.
    held: set[str] = field(default_factory=set)
    # The paths in the order that they were started, and how many run now.
    started: list[str] = field(default_factory=list)
    running: int = 0
    most_running: int = 0

    async def __call__(
        self, work: Queued, on_step: OnStep, on_doing: OnDoing
    ) -> WorkResult:
        found = self.catalog.find(work.artwork_id)
        assert found is not None
        self.started.append(found.relative_path)
        self.running += 1
        self.most_running = max(self.most_running, self.running)
        try:
            on_step(
                Step(told("details-read", title=found.title), f"Read “{found.title}”")
            )
            on_doing(Doing(told("comparing-with-artist", artist="Klee"), 3, 20))
            if self.gate is not None and (
                not self.held or found.relative_path in self.held
            ):
                await self.gate.wait()
            waiting = self.answers.get(found.relative_path)
            if waiting:
                return waiting.pop(0)
            self.catalog.save_curation(
                work.artwork_id, Curation("curated", "Found it."), publish=False
            )
            return WorkResult("curated", told("curated"))
        finally:
            self.running -= 1


def give_up(catalog: Catalog, reason: ToldCode) -> None:
    """Fail the one work that is next until the Curator gives up on it."""
    for _ in range(3):
        [work] = catalog.queue.take(1)
        catalog.queue.failed(work.artwork_id, reason)


def new_queue(
    catalog: Catalog,
    curating: Callable[..., Awaitable[WorkResult]],
    **options: Any,
) -> CuratorQueue:
    """A queue with a connected model that does two works at once."""
    settings: dict[str, Any] = {
        "translate_rest": _translates_nothing,
        "translate": _translates_nothing,
        "translate_names": _translates_nothing,
        "connected": lambda: True,
        "answers": _is_away,
        "answer_seconds": 900.0,
        "at_once": lambda: 2,
        "on_changed": lambda: None,
        **options,
    }
    return CuratorQueue(catalog, curating, **settings)


async def _is_away(seconds: float) -> bool:
    return False


async def _translates_nothing(work: object, *_: object) -> Outcome:
    raise AssertionError(f"Nothing was to be translated: {work}")


async def settled(check: Callable[[], bool], timeout: float = 5) -> None:
    """Wait until the check holds."""
    deadline = time.monotonic() + timeout
    while not check():
        if time.monotonic() > deadline:
            raise AssertionError("It did not happen in time.")
        await asyncio.sleep(0.005)
