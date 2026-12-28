"""The exception types of the Curator."""

from __future__ import annotations

from artwall.curator.situations import Situation
from artwall.curator.steps import CouldNot, Step, Why


class NoModelError(Exception):
    """There is no model to run a task on."""


# What a user is told who asks the Curator for work without a model.
NO_MODEL = "Connect the Curator’s model first."


class ToolProblemError(Exception):
    """What the model asked a tool for cannot be done. It is told why, and can try
    something else. A task can have advice for the situation, if one is given."""

    def __init__(
        self, could_not: CouldNot, why: Why, situation: Situation | None = None
    ) -> None:
        super().__init__(why.text)
        self.step = could_not(why)
        self.situation = situation


class RefusedError(ToolProblemError):
    """The model got something wrong, which Artwall told it to correct. The message
    is for the model alone, so users get a step in their own words. The Curator's log
    has both."""

    def __init__(self, step: Step, message: str) -> None:
        # Not that of ToolProblemError, whose step tells the same as the message.
        Exception.__init__(self, message)
        self.step = step
        self.situation = None


class NoArtworkError(LookupError):
    """There is no such artwork."""


class AlreadyCuratingError(Exception):
    """The Curator is curating this artwork already."""
