"""The exception types of asking a source."""

from __future__ import annotations

import math
import time
from typing import Literal

from artwall.core.codes import ToldCode, ToldError, told

SourcePart = Literal["address", "key", "results", "mapping", "busy"]


class SourceError(ToldError):
    """A source could not be searched. The reason is for the user, and the message says
    the same in English to the log and the Curator's model."""

    def __init__(
        self,
        part: SourcePart,
        reason: ToldCode,
        message: str,
        *,
        temporary: bool = False,
    ) -> None:
        super().__init__(reason, message)
        self.part = part
        """The part of the settings that is most likely wrong."""
        self.temporary = temporary
        """Whether it only did not answer for now, so that asking again can help."""


class SourceRefusesError(SourceError):
    """The server lets Artwall have nothing, whatever it is asked for."""


class SourceBusyError(SourceError):
    """The source asked Artwall to wait."""

    def __init__(
        self, name: str, seconds: float, reason: ToldCode | None = None
    ) -> None:
        """Take a reason that says more than that the source is busy, if any."""
        whole = max(1, math.ceil(seconds))
        super().__init__(
            "busy",
            reason or told("source-busy", source=name, seconds=whole),
            f"{name} is busy. Try again in {_duration(whole)}.",
            temporary=True,
        )
        self.seconds = seconds


class SourceSpentError(SourceBusyError):
    """The source was asked as often as it allows in an hour."""

    def __init__(
        self, name: str, again_at: float, *, checking_keys: bool = False
    ) -> None:
        reason = (
            told("keys-checks-spent", source=name, again_at=again_at)
            if checking_keys
            else told("source-spent", source=name, again_at=again_at)
        )
        super().__init__(name, max(1.0, again_at - time.time()), reason)
        self.again_at = again_at
        """When it can be asked again, in seconds since 1970."""


def _duration(seconds: int) -> str:
    """Return a wait in words, rounded up."""
    if seconds < 60:
        return "1 second" if seconds == 1 else f"{seconds} seconds"
    minutes = math.ceil(seconds / 60)
    return "1 minute" if minutes == 1 else f"{minutes} minutes"
