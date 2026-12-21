"""Works that wait for WikiArt, in the queue as it runs: which go when it can be asked
again. A fake does the curating."""

from __future__ import annotations

import asyncio
from pathlib import Path

from artwall.curator.curating.work import WorkResult
from support.queue_runs import FakeCurating, art_catalog, new_queue, settled


class Clock:
    """The time that the queue sees, which a test moves."""

    now = 0.0

    def __call__(self) -> float:
        return self.now


def waits(until: float) -> WorkResult:
    return WorkResult("waits", "It waits.", waits_until=until)


def test_waiting_works_go_before_the_rest_once_wikiart_can_be_asked(
    tmp_path: Path,
) -> None:
    catalog = art_catalog(tmp_path, [f"A/{n}.png" for n in range(1, 5)])
    curating, clock = FakeCurating(catalog), Clock()

    async def run() -> None:
        curating.answers = {"A/1.png": [waits(60)]}
        queue = new_queue(
            catalog,
            curating,
            at_once=lambda: 1,
            wikiart_per_hour=lambda: 400,
            now=clock,
        )
        curating.gate, curating.held = asyncio.Event(), {"A/3.png"}
        await queue.start()
        await queue.start_run()
        await settled(lambda: curating.running == 1 and len(curating.started) == 3)
        assert queue.status()["wikiart"]["works"] == 1
        clock.now = 60
        curating.gate.set()
        await settled(lambda: queue.status()["counts"]["curated"] == 4)
        assert queue.status()["wikiart"] is None
        await queue.close()

    asyncio.run(run())

    started = [path.removesuffix(".png") for path in curating.started]
    assert started == ["A/1", "A/2", "A/3", "A/1", "A/4"]


def test_when_wikiart_still_cannot_be_asked_the_other_waiting_works_do_not_start(
    tmp_path: Path,
) -> None:
    catalog = art_catalog(tmp_path, ["A/1.png", "A/2.png", "A/3.png"])
    curating, clock = FakeCurating(catalog), Clock()

    async def run() -> None:
        until = waits(60)
        curating.answers = {
            "A/1.png": [until, waits(120)],
            "A/2.png": [until],
            "A/3.png": [until],
        }
        queue = new_queue(
            catalog,
            curating,
            at_once=lambda: 1,
            wikiart_per_hour=lambda: 400,
            now=clock,
        )
        await queue.start()
        await queue.start_run()
        await settled(lambda: len(curating.started) == 3)
        clock.now = 60
        queue.notice()
        await settled(lambda: len(curating.started) == 4)
        await asyncio.sleep(0.05)  # To show that no other one starts.
        assert queue.status()["wikiart"]["works"] == 3
        await queue.close()

    asyncio.run(run())

    assert curating.started[-1] == "A/1.png"
    assert len(curating.started) == 4
