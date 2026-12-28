"""What the catalog needs of a file whose work is added to it."""

from __future__ import annotations

from collections.abc import Collection, Iterator
from typing import Protocol

from artwall.art_root.scanner import ImageFile
from artwall.artworks.record import ArtworkRecord


class NewFile(Protocol):
    """A file that is in the art root already, but has no name there yet."""

    sha256: str
    # As the catalog has it, "" for the art root.
    folder: str
    # It was just made for the file, so whatever the catalog knows there is gone.
    folder_is_new: bool

    def free_names(self, known: Collection[str]) -> Iterator[str]:
        """Return names that are free in the folder, one after the other, beside those
        that the catalog knows there."""

    def described_as(self, name: str) -> ArtworkRecord:
        """Return the new work that it is under this name, with what the user saw first
        in the form. Its title is empty when nothing told it."""

    def give_name(self, name: str) -> ImageFile:
        """Give it this name, and return it as it is then. Raises FileExistsError when
        the name was taken meanwhile."""
