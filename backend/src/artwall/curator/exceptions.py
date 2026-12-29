"""The exception types of the Curator."""

from __future__ import annotations

from artwall.curator.situations import Situation


class NoModelError(Exception):
    """There is no model to run a task on."""


# What a user is told who asks the Curator for work without a model.
NO_MODEL = "Connect the Curator’s model first."


class ToolProblemError(Exception):
    """What the model asked a tool for cannot be done. It is told why, and can try
    something else. A task can have advice for the situation, if one is given."""

    def __init__(
        self, doing: str, message: str, situation: Situation | None = None
    ) -> None:
        super().__init__(message)
        self.step = f"Could not {doing}: {message}"
        self.situation = situation


class RefusedError(ToolProblemError):
    """The model got something wrong, which Artwall told it to correct. The message
    is for the model alone, so users get a step in their own words. The Curator's log
    has both."""

    def __init__(self, step: str, message: str) -> None:
        super().__init__("", message)
        self.step = step


# What users hear when the model asks for something that does not exist.
NOT_THERE = "Asked for something that is not there, and tries another way"
NOT_ACCEPTED = "The details did not pass Artwall’s check, so the Curator corrects them"


class NoArtworkError(LookupError):
    """There is no such artwork."""


class HiddenSinceError(Exception):
    """A user hid something from the Curator that its model was told already."""


class AlreadyCuratingError(Exception):
    """The Curator is curating this artwork already."""
