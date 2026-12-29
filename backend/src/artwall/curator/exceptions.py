"""The exception types of the Curator."""

from __future__ import annotations

from artwall.curator.situations import Situation
from artwall.curator.steps import CouldNot, Step, Why


class NoModelError(Exception):
    """There is no model to run a task on."""


class ToolProblemError(Exception):
    """The model did not get what it asked a tool for. The message tells it why, so that
    it can try something else, and the step tells users."""

    def __init__(
        self, step: Step, message: str, situation: Situation | None = None
    ) -> None:
        """Take a situation for which a task can have advice, if there is one."""
        super().__init__(message)
        self.step = step
        self.situation = situation


class CouldNotError(ToolProblemError):
    """What the model asked for cannot be done, and users hear why too."""

    def __init__(
        self, could_not: CouldNot, why: Why, situation: Situation | None = None
    ) -> None:
        super().__init__(could_not(why), why.text, situation)


class RefusedError(ToolProblemError):
    """The model got something wrong, which Artwall told it to correct. The message
    is for the model alone, so users get a step in their own words. The Curator's log
    has both."""


class NoArtworkError(LookupError):
    """There is no such artwork."""


class HiddenSinceError(Exception):
    """A user hid something from the Curator that its model was told already."""


class AlreadyCuratingError(Exception):
    """The Curator is curating this artwork already."""
