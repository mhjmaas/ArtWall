"""The exception types of the Curator."""

from __future__ import annotations


class NoModelError(Exception):
    """There is no model to run a task on."""


# What a user is told who asks the Curator for work without a model.
NO_MODEL = "Connect the Curator’s model first."


class ToolProblemError(Exception):
    """What the model asked a tool for cannot be done. It is told why, and can try
    something else."""

    def __init__(self, doing: str, message: str) -> None:
        super().__init__(message)
        self.step = f"Could not {doing}: {message}"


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
WIKIART_LAST = "Wanted to ask WikiArt, which comes after the other sources"
WIKIPEDIA_LAST = "Wanted to ask Wikipedia, which comes after the other sources"
WEB_LAST = "Wanted to search the web, which comes after the sources"


class NoArtworkError(LookupError):
    """There is no such artwork."""


class AlreadyCuratingError(Exception):
    """The Curator is curating this artwork already."""
