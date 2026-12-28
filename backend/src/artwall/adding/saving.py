"""Saving a picture to add: its file in the art root and its work in the catalog, both
or neither."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from artwall.adding.art_folder import is_art_away, is_read_only
from artwall.adding.cropping import Crop
from artwall.adding.details import (
    before_the_form,
    checked_changes,
    language_of,
    on_top_of,
    start_of,
)
from artwall.adding.exceptions import (
    PictureGoneError,
    art_folder_empty,
    folder_name_unusable,
    known_otherwise,
)
from artwall.adding.file_to_add import FileToAdd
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
from artwall.adding.known import KnownPicture, known_picture
from artwall.adding.name_to_get import NameToGet, TypedName, taken_names
from artwall.adding.names import FileName, first_free, name_of_crop, name_of_work
from artwall.adding.saving_problems import problems_with
from artwall.adding.waiting import PicturesToAdd, StoredPicture
from artwall.adding.writing import FileBeingAdded, take_away_unfinished
from artwall.art_root.new_picture import NewPicture
from artwall.art_root.scanner import file_sha256
from artwall.artworks.record import ArtworkRecord
from artwall.catalog.files.adding import ArtAdder
from artwall.catalog.files.exceptions import AlreadyThereError
from artwall.catalog.files.returning import KnownWork
from artwall.catalog.saving.edit import ArtworkEdit, with_changes
from artwall.catalog.store import Catalog
from artwall.lookup.results.recent import RecentResults
from artwall.scanning.lifecycle import ScanManager


@dataclass(frozen=True)
class SavedPicture:
    """The work that a picture became."""

    work: ArtworkRecord
    already: bool = False
    """It was there before, so nothing was added."""
    returned: bool = False
    """It was missing, and is back."""
    one_artist_now: tuple[str, ...] = ()
    """The names of the artists whom saving it made one."""


def _hash_of(file: Path) -> str:
    try:
        return file_sha256(file)
    except FileNotFoundError as error:
        raise PictureGoneError(file.parent.name) from error


class Saving:
    """Adds pictures to the art root and the catalog, one at a time."""

    def __init__(
        self,
        art_root: Path,
        catalog: Catalog,
        pictures: PicturesToAdd,
        scan_manager: ScanManager,
        recent: RecentResults,
        on_saved: Callable[[ArtworkRecord], None],
    ) -> None:
        self._art_root = art_root.resolve()
        self._catalog = catalog
        self._adder = ArtAdder(catalog.data_dir, self._art_root)
        self._pictures = pictures
        self._scan_manager = scan_manager
        self._recent = recent
        self._on_saved = on_saved

    def start(self) -> None:
        """Take away what a crash left in the art root."""
        take_away_unfinished(self._art_root, self._catalog.data_dir)

    def is_read_only(self) -> bool:
        """Tell whether Artwall can only read the art root, by trying."""
        return is_read_only(self._art_root, self._catalog.data_dir, self._adder)

    def known(
        self, stored: StoredPicture, language: str | None = None
    ) -> KnownPicture | None:
        """Tell which work a picture is the very same file of, if there is one now, as a
        form in this language has it."""
        known = self._adder.known(stored.sha256, language)
        return known and known_picture(self._art_root, known)

    def folders(self) -> list[FolderToChoose]:
        """Return the folders to choose from. It can take long on a network share."""
        return folders_to_choose(self._art_root, self._catalog.folder_marks)

    def folder_named(self, folder: str, typed: str) -> NamedFolder:
        """Tell what a name for a new folder in another one leads to. Raises
        SavingProblemError when that one cannot be used."""
        with problems_with(folder):
            marks = self._catalog.folder_marks
            return folder_named(self._art_root, marks, folder, typed)

    def name_in(
        self,
        id_: str,
        folder: str | None,
        typed: TypedName,
        cropped: bool,
        language: str | None = None,
    ) -> NameToGet:
        """Return the name that a picture or its crop would get in a folder now, or in
        any without one. The language is that of the form. Raises PictureGoneError and
        SavingProblemError."""
        stored = self._pictures.about(id_)
        known = None if cropped else self._adder.known(stored.sha256, language)
        # The page also asks about a picture that hangs, which gets no name.
        returning = known if known and known.is_missing else None
        name = typed.name_of(stored, start_of(stored, returning))
        if cropped:
            name = name_of_crop(name)
        if folder is None:
            return NameToGet(name.numbered(1), numbered=False)
        with problems_with(folder):
            taken = taken_names(
                folder_on_disk(self._art_root, folder),
                self._adder.known_names(folder, returning),
            )
        number = first_free(name, taken)
        return NameToGet(name.numbered(number), numbered=number > 1)

    def save(
        self,
        id_: str,
        wanted: Destination,
        details: dict[str, Any],
        crop: Crop | None,
        *,
        returns: bool | None = None,
    ) -> SavedPicture:
        """Add a picture to a folder, which is made if it is new, whole or cropped, with
        the details that the user changed. A missing work of the same file comes back,
        and one that hangs is returned as it is.

        Raises PictureGoneError, SavingProblemError, also when a work returns other than
        the caller says, and HTTPException for a field that is not right. Then nothing
        changed."""
        with self._pictures.being_saved(id_) as (original, stored):
            if stored.saved_as is not None:
                work = self._catalog.find(stored.saved_as)
                if work is None:
                    raise PictureGoneError(id_)
                return SavedPicture(work, already=True)
            try:
                if crop is None:
                    saved = self._add(original, stored, wanted, details, returns)
                else:
                    with self._pictures.cropped(id_, crop) as part:
                        saved = self._add_crop(part, stored, wanted, details)
            except AlreadyThereError as error:
                found = self._catalog.find(error.artwork_id)
                if found is None:  # Starting over emptied the catalog just now.
                    raise PictureGoneError(id_) from error
                saved = SavedPicture(found, already=True)
            self._pictures.keep_answer(id_, saved.work.id)
        if not saved.already:
            self._on_saved(saved.work)
        return saved

    def _add(
        self,
        original: Path,
        stored: StoredPicture,
        wanted: Destination,
        details: dict[str, Any],
        returns: bool | None,
    ) -> SavedPicture:
        sha256 = _hash_of(original)
        returning = self._returning(sha256, language_of(details))
        if returns is not None and returns != (returning is not None):
            raise known_otherwise()
        return self._write(
            NewPicture(original, sha256, stored.told),
            original,
            wanted,
            returning,
            *self._named(stored, start_of(stored, returning), details),
        )

    def _add_crop(
        self,
        part: Path,
        stored: StoredPicture,
        wanted: Destination,
        details: dict[str, Any],
    ) -> SavedPicture:
        """Add a crop. The same one can have been added before, and be missing now. The
        form never tells that, so what the user changed goes on top of what is
        stored."""
        sha256 = _hash_of(part)
        returning = self._returning(sha256, language_of(details))
        start = start_of(stored, returning)
        if returning is not None:
            details = on_top_of(start, before_the_form(stored.told), details)
        edit, name = self._named(stored, start, details)
        picture = NewPicture(part, sha256, stored.told)
        return self._write(picture, part, wanted, returning, edit, name_of_crop(name))

    def _returning(self, sha256: str, language: str | None) -> KnownWork | None:
        """Return the missing work of a file, as a form in this language has it. Raises
        AlreadyThereError when it hangs."""
        known = self._adder.known(sha256, language)
        if known is not None and not known.is_missing:
            raise AlreadyThereError(known.work.id)
        return known

    def _named(
        self, stored: StoredPicture, start: ArtworkRecord, details: dict[str, Any]
    ) -> tuple[ArtworkEdit, FileName]:
        """Check what the user changed, and return it with the name for the file."""
        edit = checked_changes(self._catalog, self._recent, start, details)
        work = with_changes(start, edit)
        name = name_of_work(
            work.artist, work.title, work.year, stored.name, stored.facts.format
        )
        return edit, name

    def _write(
        self,
        picture: NewPicture,
        source: Path,
        wanted: Destination,
        returning: KnownWork | None,
        edit: ArtworkEdit,
        name: FileName,
    ) -> SavedPicture:
        # A new folder is gone again when something fails, so the words are about the one
        # around it.
        with problems_with(wanted.folder):
            place, file = self._start_file(wanted)
            to_add = FileToAdd(file, picture, place, name)
            returns = returning is not None
            one_now: tuple[str, ...] = ()

            def add() -> ArtworkRecord:
                nonlocal one_now
                saved = self._adder.add(to_add, edit, wanted.holds, returns=returns)
                one_now = saved.one_artist_now
                return saved.record

            try:
                file.write(source)
                work = self._scan_manager.add(add)
            except BaseException:
                file.undo()
                raise
            file.finish()
            return SavedPicture(work, returned=returns, one_artist_now=one_now)

    def _start_file(self, wanted: Destination) -> tuple[FolderPlace, FileBeingAdded]:
        """Note the file that is to be written, and make its folder if that is new."""
        if is_art_away(self._art_root, self._adder):
            raise art_folder_empty()
        for _ in range(2):
            place = place_of(self._art_root, wanted)
            file = FileBeingAdded(
                self._art_root, place.path, self._catalog.data_dir, is_new=place.is_new
            )
            try:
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
