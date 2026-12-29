"""What can be wrong with what is asked of the catalog."""

from __future__ import annotations


class AfterNotOnWallError(ValueError):
    """Raised when a page cannot start after an artwork, because that hangs nowhere, or
    can hang in several places."""
