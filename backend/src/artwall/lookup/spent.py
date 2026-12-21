"""Telling that a source was asked as often as it allows in an hour."""

from __future__ import annotations

import time

from artwall.lookup.client import SourceBusyError, SourceError


class SourceSpentError(SourceBusyError):
    """The source was asked as often as it allows in an hour."""

    def __init__(self, name: str, again_at: float, what: str = "be asked") -> None:
        super().__init__(name, max(1.0, again_at - time.time()))
        self.again_at = again_at
        """When it can be asked again, in seconds since 1970."""
        self.text = f"{name} can {what} again at {{time}}."
        """For the user, whose browser knows how to write the time."""


def told(error: SourceError) -> str | dict[str, object]:
    """Return what to tell the user: words, or words with a time to fill in."""
    if isinstance(error, SourceSpentError):
        return {"text": error.text, "time": error.again_at}
    return str(error)
