"""The exception types of asking a source."""

from __future__ import annotations

import math
import time
from typing import Literal

SourcePart = Literal["address", "key", "results", "mapping", "busy"]


class SourceError(Exception):
    """A source could not be searched. The message is for the user."""

    def __init__(
        self, part: SourcePart, message: str, *, temporary: bool = False
    ) -> None:
        super().__init__(message)
        self.part = part
        """The part of the settings that is most likely wrong."""
        self.temporary = temporary
        """Whether it only did not answer for now, so that asking again can help."""


class SourceRefusesError(SourceError):
    """The server lets Artwall have nothing, whatever it is asked for."""


class SourceBusyError(SourceError):
    """The source asked Artwall to wait."""

    def __init__(self, name: str, seconds: float) -> None:
        message = f"{name} is busy. Try again in {_duration(seconds)}."
        super().__init__("busy", message, temporary=True)
        self.seconds = seconds


class SourceSpentError(SourceBusyError):
    """The source was asked as often as it allows in an hour."""

    def __init__(self, name: str, again_at: float, what: str = "be asked") -> None:
        super().__init__(name, max(1.0, again_at - time.time()))
        self.again_at = again_at
        """When it can be asked again, in seconds since 1970."""
        self.text = f"{name} can {what} again at {{time}}."
        """For the user, whose browser knows how to write the time."""


def _duration(seconds: float) -> str:
    """Return a wait in words, rounded up."""
    whole = max(1, math.ceil(seconds))
    if whole < 60:
        return "1 second" if whole == 1 else f"{whole} seconds"
    minutes = math.ceil(whole / 60)
    return "1 minute" if minutes == 1 else f"{minutes} minutes"
