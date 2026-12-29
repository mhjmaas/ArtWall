"""What the Frames raise when something is wrong."""

from __future__ import annotations

from artwall.core.codes import ToldError
from artwall.sending.sender import SendError


class FrameProblem(SendError):
    """A Frame did not do what was asked."""


class FrameNotFoundError(LookupError):
    """There is no Frame with this ID."""


class DuplicateFrameNameError(ValueError):
    """Two Frames cannot have the same name."""


class UnreadableFramesError(ToldError):
    """The file cannot be read. It is left as it is, because it may have tokens."""
