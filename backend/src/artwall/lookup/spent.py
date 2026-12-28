"""What a user hears of a source that could not be searched."""

from __future__ import annotations

from artwall.lookup.exceptions import SourceError, SourceSpentError


def told(error: SourceError) -> str | dict[str, object]:
    """Return what to tell the user: words, or words with a time to fill in."""
    if isinstance(error, SourceSpentError):
        return {"text": error.text, "time": error.again_at}
    return str(error)
