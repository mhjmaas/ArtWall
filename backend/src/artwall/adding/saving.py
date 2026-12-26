"""Saving a picture to add: its file in the art root and its work in the catalog, both
or neither."""

from __future__ import annotations

import errno
import os
import sqlite3
from collections.abc import Callable, Collection, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from artwall.adding.cropping import Crop
from artwall.adding.details import before_the_form, checked_changes
from artwall.adding.exceptions import (
    PictureGoneError,
    art_folder_empty,
    folder_full,
    folder_gone,
    folder_name_unusable,
    folder_shut,
    holds_missing,
    kind_missing,
    known_as_missing,
    own_disk_full,
)
from artwall.adding.folders import (
    Destination,
    FolderPlace,
    FolderToChoose,
    NamedFolder,
    folder_named,
    folder_on_disk,
    folders_to_choose,
    place_of,
)
from artwall.adding.limits import DISK_FULL
from artwall.adding.names import (
    FileName,
    TakenNames,
    first_free,
    name_of_crop,
    name_of_work,
)
from artwall.adding.waiting import PicturesToAdd, StoredPicture
from artwall.adding.writing import FileBeingAdded, take_away_unfinished
from artwall.art_root.new_picture import NewPicture, ToldDetails
from artwall.art_root.scanner import ImageFile, file_sha256, find_images
from artwall.artworks.record import ArtworkKind, ArtworkRecord
from artwall.catalog.edit import FIRST_YEAR, LAST_YEAR, ArtworkEdit, with_changes
from artwall.catalog.files.adding import (
    AlreadyThereError,
    ArtAdder,
    HoldsNotChosenError,
    KindNotChosenError,
    KnownAsMissingError,
)
from artwall.catalog.store import Catalog
from artwall.lookup.recent_results import RecentResults
from artwall.scanning.lifecycle import ScanManager

_SHUT = (errno.EACCES, errno.EPERM, errno.EROFS)


@dataclass(frozen=True)
class NameToGet:
    """What a picture would be called in a folder, as far as is known now."""

    name: str
    numbered: bool


@dataclass(frozen=True)
class SavedPicture:
    """The work that a picture became."""

    work: ArtworkRecord
    already: bool
    """It was there before, so nothing was added."""


@dataclass(frozen=True)
class TypedName:
    """What the form has now of what names the file. None is as the picture came."""

    title: str | None = None
    artist: str | None = None
    year: str | None = None

    def name_of(self, stored: StoredPicture) -> FileName:
        """Return the name for a picture. A year that is not right is left out."""
        told: ToldDetails = stored.told
        year = told.year
        if self.year is not None:
            typed = self.year.strip()
            known = typed.isascii() and typed.isdigit() and len(typed) <= 4
            year = int(typed) if known else 0
        return name_of_work(
            told.artist if self.artist is None else self.artist,
            told.title if self.title is None else self.title,
            year if year and FIRST_YEAR <= year <= LAST_YEAR else None,
            stored.name,
            stored.facts.format,
        )


def _name_after(stored: StoredPicture, work: ArtworkRecord) -> FileName:
    return name_of_work(
        work.artist, work.title, work.year, stored.name, stored.facts.format
    )


class _FileToAdd:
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
        number = 0
        while True:
            # Looked at again, because another program takes names at the same time.
            taken = _taken_names(self._place, known)
            number = first_free(self._name, taken, number + 1)
            yield self._name.numbered(number)

    def described_as(self, name: str) -> ArtworkRecord:
        return self._picture.at(self._file.as_found(name))

    def give_name(self, name: str) -> ImageFile:
        return self._file.give_name(name)


class Saving:
    """Adds pictures to the art root and the catalog, one at a time."""

    def __init__(
        self,
        art_root: Path,
        catalog: Catalog,
        pictures: PicturesToAdd,
        scan_manager: ScanManager,
        recent: RecentResults,
        on_saved: Callable[[], None],
    ) -> None:
        self._art_root = art_root.resolve()
        self._catalog = catalog
        self._adder = ArtAdder(catalog.data_dir)
        self._pictures = pictures
        self._scan_manager = scan_manager
        self._recent = recent
        self._on_saved = on_saved

    def start(self) -> None:
        """Take away what a crash left in the art root."""
        take_away_unfinished(self._art_root, self._catalog.data_dir)

    def folders(self) -> list[FolderToChoose]:
        """Return the folders to choose from. It can take long on a network share."""
        return folders_to_choose(self._art_root, self._catalog.folder_marks)

    def folder_named(self, folder: str, typed: str) -> NamedFolder:
        """Tell what a name for a new folder in another one leads to. Raises
        SavingProblemError when that one cannot be used."""
        with _problems_with(folder):
            marks = self._catalog.folder_marks
            return folder_named(self._art_root, marks, folder, typed)

    def name_in(
        self, id_: str, folder: str | None, typed: TypedName, cropped: bool
    ) -> NameToGet:
        """Return the name that a picture or its crop would get in a folder now, or in
        any without one. Raises PictureGoneError and SavingProblemError."""
        stored = self._pictures.about(id_)
        name = typed.name_of(stored)
        if cropped:
            name = name_of_crop(name)
        if folder is None:
            return NameToGet(name.numbered(1), numbered=False)
        with _problems_with(folder):
            taken = _taken_names(
                folder_on_disk(self._art_root, folder), self._adder.known_names(folder)
            )
        number = first_free(name, taken)
        return NameToGet(name.numbered(number), numbered=number > 1)

    def save(
        self,
        id_: str,
        wanted: Destination,
        kind: ArtworkKind | None,
        details: dict[str, Any],
        crop: Crop | None,
    ) -> SavedPicture:
        """Add a picture to a folder, which is made if it is new, whole or cropped, with
        the details that the user changed, or return the work that it is already.

        Raises PictureGoneError, SavingProblemError, and HTTPException for a field that
        is not right, and then nothing changed."""
        with self._pictures.being_saved(id_) as (original, stored):
            if stored.saved_as is not None:
                work = self._catalog.find(stored.saved_as)
                if work is None:
                    raise PictureGoneError(id_)
                return SavedPicture(work, already=True)
            edit = checked_changes(
                self._catalog, self._recent, stored.told, details, kind
            )
            try:
                name = _name_after(
                    stored, with_changes(before_the_form(stored.told), edit)
                )
                if crop is None:
                    work = self._add(original, stored, wanted, edit, name)
                else:
                    with self._pictures.cropped(id_, crop) as part:
                        work = self._add(part, stored, wanted, edit, name_of_crop(name))
                already = False
            except AlreadyThereError as error:
                found = self._catalog.find(error.artwork_id)
                if found is None:  # Starting over emptied the catalog just now.
                    raise PictureGoneError(id_) from error
                work, already = found, True
            self._pictures.keep_answer(id_, work.id)
        if not already:
            self._on_saved()
        return SavedPicture(work, already)

    def _add(
        self,
        original: Path,
        stored: StoredPicture,
        wanted: Destination,
        edit: ArtworkEdit,
        name: FileName,
    ) -> ArtworkRecord:
        try:
            sha256 = file_sha256(original)
        except FileNotFoundError as error:
            raise PictureGoneError(original.parent.name) from error
        # A new folder is gone again when something fails, so the words are about the one
        # around it.
        with _problems_with(wanted.folder):
            self._adder.check_new(sha256)
            place, file = self._start_file(wanted)
            to_add = _FileToAdd(
                file, NewPicture(original, sha256, stored.told), place, name
            )
            try:
                file.write(original)
                work = self._scan_manager.add(
                    lambda: self._adder.add(to_add, edit, wanted.holds)
                )
            except BaseException:
                file.undo()
                raise
            file.finish()
            return work

    def _start_file(self, wanted: Destination) -> tuple[FolderPlace, FileBeingAdded]:
        """Note the file that is to be written, and make its folder if that is new."""
        for _ in range(2):
            place = place_of(self._art_root, wanted)
            self._check_art_is_there()
            file = FileBeingAdded(
                self._art_root, place.path, self._catalog.data_dir, is_new=place.is_new
            )
            try:
                with _problems_with_own_disk():
                    file.note()
                file.make_folder()
            except FileExistsError:
                # Somebody else just made it, perhaps with other capitals.
                file.undo()
            except BaseException:
                file.undo()
                raise
            else:
                return place, file
        raise folder_name_unusable()

    def _check_art_is_there(self) -> None:
        """Refuse when all art is gone: its drive is probably away. The next scan would
        find the new picture alone, and make every other work missing."""
        if not self._adder.has_art():
            return
        try:
            found = next(find_images(self._art_root, self._art_root), None)
        except OSError as error:
            raise art_folder_empty() from error
        if found is None:
            raise art_folder_empty()


def _taken_names(place: Path, known: Collection[str]) -> TakenNames:
    files, folders = set(known), set()
    with os.scandir(place) as entries:
        for entry in entries:
            (folders if entry.is_dir(follow_symlinks=False) else files).add(entry.name)
    return TakenNames.of(files, folders)


@contextmanager
def _problems_with(folder: str) -> Iterator[None]:
    """Tell what went wrong with a folder in words for the user."""
    try:
        yield
    except KindNotChosenError as error:
        raise kind_missing() from error
    except HoldsNotChosenError as error:
        raise holds_missing() from error
    except KnownAsMissingError as error:
        raise known_as_missing() from error
    except sqlite3.OperationalError as error:
        if error.sqlite_errorcode == sqlite3.SQLITE_FULL:
            raise own_disk_full() from error
        raise
    except OSError as error:
        if error.errno in DISK_FULL:
            raise folder_full(folder) from error
        if error.errno in _SHUT:
            raise folder_shut(folder) from error
        # Not there, or not reachable, which drives and network shares tell in many
        # ways.
        raise folder_gone(folder) from error


@contextmanager
def _problems_with_own_disk() -> Iterator[None]:
    try:
        yield
    except OSError as error:
        if error.errno in DISK_FULL:
            raise own_disk_full() from error
        raise
