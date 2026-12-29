"""The queue goes on by itself after the catalog was busy, and no work stays behind."""

from __future__ import annotations

import asyncio
import sqlite3
import time
from pathlib import Path

import pytest

from artwall.catalog.queue.store import CuratorQueueStore
from artwall.catalog.store import Catalog
from artwall.core import busy_database
from artwall.core.codes import told
from artwall.curator.curating.work import WorkResult
from artwall.curator.queue import runner
from support.busy_catalog import busy_for
from support.queue_runs import FakeCurating, art_catalog, new_queue, settled


@pytest.fixture(autouse=True)
def soon(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(busy_database, "RETRY_SECONDS", 0.01)
    monkeypatch.setattr(runner, "LOOK_SECONDS", 0.05)
    monkeypatch.setattr(runner, "PAUSE_SECONDS", 0.01)


@pytest.mark.parametrize(
    ("store", "method", "result"),
    [
        (CuratorQueueStore, "take", None),
        (Catalog, "find", None),
        (CuratorQueueStore, "failed", WorkResult("failed", told("went-wrong"))),
        (CuratorQueueStore, "release", WorkResult("no-model", told("model-lost"))),
        (CuratorQueueStore, "leave", WorkResult("gone", told("work-gone"))),
    ],
)
def test_a_work_is_curated_after_the_catalog_was_busy(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    store: type,
    method: str,
    result: WorkResult | None,
) -> None:
    """While it is taken, and while what came of it is kept."""
    paths = [f"A/{number}.png" for number in range(1, 4)]
    catalog = art_catalog(tmp_path, paths)
    curating = FakeCurating(catalog)
    if result is not None:
        curating.answers = {"A/1.png": [result]}
    # That one left the queue for a reason of its own.
    curated = 2 if method == "leave" else 3

    async def run() -> None:
        queue = new_queue(catalog, curating)
        await queue.start()
        left = busy_for(monkeypatch, store, method)
        await queue.start_run()
        await settled(lambda: not left)
        await settled(lambda: queue.status()["counts"]["curated"] == curated)
        await settled(lambda: queue.status()["busy"] == [])
        await queue.close()

    asyncio.run(run())

    assert catalog.queue.take(5) == []


def test_what_could_not_be_published_is_published_later(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    catalog = art_catalog(tmp_path, ["A/1.png"])
    told_pages: list[int] = []

    async def run() -> None:
        queue = new_queue(
            catalog,
            FakeCurating(catalog),
            on_changed=lambda: told_pages.append(1),
            follow_seconds=0.02,
        )
        await queue.start()
        left = busy_for(monkeypatch, Catalog, "publish", 3)
        await queue.start_run()
        await settled(lambda: not left and bool(told_pages))
        await queue.close()

    asyncio.run(run())


def test_other_works_go_on_beside_one_that_cannot_be_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Nothing stays busy, whatever goes wrong after works were taken."""
    catalog = art_catalog(tmp_path, ["A/1.png", "A/2.png"])
    real, broken = Catalog.find, [1, 2, 3]

    def find(self: Catalog, artwork_id: str) -> object:
        if broken:
            broken.pop()
            raise ValueError("Damaged")
        return real(self, artwork_id)

    async def run() -> None:
        queue = new_queue(catalog, FakeCurating(catalog))
        await queue.start()
        monkeypatch.setattr(Catalog, "find", find)
        await queue.start_run()
        await settled(lambda: queue.status()["state"] == "done")
        await queue.close()

    asyncio.run(run())

    assert catalog.queue.progress().counts["curated"] == 2


def test_a_fault_while_a_work_is_settled_is_a_failed_try(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Such as a wrong statement, which is not tried again and again. The work is
    curated in its next turn, and not left busy."""
    catalog = art_catalog(tmp_path, ["A/1.png"])
    curating = FakeCurating(catalog)
    curating.answers = {"A/1.png": [WorkResult("no-model", told("model-lost"))]}

    async def run() -> None:
        queue = new_queue(catalog, curating)
        await queue.start()
        wrong = sqlite3.SQLITE_ERROR
        busy_for(monkeypatch, CuratorQueueStore, "release", 1_000, wrong)
        await queue.start_run()
        await settled(lambda: queue.status()["state"] == "done")
        await queue.close()

    asyncio.run(run())

    assert catalog.queue.progress().counts["curated"] == 1
    assert caplog.text.count("could not be kept") == 1


@pytest.mark.parametrize("code", [sqlite3.SQLITE_FULL, sqlite3.SQLITE_IOERR])
def test_a_disk_that_fails_does_not_hold_up_closing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, code: int
) -> None:
    """Nor does a long wait. The work waits again at the next start."""
    monkeypatch.setattr(busy_database, "RETRY_SECONDS", 60.0)
    catalog = art_catalog(tmp_path, ["A/1.png"])
    curating = FakeCurating(catalog)
    curating.answers = {"A/1.png": [WorkResult("no-model", told("model-lost"))]}
    took = []

    async def run() -> None:
        queue = new_queue(catalog, curating)
        await queue.start()
        left = busy_for(monkeypatch, CuratorQueueStore, "release", 1_000, code)
        await queue.start_run()
        await settled(lambda: len(left) < 1_000)
        busy_for(monkeypatch, Catalog, "publish", 1_000, code)
        started = time.monotonic()
        await queue.close()
        took.append(time.monotonic() - started)

    asyncio.run(run())
    monkeypatch.undo()

    assert took[0] < 1
    catalog.queue.release_all()
    assert len(catalog.queue.take(5)) == 1
