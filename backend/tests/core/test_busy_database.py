"""What waits for a database that is busy or whose disk fails, and what does not."""

from __future__ import annotations

import asyncio
import errno
import logging
import sqlite3
from collections.abc import Callable
from copy import copy

import pytest

from artwall.core import busy_database, repeated_failure
from artwall.core.busy_database import once_free
from support.busy_catalog import failing_with

CAN_PASS = {
    "busy": failing_with(sqlite3.SQLITE_BUSY),
    "locked by another connection": failing_with(sqlite3.SQLITE_BUSY_SNAPSHOT),
    "locked": failing_with(sqlite3.SQLITE_LOCKED),
    "full": failing_with(sqlite3.SQLITE_FULL),
    "read-only": failing_with(sqlite3.SQLITE_READONLY),
    "cannot be read": failing_with(sqlite3.SQLITE_IOERR_READ),
    "gone": failing_with(sqlite3.SQLITE_CANTOPEN),
    "its folder is gone": OSError(errno.ENXIO, "Device not configured"),
}


@pytest.fixture
def waits(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    """How long it waited each time, without waiting."""
    waited: list[float] = []
    real = asyncio.sleep

    async def sleep(seconds: float) -> None:
        waited.append(seconds)
        await real(0)

    monkeypatch.setattr(busy_database.asyncio, "sleep", sleep)
    return waited


def failing(error: Exception, times: int) -> Callable[[], str]:
    left = [copy(error) for _ in range(times)]

    def work() -> str:
        if left:
            raise left.pop()
        return "done"

    return work


@pytest.mark.parametrize("error", CAN_PASS.values(), ids=CAN_PASS)
def test_what_can_pass_is_tried_until_it_is_done(
    error: Exception, waits: list[float], caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO)

    assert asyncio.run(once_free(failing(error, 10))) == "done"

    assert waits == [1, 2, 4, 8, 16, 32, 60, 60, 60, 60]
    assert caplog.text.count("Traceback") == 1
    [first, last] = caplog.messages
    assert "is tried again" in first
    assert "after 10 tries" in last


@pytest.mark.parametrize(
    "error",
    [
        failing_with(sqlite3.SQLITE_ERROR),
        # One that no database gave has no code, whatever its words are.
        sqlite3.OperationalError("database is locked"),
        sqlite3.IntegrityError("UNIQUE constraint failed"),
        ValueError("Damaged"),
    ],
)
def test_a_fault_is_raised_at_once(error: Exception, waits: list[float]) -> None:
    with pytest.raises(type(error)):
        asyncio.run(once_free(failing(error, 1)))

    assert waits == []


def test_a_wrong_statement_is_a_fault(waits: list[float]) -> None:
    def work() -> None:
        sqlite3.connect(":memory:").execute("SELECT title FROM nowhere")

    with pytest.raises(sqlite3.OperationalError, match="nowhere"):
        asyncio.run(once_free(work))

    assert waits == []


def test_it_tells_again_once_in_a_while(
    waits: list[float],
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """An hour is 60 tries of a minute each."""
    now = [0.0]

    def clock() -> float:
        now[0] += 60
        return now[0]

    monkeypatch.setattr(repeated_failure, "monotonic", clock)

    asyncio.run(once_free(failing(failing_with(sqlite3.SQLITE_FULL), 150)))

    told = [one for one in caplog.records if one.levelno == logging.ERROR]
    assert len(told) == 3


def test_it_ends_at_once_when_it_is_cancelled() -> None:
    async def run() -> None:
        full = failing_with(sqlite3.SQLITE_FULL)
        waiting = asyncio.create_task(once_free(failing(full, 1_000)))
        await asyncio.sleep(0.1)
        waiting.cancel()
        async with asyncio.timeout(0.5):
            with pytest.raises(asyncio.CancelledError):
                await waiting

    asyncio.run(run())
