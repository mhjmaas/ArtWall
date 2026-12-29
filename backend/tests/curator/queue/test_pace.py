"""How long the Curator says that a work takes, which leaves out the time that it
stood still, such as a pause or until a user marks the next folder."""

from __future__ import annotations

import asyncio
import time
from collections.abc import Collection, Hashable
from pathlib import Path

import pytest

from artwall.curator.queue import pace
from artwall.curator.queue.blame import Blame
from artwall.curator.queue.model_wait import ModelWait
from artwall.curator.queue.now import Now
from support.queue_runs import FakeCurating, art_catalog, new_queue, record, settled

A_NIGHT = 8 * 60 * 60.0


class Clock:
    """The time as the pace reads it, which a test can move on."""

    def __init__(self) -> None:
        self._skipped = 0.0

    def skip(self, seconds: float) -> None:
        self._skipped += seconds

    def monotonic(self) -> float:
        return time.monotonic() + self._skipped


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> Clock:
    clock = Clock()
    monkeypatch.setattr(pace, "time", clock)
    return clock


def test_a_pause_does_not_count_when_a_busy_work_ends_after_it_began(
    tmp_path: Path, clock: Clock
) -> None:
    catalog = art_catalog(tmp_path, [f"A/{n}.png" for n in range(1, 5)])
    curating = FakeCurating(catalog, held={"A/2.png"})

    async def run() -> None:
        curating.gate = asyncio.Event()
        queue = new_queue(catalog, curating, at_once=lambda: 1)
        await queue.start()
        await queue.start_run()
        await settled(lambda: curating.running == 1 and len(curating.started) == 2)
        assert (await queue.pause())["state"] == "pausing"
        curating.gate.set()
        await settled(lambda: queue.status()["state"] == "paused")

        clock.skip(A_NIGHT)
        await queue.go_on()
        await settled(lambda: queue.status()["state"] == "done")
        assert queue.status()["seconds_a_work"] < 60
        await queue.close()

    asyncio.run(run())


def test_the_time_without_works_to_curate_does_not_count(
    tmp_path: Path, clock: Clock
) -> None:
    catalog = art_catalog(tmp_path, ["A/1.png", "A/2.png"])
    curating = FakeCurating(catalog)

    async def run() -> None:
        queue = new_queue(catalog, curating, at_once=lambda: 1)
        await queue.start()
        await queue.start_run()
        await settled(lambda: queue.status()["state"] == "done")

        clock.skip(A_NIGHT)
        await queue.again(record("A/1.png").id)
        await settled(
            lambda: len(curating.started) == 3 and queue.status()["state"] == "done"
        )
        assert queue.status()["seconds_a_work"] < 60
        await queue.close()

    asyncio.run(run())


def test_works_at_the_same_time_share_their_time_also_after_a_break(
    clock: Clock,
) -> None:
    measured = pace.Pace()
    assert measured.seconds_a_work() is None

    for _ in range(2):
        measured.start("1")
        measured.start("2")
        clock.skip(30)
        for work in ("1", "2"):
            measured.count(work)
            measured.stop(work)
        assert measured.seconds_a_work() == pytest.approx(15, abs=1)
        clock.skip(A_NIGHT)


def test_a_try_that_has_to_be_done_again_takes_time_but_is_no_work(
    clock: Clock,
) -> None:
    measured = pace.Pace()
    for counts in (True, False, True):
        measured.start("1")
        clock.skip(30)
        if counts:
            measured.count("1")
        measured.stop("1")

    assert measured.seconds_a_work() == pytest.approx(45, abs=1)


def test_a_translation_is_said_to_take_a_quarter_until_there_was_one(
    clock: Clock,
) -> None:
    async def answers(seconds: float) -> bool:
        return True

    async def waiting(things: Collection[Hashable]) -> set[Hashable]:
        return set(things)

    wait = ModelWait(60.0)
    now = Now(None, wait, Blame(wait, answers, waiting, 900.0))
    assert now.seconds_to_translate() is None
    for one, (its_pace, seconds) in enumerate(
        ((now.pace, 40.0), (now.translating_pace, 6.0))
    ):
        its_pace.start(one)
        clock.skip(seconds)
        its_pace.count(one)
        its_pace.stop(one)

        told = now.seconds_to_translate()

        assert told == pytest.approx((10.0, 6.0)[one], abs=0.5)
