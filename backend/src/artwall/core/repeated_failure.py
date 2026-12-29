"""Telling in the log of a failure that can come back every time that something is tried
again, without filling the log with it."""

from __future__ import annotations

import logging
from time import monotonic

AGAIN_SECONDS = 3600.0
"""The same failure is told again after this long."""


class RepeatedFailure:
    """Tells what goes wrong with one thing that is tried again and again."""

    def __init__(self, logger: logging.Logger, message: str) -> None:
        self._logger = logger
        self._message = message
        self._told_at: dict[object, float] = {}

    def tell(self, error: Exception) -> None:
        """Log a failure with its traceback, but the same one only once in a while."""
        now = monotonic()
        kind = _kind_of(error)
        told_at = self._told_at.get(kind)
        if told_at is None or now - told_at >= AGAIN_SECONDS:
            self._told_at[kind] = now
            self._logger.error(self._message, exc_info=error)


def _kind_of(error: Exception) -> object:
    """Return the same for two failures of one kind at one place. Their words can name a
    work, so those tell nothing."""
    traceback = error.__traceback__
    while traceback is not None and traceback.tb_next is not None:
        traceback = traceback.tb_next
    place = traceback and (traceback.tb_frame.f_code, traceback.tb_lineno)
    return type(error), getattr(error, "sqlite_errorcode", None), place
