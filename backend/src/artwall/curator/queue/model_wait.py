"""Waiting for a model that does not answer, and trying it again."""

from __future__ import annotations

import time


class ModelWait:
    """Since when the model does not answer, and when to try it again."""

    def __init__(self, retry_seconds: float) -> None:
        self._retry_seconds = retry_seconds
        self._since: float | None = None
        self._retry_at: float | None = None

    @property
    def lost(self) -> bool:
        """Tell whether the model does not answer."""
        return self._since is not None

    def no_answer(self) -> None:
        """A work found that the model does not answer: wait before trying again."""
        now = time.monotonic()
        self._since = self._since or now
        self._retry_at = now + self._retry_seconds

    def answered(self, started: float) -> None:
        """A work that started then ended without such a problem. Only a work that
        started since the model stopped answering tells that it answers again."""
        if self._since is None or started > self._since:
            self._since = self._retry_at = None

    def try_now(self) -> None:
        """Try the model again at once."""
        self._retry_at = None

    def waits(self) -> bool:
        """Tell whether it is too early to try again."""
        return self._retry_at is not None and time.monotonic() < self._retry_at

    def seconds_left(self) -> float | None:
        """Return how long until it tries again, or None when it does not wait."""
        if self._retry_at is None:
            return None
        return max(0.0, self._retry_at - time.monotonic())
