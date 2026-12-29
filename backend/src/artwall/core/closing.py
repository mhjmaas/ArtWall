"""Closing the parts of Artwall as it stops."""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from inspect import isawaitable

logger = logging.getLogger(__name__)


async def close_each(*closings: Callable[[], Awaitable[None] | None]) -> None:
    """Close every part in this order, whatever goes wrong with one of them."""
    for close in closings:
        try:
            closed = close()
            if isawaitable(closed):
                await closed
        except Exception:  # Each part can fail in its own way.
            name = getattr(close, "__qualname__", repr(close))
            logger.exception("A part of Artwall could not be closed: %s", name)
