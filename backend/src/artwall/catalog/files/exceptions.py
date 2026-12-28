"""Why a picture cannot be added to the catalog."""

from __future__ import annotations


class AlreadyThereError(Exception):
    """A work on the wall is this very file."""

    def __init__(self, artwork_id: str) -> None:
        super().__init__(artwork_id)
        self.artwork_id = artwork_id


class KnownOtherwiseError(Exception):
    """The work of this file went missing, or a missing one is gone, since the user
    filled in the form."""


class KindNotChosenError(Exception):
    """No folder around the picture says what it is, and neither did the user."""


class HoldsNotChosenError(Exception):
    """Nor did the user say what the new or empty folder holds that the picture is in."""
