"""The queue tells a model that is away from a work on which it always breaks, by asking
it."""

from __future__ import annotations

import asyncio
import time
from collections.abc import Collection, Hashable
from pathlib import Path

import pytest

from artwall.catalog.queue.progress import QueueProgress
from artwall.catalog.queue.store import CuratorQueueStore
from artwall.catalog.translating.can_ask import CanAsk
from artwall.catalog.translating.names.named import ListedKey
from artwall.catalog.translating.names.queue import TranslatingNames, add_names
from artwall.catalog.translating.orders import order_work
from artwall.catalog.translating.queue import Translating
from artwall.core.codes import told
from artwall.curator.curating.work import WorkResult
from artwall.curator.queue import runner
from artwall.curator.queue.blame import Blame
from artwall.curator.queue.model_wait import ModelWait
from artwall.curator.queue.runner import CuratorQueue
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


def waiting_for_the_model(
    tmp_path: Path, **options: object
) -> tuple[CuratorQueue, FakeCurating]:
    """A queue of two works, the first of which finds that the model is away."""
    catalog = art_catalog(tmp_path, ["A/1.png", "A/2.png"])
    lost = WorkResult("lost", told("model-lost"))
    curating = FakeCurating(catalog, answers={"A/1.png": [lost]})
    return new_queue(catalog, curating, at_once=lambda: 1, **options), curating


def test_it_goes_on_after_a_model_that_was_away_for_days(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """It asks once a minute, so a weekend is thousands of times. It never waits longer
    for an answer than any request may take."""
    monkeypatch.setattr(runner, "LOOK_SECONDS", 0)
    asked: list[float] = []

    async def answers(seconds: float) -> bool:
        asked.append(seconds)
        return len(asked) > 3_000

    async def run() -> None:
        queue, _ = waiting_for_the_model(
            tmp_path, answers=answers, answer_seconds=500.0, retry_seconds=0
        )
        await queue.start()
        await queue.start_run()
        await settled(lambda: queue.status()["counts"]["curated"] == 2, timeout=25)
        await queue.close()

    asyncio.run(run())

    assert asked[:6] == [15, 60, 120, 240, 480, 500]
    assert max(asked) == 500


@pytest.fixture
def rounds(monkeypatch: pytest.MonkeyPatch) -> list[int]:
    """One for each time that the queue counts what waits."""
    counted: list[int] = []
    progress = CuratorQueueStore.progress

    def counting(
        self: CuratorQueueStore, leave_out: Collection[str] = ()
    ) -> QueueProgress:
        counted.append(1)
        return progress(self, leave_out)

    monkeypatch.setattr(CuratorQueueStore, "progress", counting)
    return counted


def test_a_failure_that_comes_back_does_not_make_it_spin(
    tmp_path: Path, rounds: list[int], caplog: pytest.LogCaptureFixture
) -> None:
    """Whatever else happens in Artwall. A user who presses “Try again” does not wait for
    it, and neither does closing."""
    failing = [False]

    async def answers(seconds: float) -> bool:
        if failing[0]:
            raise ValueError("Damaged")
        return False

    async def run() -> None:
        queue, _ = waiting_for_the_model(tmp_path, answers=answers, retry_seconds=0.01)
        await queue.start()
        await queue.start_run()
        await settled(lambda: queue.status()["state"] == "lost")
        failing[0] = True
        await settled(lambda: "Damaged" in caplog.text)
        before = len(rounds)
        for _ in range(20):
            queue.notice()
            await asyncio.sleep(0.02)
        # Its first pause is a second.
        assert len(rounds) - before <= 1

        before = len(rounds)
        await queue.try_again()
        # That of the request itself, and that of the queue.
        await settled(lambda: len(rounds) - before >= 2, timeout=0.5)

        started = time.monotonic()
        await queue.close()
        assert time.monotonic() - started < 0.5

    asyncio.run(run())


def test_it_does_not_spin_when_it_is_paused_while_the_model_is_away(
    tmp_path: Path, rounds: list[int]
) -> None:
    """The time to ask again has come then, and nothing is asked."""

    async def run() -> None:
        queue, _ = waiting_for_the_model(tmp_path, retry_seconds=0.2)
        await queue.start()
        await queue.start_run()
        await settled(lambda: queue.status()["state"] == "lost")
        await queue.pause()
        await asyncio.sleep(0.3)
        before = len(rounds)
        await asyncio.sleep(0.5)  # To show that nothing happens.
        assert len(rounds) - before <= 1
        await queue.close()

    asyncio.run(run())


def test_only_what_still_waits_is_in_doubt() -> None:
    """Or an Artwall that runs for months would keep all that ever had no answer."""
    is_there = [False]
    waits = {"stays"}

    async def answers(seconds: float) -> bool:
        return is_there[0]

    async def waiting(things: Collection[Hashable]) -> set[Hashable]:
        return waits & set(things)

    async def run() -> None:
        blame = Blame(ModelWait(60.0), answers, waiting, 900.0)
        for one in ("stays", "stopped"):
            assert not await blame.is_on(one)
        is_there[0] = True
        assert await blame.is_back()
        is_there[0] = False

        assert await blame.is_on("stays")
        # It was asked for again since, so this is its first time.
        assert not await blame.is_on("stopped")

    asyncio.run(run())


def test_what_waits_is_told_for_all_that_the_queue_does(tmp_path: Path) -> None:
    catalog = art_catalog(tmp_path, ["A/1.png", "A/2.png"])
    first, second = (catalog.snapshot_page(2, 0).records[one].id for one in (0, 1))
    catalog.queue.add([first], "chosen")
    entry = ListedKey("tag", 1)
    with catalog.connect() as connection:
        order_work(connection, 1, "nl", CanAsk())
        add_names(connection, "nl", [entry], 1)
    names = TranslatingNames("nl", (entry, ListedKey("tag", 2)))
    things = [
        first,
        second,
        Translating(1, "nl", first),
        Translating(2, "nl", second),
        names,
        TranslatingNames("nl", (ListedKey("tag", 2),)),
    ]

    assert catalog.queue.those_waiting(things) == {first, things[2], names}
