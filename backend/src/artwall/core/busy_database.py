"""Waiting for a database that is busy or whose disk fails, for what has to be done
sooner or later."""

from __future__ import annotations

import asyncio
import logging
import sqlite3
from collections.abc import Callable
from typing import TypeVar

from fastapi.concurrency import run_in_threadpool

from artwall.core.repeated_failure import RepeatedFailure

logger = logging.getLogger(__name__)

T = TypeVar("T")

RETRY_SECONDS = 1.0
"""How long it waits before it tries again, and twice as long each next time. The
database was waited for already."""
MOST_RETRY_SECONDS = 60.0

_BUSY = {sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED, sqlite3.SQLITE_PROTOCOL}
_OF_THE_DISK = {
    sqlite3.SQLITE_FULL,
    sqlite3.SQLITE_READONLY,
    sqlite3.SQLITE_IOERR,
    sqlite3.SQLITE_CANTOPEN,
    sqlite3.SQLITE_PERM,
}


def is_busy(error: Exception) -> bool:
    """Tell whether another connection had the database."""
    return _code_of(error) in _BUSY


def can_pass(error: Exception) -> bool:
    """Tell whether the same can work later: the database is busy, or its disk is full,
    read-only, or not there. Anything else, such as a wrong statement, is a fault that
    trying again does not solve."""
    return _code_of(error) in _BUSY | _OF_THE_DISK or isinstance(error, OSError)


def _code_of(error: Exception) -> int | None:
    """Return the code of SQLite, without what it adds in the higher bits."""
    code = getattr(error, "sqlite_errorcode", None)
    return code & 0xFF if isinstance(code, int) else None


async def once_free(work: Callable[[], T]) -> T:
    """Do something with a database in a thread, again and again as long as what goes
    wrong can pass. The work is one transaction, so that nothing of it is done when it
    fails. Whatever else goes wrong is raised.

    While a disk is full or gone this waits too: what somebody waits to have kept is not
    kept anywhere else. Cancelling ends the wait at once."""
    failure = RepeatedFailure(logger, "The catalog cannot be used, and is tried again")
    tries = 0
    seconds = RETRY_SECONDS
    while True:
        try:
            done = await run_in_threadpool(work)
        except Exception as error:
            if not can_pass(error):
                raise
            failure.tell(error)
        else:
            if tries:
                logger.info("The catalog can be used again, after %d tries", tries)
            return done
        tries += 1
        await asyncio.sleep(seconds)
        seconds = min(2 * seconds, MOST_RETRY_SECONDS)
