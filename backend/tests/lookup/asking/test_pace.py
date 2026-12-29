"""Taking turns to ask a source, seen through the pacer itself."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from itertools import pairwise

import pytest

from artwall.lookup.asking.pace import BusyError, Pacer, Priority
from artwall.lookup.sources.source import Limits


async def starts(
    pacer: Pacer,
    priorities: list[Priority],
    hold: float = 0.0,
    before: Callable[[], Awaitable[None]] | None = None,
) -> list[tuple[str, float]]:
    """Ask for turns in this order, and return who got one when, in that order."""
    loop = asyncio.get_running_loop()
    began = loop.time()
    got: list[tuple[str, float]] = []

    async def ask(name: str, priority: Priority) -> None:
        async with pacer.turn(priority):
            got.append((name, loop.time() - began))
            await asyncio.sleep(hold)

    tasks = []
    for number, priority in enumerate(priorities):
        tasks.append(asyncio.create_task(ask(f"{priority.name}{number}", priority)))
        await asyncio.sleep(0)
    if before:
        await before()
    await asyncio.gather(*tasks)
    return got


@pytest.mark.parametrize("per_minute", [600, 1_200, 4_800])
def test_turns_keep_to_the_requests_per_minute(per_minute: int) -> None:
    """The first goes at once, and each next one a minute's share later."""
    pacer = Pacer(Limits(per_minute=per_minute, at_once=1))
    got = asyncio.run(starts(pacer, [Priority.BY_HAND] * 4))
    spacing = 60 / per_minute
    for (_, earlier), (_, later) in pairwise(got):
        assert later - earlier >= spacing * 0.95


@pytest.mark.parametrize("at_once", [1, 2, 3])
def test_no_more_run_at_the_same_time_than_allowed(at_once: int) -> None:
    """Who comes later waits until one of them is done."""
    pacer = Pacer(Limits(per_minute=6_000, at_once=at_once))
    running = 0
    most = 0

    async def ask() -> None:
        nonlocal running, most
        async with pacer.turn(Priority.CURATOR):
            running += 1
            most = max(most, running)
            await asyncio.sleep(0.05)
            running -= 1

    async def all_of_them() -> None:
        await asyncio.gather(*(ask() for _ in range(6)))

    asyncio.run(all_of_them())
    assert most == at_once


def test_lookup_by_hand_goes_before_the_curator() -> None:
    """The user never waits behind the Curator's queue."""
    pacer = Pacer(Limits(per_minute=1_200, at_once=1))
    order = [Priority.CURATOR] * 4 + [Priority.BY_HAND]
    got = asyncio.run(starts(pacer, order))
    assert [name for name, _ in got] == [
        "CURATOR0",
        "BY_HAND4",
        "CURATOR1",
        "CURATOR2",
        "CURATOR3",
    ]


def test_user_hears_at_once_that_a_source_is_busy() -> None:
    """Only that source, and with how long it is."""

    async def run() -> None:
        busy = Pacer(Limits(per_minute=60, at_once=1))
        other = Pacer(Limits(per_minute=60, at_once=1))
        assert busy.busy(30) == pytest.approx(30, abs=0.1)
        with pytest.raises(BusyError) as raised:
            async with busy.turn(Priority.BY_HAND):
                pass
        assert raised.value.seconds == pytest.approx(30, abs=0.1)
        async with other.turn(Priority.BY_HAND):
            pass

    asyncio.run(run())


def test_curator_waits_until_the_source_is_ready() -> None:
    async def run() -> float:
        pacer = Pacer(Limits(per_minute=6_000, at_once=1))
        pacer.busy(0.3)
        loop = asyncio.get_running_loop()
        began = loop.time()
        async with pacer.turn(Priority.CURATOR):
            return loop.time() - began

    assert asyncio.run(run()) >= 0.29


def test_busy_without_retry_after_doubles_up_to_ten_minutes() -> None:
    """5 seconds, then 10, 20, and so on, and short again after an answer."""

    async def run() -> list[float]:
        pacer = Pacer(Limits(per_minute=60, at_once=1))
        waits = []
        for _ in range(9):
            waits.append(round(pacer.busy(None)))
        pacer.answered()
        waits.append(round(pacer.busy(None)))
        return waits

    assert asyncio.run(run()) == [5, 10, 20, 40, 80, 160, 320, 600, 600, 5]


def test_retry_after_is_followed() -> None:
    async def run() -> float:
        pacer = Pacer(Limits(per_minute=60, at_once=1))
        pacer.busy(None)
        return pacer.busy(120)

    assert asyncio.run(run()) == pytest.approx(120, abs=0.1)


def test_a_user_who_gives_up_leaves_the_queue() -> None:
    """The next one does not wait for somebody who is gone."""

    async def run() -> list[str]:
        pacer = Pacer(Limits(per_minute=6_000, at_once=1))
        order: list[str] = []

        async def ask(name: str) -> None:
            async with pacer.turn(Priority.BY_HAND):
                order.append(name)
                await asyncio.sleep(0.05)

        first = asyncio.create_task(ask("first"))
        await asyncio.sleep(0)
        gone = asyncio.create_task(ask("gone"))
        last = asyncio.create_task(ask("last"))
        await asyncio.sleep(0.01)
        gone.cancel()
        await asyncio.gather(first, last, return_exceptions=True)
        return order

    assert asyncio.run(run()) == ["first", "last"]


def test_a_turn_that_is_cancelled_goes_to_the_next() -> None:
    """Also when several leave at the same time, whether they had a turn or not."""

    async def run() -> None:
        pacer = Pacer(Limits(per_minute=600_000, at_once=2))

        async def ask() -> None:
            async with pacer.turn(Priority.BY_HAND):
                await asyncio.sleep(60)

        leaving = [asyncio.create_task(ask()) for _ in range(6)]
        await asyncio.sleep(0.01)
        for _ in range(2):  # A second time while they clean up.
            for task in leaving:
                task.cancel()
            await asyncio.sleep(0)
        await asyncio.wait(leaving)
        async with (
            asyncio.timeout(2),
            pacer.turn(Priority.BY_HAND),
            pacer.turn(Priority.BY_HAND),
        ):
            pass

    asyncio.run(run())
