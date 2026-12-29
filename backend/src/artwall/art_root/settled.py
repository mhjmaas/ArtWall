"""Whether the time of a file can be trusted to tell that it did not change."""

from __future__ import annotations

# Longer than the steps in which any filesystem keeps times, with room for a file
# server whose clock is off and for the time between reading a file and publishing.
SETTLED_AFTER_SECONDS = 3600


def is_settled(modified_at: float, scanned_at: float | None) -> bool:
    """Tell whether a file was scanned long enough after it was last changed.

    A file that changes again right after it was read can keep its modified time,
    because some file servers keep times in steps of seconds.
    """
    return scanned_at is not None and modified_at < scanned_at - SETTLED_AFTER_SECONDS
