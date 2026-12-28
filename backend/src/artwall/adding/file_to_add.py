"""The file of a picture, as the catalog gives it a name that is free in its folder."""

from __future__ import annotations

from collections.abc import Collection, Iterator

from artwall.adding.folders import FolderPlace
from artwall.adding.name_to_get import taken_names
from artwall.adding.names import FileName, first_free
from artwall.adding.writing import FileBeingAdded
from artwall.art_root.new_picture import NewPicture
from artwall.art_root.scanner import ImageFile
from artwall.artworks.record import ArtworkRecord


class FileToAdd:
    """The file as the catalog asks about it while it adds the work."""

    def __init__(
        self,
        file: FileBeingAdded,
        picture: NewPicture,
        place: FolderPlace,
        name: FileName,
    ) -> None:
        self._file = file
        self._picture = picture
        self._place = place.path
        self._name = name
        self.sha256 = picture.sha256
        self.folder = place.folder
        self.folder_is_new = place.is_new

    def free_names(self, known: Collection[str]) -> Iterator[str]:
        """Give the names that are free in the folder, one after the other."""
        number = 0
        while True:
            # Looked at again, because another program takes names at the same time.
            taken = taken_names(self._place, known)
            number = first_free(self._name, taken, number + 1)
            yield self._name.numbered(number)

    def described_as(self, name: str) -> ArtworkRecord:
        """Return the new work as the file with this name."""
        return self._picture.at(self._file.as_found(name))

    def give_name(self, name: str) -> ImageFile:
        """Give the file its name, unless another one has it by now."""
        return self._file.give_name(name)
