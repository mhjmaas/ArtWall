"""The queue goes on by itself after the catalog was busy, and no work stays behind."""

from __future__ import annotations

import asyncio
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
