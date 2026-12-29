"""The work that a task saves, and what the task may do with it."""

from __future__ import annotations

from dataclasses import dataclass

from artwall.artworks.record import ArtworkRecord
from artwall.catalog.lists.store import Lists
from artwall.catalog.saving.choices import Choices


@dataclass(frozen=True)
class Work:
    """The work that is saved, and what its task may do."""

    known: ArtworkRecord
    """As the Curator may know it."""
    stored: ArtworkRecord
    """As it is stored. What the user has decides what stays, also what the Curator may
    not know."""
    choices: Choices
    lists: Lists

    @property
    def is_looked_up(self) -> bool:
        """Whether the Curator is to look for its details in the sources."""
        return "details" in self.choices.parts
