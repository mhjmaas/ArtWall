"""What the Frames raise when something is wrong."""

from __future__ import annotations

from typing import Literal

from artwall.sending.sender import SendError

ProblemKind = Literal[
    "nothing",
    "not-frame",
    "twice",
    "asleep",
    "denied",
    "unanswered",
    "no-art-mode",
    "stopped",
    "silent",
    "other-tv",
    "forgotten",
    "refused",
    "slow",
    "not-shown",
    "not-deleted",
    "unreadable",
    "no-works",
]


class FrameProblem(SendError):
    """A Frame did not do what was asked. The words are for the user."""

    def __init__(self, kind: ProblemKind, title: str, advice: str) -> None:
        super().__init__(title, advice, kind)


class FrameNotFoundError(LookupError):
    """There is no Frame with this ID."""


class DuplicateFrameNameError(ValueError):
    """Two Frames cannot have the same name."""


class UnreadableFramesError(Exception):
    """The file cannot be read. It is left as it is, because it may have tokens."""
