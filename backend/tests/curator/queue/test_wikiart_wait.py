"""Works that wait for WikiArt, in the queue as it runs: which go when it can be asked
again. A fake does the curating."""

from __future__ import annotations

import asyncio
from pathlib import Path

from artwall.core.codes import told
from artwall.curator.curating.work import WorkResult
from artwall.curator.wikiart_hour import WikiArtHour
from support.queue_runs import FakeCurating, art_catalog, new_queue, settled


class Hour(WikiArtHour):
    """The hour of WikiArt, on a clock that a test moves."""

    def __init__(self) -> None:
        self.now = 0.0
        self.until = 60.0
        """When WikiArt can be asked again."""
        self.tried: list[float] = []
        self.then_until: float | None = None
        """Until when it cannot be asked after a try. None when that finds nothing."""
        self.gate: asyncio.Event | None = None
        """A try waits for it."""

    def per_hour(self) -> int | None:
        return 400

    def spent_until(self) -> float | None:
        return self.until if self.now < self.until else None

    async def try_again(self) -> bool:
        self.tried.append(self.now)
        if self.gate is not None:
            await self.gate.wait()
        self.until = self.then_until or self.until
        return True


WAITS = WorkResult("waits", told("waits-for-wikiart"))


def test_waiting_works_go_before_the_rest_once_wikiart_can_be_asked(
    tmp_path: Path,
) -> None:
    catalog = art_catalog(tmp_path, [f"A/{n}.png" for n in range(1, 5)])
    curating, hour = FakeCurating(catalog), Hour()

    async def run() -> None:
        curating.answers = {"A/1.png": [WAITS]}
        queue = new_queue(
            catalog,
            curating,
            at_once=lambda: 1,
            wikiart=hour,
        )
        curating.gate, curating.held = asyncio.Event(), {"A/3.png"}
        await queue.start()
        await queue.start_run()
        await settled(lambda: curating.running == 1 and len(curating.started) == 3)
        assert queue.status()["wikiart"]["works"] == 1
        hour.now = 60
        # It may be looking for a work already, which has to know the new time too.
        await queue.current()
        curating.gate.set()
        await settled(lambda: queue.status()["counts"]["curated"] == 4)
        assert queue.status()["wikiart"] is None
        await queue.close()

    asyncio.run(run())

    started = [path.removesuffix(".png") for path in curating.started]
    assert started == ["A/1", "A/2", "A/3", "A/1", "A/4"]


def test_when_wikiart_still_cannot_be_asked_no_waiting_work_starts(
    tmp_path: Path,
) -> None:
    catalog = art_catalog(tmp_path, ["A/1.png", "A/2.png", "A/3.png"])
    curating, hour = FakeCurating(catalog), Hour()

    async def run() -> None:
        curating.answers = {f"A/{n}.png": [WAITS] for n in (1, 2, 3)}
        hour.then_until = 120

        queue = new_queue(
            catalog,
            curating,
            at_once=lambda: 1,
            wikiart=hour,
        )
        await queue.start()
        await queue.start_run()
        await settled(lambda: (queue.status()["wikiart"] or {}).get("works") == 3)
        hour.now = 60
        queue.notice()
        await settled(lambda: bool(hour.tried))
        await asyncio.sleep(0.05)  # To show that none starts.
        assert queue.status()["wikiart"]["works"] == 3
        await queue.close()

    asyncio.run(run())

    assert hour.tried == [60]
    assert len(curating.started) == 3


def test_a_pause_while_it_tries_wikiart_starts_no_work(tmp_path: Path) -> None:
    catalog = art_catalog(tmp_path, ["A/1.png"])
    curating, hour = FakeCurating(catalog), Hour()

    async def run() -> None:
        curating.answers = {"A/1.png": [WAITS]}
        queue = new_queue(catalog, curating, wikiart=hour)
        hour.gate = asyncio.Event()
        await queue.start()
        await queue.start_run()
        await settled(lambda: queue.status()["wikiart"] is not None)
        hour.now = 60
        queue.notice()
        await settled(lambda: bool(hour.tried))
        assert (await queue.pause())["state"] == "paused"
        hour.gate.set()
        await asyncio.sleep(0.05)  # To show that none starts.
        assert queue.status()["state"] == "paused"
        await queue.close()

    asyncio.run(run())

    assert curating.started == ["A/1.png"]
