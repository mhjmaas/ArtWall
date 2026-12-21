"""Turns for tasks, as many at the same time as the user chose."""

from __future__ import annotations

import asyncio

from artwall.curator.at_once import AtOnce


def test_a_turn_given_to_a_task_that_stops_goes_to_the_next() -> None:
    async def scenario() -> list[str]:
        at_once = AtOnce()
        ran: list[str] = []
        holding = asyncio.Event()
        stops: list[asyncio.Task[None]] = []

        async def hold() -> None:
            async with at_once.turn(1):
                holding.set()
                await asyncio.sleep(0.01)
            # Its turn went to the next task, which stops before it runs.
            stops[0].cancel()

        async def run(name: str) -> None:
            async with at_once.turn(1):
                ran.append(name)

        first = asyncio.create_task(hold())
        await holding.wait()
        stopping = asyncio.create_task(run("stopping"))
        stops.append(stopping)
        waiting = asyncio.create_task(run("waiting"))
        await asyncio.sleep(0)
        await first
        await asyncio.gather(stopping, return_exceptions=True)
        await asyncio.wait_for(waiting, 1)
        return ran

    assert asyncio.run(scenario()) == ["waiting"]
