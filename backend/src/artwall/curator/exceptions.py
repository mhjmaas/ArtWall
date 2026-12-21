"""The exception types of the Curator."""

from __future__ import annotations


class NoModelError(Exception):
    """There is no model to run a task on."""


class ToolProblemError(Exception):
    """What the model asked a tool for cannot be done. It is told why, and can try
    something else."""

    def __init__(self, doing: str, message: str) -> None:
        super().__init__(message)
        self.step = f"Could not {doing}: {message}"


class NoArtworkError(LookupError):
    """There is no such artwork."""


class AlreadyCuratingError(Exception):
    """The Curator is curating this artwork already."""
