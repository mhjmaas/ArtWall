"""The queue tells a model that is away from a work on which it always breaks, by asking
it."""

from __future__ import annotations

import asyncio
from pathlib import Path

import pytest

from artwall.core.codes import told
from artwall.curator.curating.work import WorkResult
from support.queue_runs import FakeCurating, art_catalog, new_queue, settled


def test_without_an_answer_from_the_model_it_keeps_the_queue_and_tries_again(
    tmp_path: Path,
) -> None:
    """While it is away, only whether it is there is asked. The work that found out has
    no failed try by that."""
    catalog = art_catalog(tmp_path, ["A/1.png", "A/2.png"])
    lost = WorkResult("lost", told("model-lost"))
    curating = FakeCurating(catalog, answers={"A/1.png": [lost]})
    asked: list[float] = []
    is_there = asyncio.Event()

    async def answers(seconds: float) -> bool:
        asked.append(seconds)
        return is_there.is_set()

    async def run() -> None:
        queue = new_queue(
            catalog,
            curating,
            at_once=lambda: 1,
            retry_seconds=0.05,
            answers=answers,
        )
        await queue.start()
        await queue.start_run()
        await settled(lambda: queue.status()["state"] == "lost")
        assert queue.status()["retry_in"] in (0, 1)
        assert queue.status()["counts"]["waiting"] == 2

        # It asks again by itself, and gives a slow model longer each time.
        await settled(lambda: len(asked) >= 5)
        assert (curating.started, asked[:4]) == (["A/1.png"], [15, 60, 120, 240])
        assert queue.status()["state"] == "lost"
        is_there.set()
        await settled(lambda: queue.status()["state"] == "done")
        await queue.close()

    asyncio.run(run())

    assert curating.started == ["A/1.png", "A/1.png", "A/2.png"]


@pytest.mark.parametrize("at_once", [1, 2])
def test_a_work_on_which_the_model_always_breaks_holds_up_no_other(
    tmp_path: Path, at_once: int
) -> None:
    """It is told from a model that is away, for which the queue would wait."""
    catalog = art_catalog(tmp_path, ["A/1.png", "A/2.png", "A/3.png"])
    lost = WorkResult("lost", told("model-lost"))
    curating = FakeCurating(catalog, answers={"A/1.png": [lost] * 5})
    states = set()

    async def is_there(seconds: float) -> bool:
        return True

    async def run() -> None:
        queue = new_queue(catalog, curating, at_once=lambda: at_once, answers=is_there)
        await queue.start()
        await queue.start_run()

        def done() -> bool:
            states.add(queue.status()["state"])
            return "done" in states

        await settled(done)
        await queue.close()

    asyncio.run(run())

    assert states == {"working", "done"}
    assert curating.started.count("A/1.png") == 3
    counts = catalog.queue.progress().counts
    assert (counts["curated"], counts["unable-to-match"]) == (2, 1)
