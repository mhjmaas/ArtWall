"""Waiting for a database that is busy, for what has to be done sooner or later."""

from __future__ import annotations

import asyncio
import logging
import sqlite3
from collections.abc import Callable
from typing import TypeVar

from fastapi.concurrency import run_in_threadpool

logger = logging.getLogger(__name__)

T = TypeVar("T")

RETRY_SECONDS = 1.0
"""How long it waits before it tries again. The database was waited for already."""


async def once_free(work: Callable[[], T]) -> T:
    """Do something with a database in a thread, again and again until it is not busy.
    The work is one transaction, so that nothing of it is done when it fails. Whatever
    else goes wrong is raised."""
    while True:
        try:
            return await run_in_threadpool(work)
        except sqlite3.OperationalError:
            logger.exception("The catalog was busy, and is tried again")
            await asyncio.sleep(RETRY_SECONDS)
