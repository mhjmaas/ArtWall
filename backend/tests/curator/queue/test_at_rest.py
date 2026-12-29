"""The Curator's queue at rest, while a user starts over."""

from __future__ import annotations

import asyncio
from pathlib import Path

from support.queue_runs import FakeCurating, art_catalog, new_queue, settled


def test_at_rest_it_stops_the_busy_works_and_goes_on_with_what_waits_after(
    tmp_path: Path,
) -> None:
    catalog = art_catalog(tmp_path, ["A/1.png", "A/2.png", "A/3.png"])
    curating = FakeCurating(catalog)

    async def run() -> None:
        curating.gate = asyncio.Event()
        queue = new_queue(catalog, curating, at_once=lambda: 1)
        await queue.start()
        await queue.start_run()
        await settled(lambda: curating.running == 1)

        async with queue.at_rest():
            assert curating.running == 0
            curating.gate.set()
            await asyncio.sleep(0.05)  # To show that nothing starts.
            assert curating.started == ["A/1.png"]

        await settled(lambda: queue.status()["state"] == "done")
        await queue.close()

    asyncio.run(run())

    assert curating.started == ["A/1.png", "A/1.png", "A/2.png", "A/3.png"]


def test_after_the_catalog_is_emptied_at_rest_it_is_as_new(tmp_path: Path) -> None:
    catalog = art_catalog(tmp_path, ["A/1.png", "A/2.png"])
    curating = FakeCurating(catalog)

    async def run() -> None:
        queue = new_queue(catalog, curating)
        await queue.start()
        await queue.start_run()
        await settled(lambda: queue.status()["counts"]["curated"] == 2)

        async with queue.at_rest():
            catalog.start_over()

        assert queue.status()["state"] == "not-started"
        assert queue.status()["finished"] == []
        assert queue.telling.works() == {"works": {}}
        await queue.close()

    asyncio.run(run())
