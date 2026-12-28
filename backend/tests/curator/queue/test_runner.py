"""The Curator's queue as it runs: the order, works at the same time, pausing,
a model that does not answer, failures, and restarts. A fake does the curating, so
that these tests need no model."""

from __future__ import annotations

import asyncio
from pathlib import Path

import pytest

from artwall.core.codes import told
from artwall.curator.curating.work import WorkResult
from artwall.curator.exceptions import NoModelError
from artwall.curator.queue.runner import LOOK_SECONDS
from support.queue_runs import FakeCurating, art_catalog, new_queue, settled


def test_it_curates_the_whole_queue_in_order_as_many_at_once_as_chosen(
    tmp_path: Path,
) -> None:
    catalog = art_catalog(tmp_path, ["B/1.png", "A/2.png", "A/1.png", "C/1.png"])
    curating = FakeCurating(catalog)

    async def run() -> None:
        curating.gate = asyncio.Event()
        queue = new_queue(catalog, curating, at_once=lambda: 2)
        await queue.start()
        await queue.start_run()
        await settled(lambda: curating.running == 2)
        await asyncio.sleep(0.05)  # To show that no third one starts.
        curating.gate.set()
        await settled(lambda: queue.status()["counts"]["curated"] == 4)
        await queue.close()

    asyncio.run(run())

    assert curating.started == ["A/1.png", "A/2.png", "B/1.png", "C/1.png"]
    assert curating.most_running == 2


def test_pause_finishes_the_busy_works_and_stops_and_continue_goes_on(
    tmp_path: Path,
) -> None:
    catalog = art_catalog(tmp_path, [f"A/{n}.png" for n in range(1, 6)])
    curating = FakeCurating(catalog)

    async def run() -> None:
        curating.gate = asyncio.Event()
        queue = new_queue(catalog, curating)
        await queue.start()
        await queue.start_run()
        await settled(lambda: curating.running == 2)

        assert (await queue.pause())["state"] == "pausing"
        curating.gate.set()
        await settled(lambda: queue.status()["state"] == "paused")
        await asyncio.sleep(0.05)  # To show that nothing else starts.
        assert queue.status()["counts"] == {
            "curated": 2,
            "unable-to-match": 0,
            "checked-by-you": 0,
            "waiting": 3,
        }

        await queue.go_on()
        await settled(lambda: queue.status()["state"] == "done")
        await queue.close()

    asyncio.run(run())

    assert len(curating.started) == 5


def test_a_pause_holds_after_a_restart_and_no_work_is_done_twice(
    tmp_path: Path,
) -> None:
    catalog = art_catalog(tmp_path, [f"A/{n}.png" for n in range(1, 6)])
    curating = FakeCurating(catalog)

    async def first() -> None:
        curating.gate = asyncio.Event()
        queue = new_queue(catalog, curating)
        await queue.start()
        await queue.start_run()
        await settled(lambda: curating.running == 2)
        await queue.pause()
        await queue.close()

    async def after_restart() -> None:
        curating.gate = None
        queue = new_queue(catalog, curating)
        await queue.start()
        await settled(lambda: queue.status()["state"] == "paused")
        await queue.go_on()
        await settled(lambda: queue.status()["state"] == "done")
        await queue.close()

    asyncio.run(first())
    asyncio.run(after_restart())

    # The two that were busy when Artwall stopped ran again, as nothing was saved.
    assert curating.started == [f"A/{n}.png" for n in (1, 2, 1, 2, 3, 4, 5)]
    assert catalog.queue.progress().counts["curated"] == 5


def test_without_an_answer_from_the_model_it_keeps_the_queue_and_tries_again(
    tmp_path: Path,
) -> None:
    catalog = art_catalog(tmp_path, ["A/1.png", "A/2.png"])
    lost = WorkResult("lost", told("model-lost"))
    gate = asyncio.Event()
    curating = FakeCurating(catalog, answers={"A/1.png": [lost, lost]}, gate=gate)

    async def run() -> None:
        gate.set()
        queue = new_queue(catalog, curating, at_once=lambda: 1, retry_seconds=0.2)
        await queue.start()
        await queue.start_run()
        await settled(lambda: queue.status()["state"] == "lost")
        assert queue.status()["retry_in"] in (0, 1)
        assert queue.status()["counts"]["waiting"] == 2

        # It tries again by itself, and the model still does not answer.
        await settled(lambda: len(curating.started) == 2)
        # The next time it does, but only once the test has seen the queue until then.
        gate.clear()
        assert queue.status()["state"] == "lost"
        assert (await queue.try_again())["state"] == "lost"
        gate.set()
        # Sooner than it would look again by itself.
        await settled(
            lambda: queue.status()["state"] == "done", timeout=LOOK_SECONDS - 1
        )
        await queue.close()

    asyncio.run(run())

    assert curating.started == ["A/1.png", "A/1.png", "A/1.png", "A/2.png"]


def test_a_work_that_fails_three_times_is_unable_to_match_and_the_queue_goes_on(
    tmp_path: Path,
) -> None:
    catalog = art_catalog(tmp_path, ["A/1.png", "A/2.png"])
    slow = WorkResult("failed", told("stopped-by-time", seconds=600), "time")
    curating = FakeCurating(catalog, answers={"A/1.png": [slow] * 3})

    async def run() -> None:
        queue = new_queue(catalog, curating, at_once=lambda: 1)
        await queue.start()
        await queue.start_run()
        await settled(lambda: queue.status()["state"] == "done")
        [second, first] = queue.status()["finished"]
        assert (first["title"], first["status"]) == ("1", "unable-to-match")
        assert first["notes"] is None
        assert first["artwalls_notes"] == [told("gave-up-after-time")]
        assert (second["title"], second["status"]) == ("2", "curated")
        await queue.close()

    asyncio.run(run())

    assert curating.started == ["A/1.png"] * 3 + ["A/2.png"]


def test_a_failed_try_is_told_with_why_and_that_it_tries_again(tmp_path: Path) -> None:
    catalog = art_catalog(tmp_path, ["A/1.png"])
    slow = WorkResult("failed", told("stopped-by-time", seconds=600), "time")
    curating = FakeCurating(catalog, answers={"A/1.png": [slow]})

    async def run() -> None:
        curating.gate = asyncio.Event()
        queue = new_queue(catalog, curating)
        await queue.start()
        await queue.start_run()
        await settled(lambda: curating.running == 1)
        # So that the next try does not start yet.
        await queue.pause()
        curating.gate.set()
        await settled(lambda: queue.status()["state"] == "paused")
        [label] = queue.works()["works"].values()
        assert (label["running"], label["waiting"]) == (False, True)
        assert label["ended"] == {
            "result": "failed",
            "message": told("tries-again", why=told("stopped-by-time", seconds=600)),
        }
        await queue.close()

    asyncio.run(run())


def test_the_wall_follows_the_saves_at_a_limited_rate(tmp_path: Path) -> None:
    catalog = art_catalog(tmp_path, [f"A/{n}.png" for n in range(1, 9)])
    curating = FakeCurating(catalog)
    told: list[int] = []

    async def run() -> None:
        queue = new_queue(
            catalog,
            curating,
            on_changed=lambda: told.append(catalog.last_commit().snapshot),
            follow_seconds=30,
        )
        await queue.start()
        await queue.start_run()
        await settled(lambda: queue.status()["state"] == "done")
        assert len(told) == 1
        await queue.close()

    asyncio.run(run())

    # The last saves are told as Artwall stops.
    assert len(told) == 2
    assert catalog.last_commit().snapshot == told[-1]


def test_it_tells_what_it_does_now_and_how_long_it_takes(tmp_path: Path) -> None:
    catalog = art_catalog(tmp_path, [f"A/{n}.png" for n in range(1, 6)])
    curating = FakeCurating(catalog, held={"A/3.png"})

    async def run() -> None:
        curating.gate = asyncio.Event()
        queue = new_queue(catalog, curating, at_once=lambda: 1)
        await queue.start()
        await queue.start_run()
        await settled(lambda: curating.running == 1 and len(curating.started) == 3)
        status = queue.status()
        [busy] = status["busy"]
        assert (busy["title"], busy["steps"]) == (
            "3",
            [{"told": told("details-read", title="3"), "failed": False}],
        )
        assert busy["doing"] == {
            "told": told("comparing-with-artist", artist="Klee"),
            "done": 3,
            "of": 20,
        }
        assert busy["minutes"] == 0
        assert status["state"] == "working"
        assert (status["done"], status["of"]) == (2, 5)
        assert status["seconds_a_work"] is not None
        assert status["seconds_left"] == round(status["seconds_a_work"] * 3)
        curating.gate.set()
        await queue.close()

    asyncio.run(run())


def test_without_a_model_it_keeps_the_queue_until_one_is_connected(
    tmp_path: Path,
) -> None:
    catalog = art_catalog(tmp_path, ["A/1.png"])
    curating = FakeCurating(catalog)
    connected = [True]

    async def run() -> None:
        queue = new_queue(catalog, curating, connected=lambda: connected[0])
        await queue.start()
        await queue.pause()
        await queue.start_run()
        connected[0] = False
        await queue.go_on()
        assert queue.status()["state"] == "no-model"
        with pytest.raises(NoModelError):
            await queue.start_run()
        await asyncio.sleep(0.05)  # To show that it does not start.
        assert curating.started == []

        connected[0] = True
        queue.notice()
        await settled(lambda: queue.status()["state"] == "done")
        await queue.close()

    asyncio.run(run())


def test_a_work_that_ends_well_after_the_model_stopped_answering_keeps_the_wait(
    tmp_path: Path,
) -> None:
    catalog = art_catalog(tmp_path, ["A/1.png", "A/2.png", "A/3.png"])
    lost = WorkResult("lost", told("model-lost"))
    curating = FakeCurating(catalog, answers={"A/1.png": [lost]}, held={"A/2.png"})

    async def run() -> None:
        curating.gate = asyncio.Event()
        queue = new_queue(catalog, curating, retry_seconds=60)
        await queue.start()
        await queue.start_run()
        await settled(lambda: queue.status()["state"] == "lost")
        # A work that started before the model stopped answering ends well.
        curating.gate.set()
        await settled(lambda: queue.status()["counts"]["curated"] == 1)
        await asyncio.sleep(0.05)  # To show that nothing else starts.
        assert curating.started == ["A/1.png", "A/2.png"]
        assert queue.status()["state"] == "lost"
        await queue.close()

    asyncio.run(run())
