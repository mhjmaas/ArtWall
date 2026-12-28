"""Why the lists cannot be changed as a user asked."""

from __future__ import annotations

from artwall.artworks.starter_lists import ListName


class EntryExistsError(ValueError):
    """Raised for a name that a list shows already, in some spelling."""

    def __init__(self, list_name: ListName, name: str) -> None:
        super().__init__(name)
        self.list_name = list_name
        self.name = name


class UnknownEntryError(LookupError):
    """Raised for an entry or a suggestion that a list does not have."""


class NoProposalError(LookupError):
    """Raised when no proposal of the Curator waits for the user."""
