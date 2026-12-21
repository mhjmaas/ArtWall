"""What keeps Artwall from starting."""

from __future__ import annotations


class StartError(RuntimeError):
    """Artwall cannot start. The message is for the user, and tells what to do."""
