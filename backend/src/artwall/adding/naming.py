"""Which name the file of a picture gets: by what is in the form, and by what is free in
its folder."""

from __future__ import annotations

import os
from collections.abc import Collection, Iterator
from dataclasses import dataclass
from pathlib import Path

from artwall.adding.folders import FolderPlace
from artwall.adding.names import FileName, TakenNames, first_free, name_of_work
from artwall.adding.waiting import StoredPicture
from artwall.adding.writing import FileBeingAdded
from artwall.art_root.new_picture import NewPicture
from artwall.art_root.scanner import ImageFile
from artwall.artworks.record import ArtworkRecord
from artwall.catalog.saving.edit import FIRST_YEAR, LAST_YEAR
from artwall.catalog.saving.texts import next_title


@dataclass(frozen=True)
class NameToGet:
    """What a picture would be called in a folder, as far as is known now."""

    name: str
    numbered: bool


@dataclass(frozen=True)
class TypedName:
    """What the form has now of what names the file. None is as the form started."""

    title: str | None = None
    artist: str | None = None
    year: str | None = None

    def name_of(self, stored: StoredPicture, start: ArtworkRecord) -> FileName:
        """Return the name for a picture of which the form started with these details.
        A year that is not right is left out, and where the title was emptied, the one
        that shows then counts."""
        year = start.year
        if self.year is not None:
            typed = self.year.strip()
            known = typed.isascii() and typed.isdigit() and len(typed) <= 4
            year = int(typed) if known else 0
        title = start.title if self.title is None else self.title
        if not title.strip():
            following = next_title(start)
            title = "" if following is None else following.text.text
        return name_of_work(
            start.artist if self.artist is None else self.artist,
            title,
            year if year and FIRST_YEAR <= year <= LAST_YEAR else None,
            stored.name,
            stored.facts.format,
        )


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


def taken_names(place: Path, known: Collection[str]) -> TakenNames:
    """Return the names that are taken in a folder, by what is on the disk and by what the
    catalog knows there."""
    files, folders = set(known), set()
    with os.scandir(place) as entries:
        for entry in entries:
            (folders if entry.is_dir(follow_symlinks=False) else files).add(entry.name)
    return TakenNames.of(files, folders)
