"""Work at a limited rate that fails: what is done again, and how soon."""

from __future__ import annotations

import asyncio
import sqlite3
from contextlib import suppress

import pytest

from artwall.core.limited_rate import LimitedRate
from support.busy_catalog import failing_with


def tries_of(error: Exception, times: int, during: float) -> int:
    """Return how often work that is owed was tried."""
    tries: list[int] = []

    async def work() -> None:
        tries.append(1)
        if len(tries) <= times:
            raise error

    async def run() -> None:
        rate = LimitedRate(work, 0.01, is_owed=True)
        rate.ask()
        await asyncio.sleep(during)
        with suppress(Exception):  # The last try is that of flush().
            await rate.flush()

    asyncio.run(run())
    return len(tries)


def test_what_can_pass_is_done_again(caplog: pytest.LogCaptureFixture) -> None:
    assert tries_of(failing_with(sqlite3.SQLITE_BUSY), 3, during=0.5) == 4
    assert caplog.text.count("Traceback") == 1


def test_it_waits_longer_each_time() -> None:
    """After 0.02, 0.04, and 0.08 seconds, and so on, or it would be some 30 times."""
    full = failing_with(sqlite3.SQLITE_FULL)

    assert 3 <= tries_of(full, 1_000, during=0.3) <= 6


def test_a_fault_waits_until_it_is_asked_for_again() -> None:
    assert tries_of(ValueError("Damaged"), 1_000, during=0.1) == 1
