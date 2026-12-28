"""Stopping what a user asked for once they have left, so that a source is free for
what they ask next."""

from __future__ import annotations

import asyncio
from collections.abc import Coroutine
from typing import Any, TypeVar

from fastapi import Request

from artwall.core.codes import refused

T = TypeVar("T")

_LEFT = 499
"""The status that servers use for this. Nobody receives it."""


async def unless_left(request: Request, work: Coroutine[Any, Any, T]) -> T:
    """Do the work of a request, and stop it when the browser closes the request.

    The body of the request must have been read. The work is over when this returns or
    raises, so its turn to ask the source is free again.
    """
    working = asyncio.create_task(work)
    leaving = asyncio.create_task(_left(request))
    try:
        await asyncio.wait((working, leaving), return_when=asyncio.FIRST_COMPLETED)
        if not working.done():
            working.cancel()
            await asyncio.wait((working,))
            raise refused(_LEFT, "request-left")
        return working.result()
    finally:
        # Also when Artwall stops meanwhile.
        working.cancel()
        leaving.cancel()


async def _left(request: Request) -> None:
    """Wait until the browser has closed the request."""
    while (await request.receive())["type"] != "http.disconnect":
        pass
