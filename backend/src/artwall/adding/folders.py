"""The folders of the art root that a picture can go in, as they are on the disk, and new
ones."""

from __future__ import annotations

import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from artwall.adding.exceptions import (
    SavingProblemError,
    SavingProblemKind,
    folder_gone,
    folder_name_skipped,
    folder_name_unusable,
    folder_refused,
)
from artwall.adding.names import alike, cleaned_folder
from artwall.art_root.scanner import find_folders, is_skipped_directory
from artwall.artworks.record import ArtworkKind
from artwall.artworks.wall_order import folder_key
from artwall.catalog.folder_mark_store import FolderMarkStore
from artwall.catalog.folder_marks import mark_of

ART_ROOT = ""


@dataclass(frozen=True)
class FolderToChoose:
    """A folder that a picture can go in."""

    path: str
    """In the art root, which is "" itself."""
    count: int | None
    """How many artworks are in it and below it, so an empty one has 0. Not told of the
    art root."""
    mark: ArtworkKind | None
    kind: ArtworkKind | None
    """Its mark, or the nearest one around it, or None when there is none."""


@dataclass(frozen=True)
class NamedFolder:
    """What comes of a name for a new folder."""

    name: str
    """As the folder will be called, or as one that is there already is."""
    problem: str | None
    """Why it cannot be used, in words for the user."""
    folder: FolderToChoose | None
    """The one that the picture goes in, unless there is a problem."""
    is_new: bool


@dataclass(frozen=True)
class Destination:
    """Where the user wants a picture."""

    folder: str
    new_folder: str | None = None
    """The name of a folder to make in it."""
    holds: ArtworkKind | None = None
    """What the user said that a new or empty folder holds."""


@dataclass(frozen=True)
class FolderPlace:
    """Where a folder is, or where a new one is to be made."""

    folder: str
    """In the art root, as the catalog has it."""
    path: Path
    is_new: bool = False


def folders_to_choose(art_root: Path, store: FolderMarkStore) -> list[FolderToChoose]:
    """Return the art root and every folder that is on the disk now, in the order of the
    wall. It goes through the whole art root."""
    counts, marks = store.marked_folders()
    found = {one: counts.get(one, 0) for one in find_folders(art_root)}
    return [
        FolderToChoose(one, found.get(one), marks.get(one), mark_of(one, marks))
        for one in (ART_ROOT, *sorted(found, key=folder_key))
    ]


def folder_on_disk(art_root: Path, folder: str) -> Path:
    """Return where a folder is. It comes from a request, so it can be anything.

    Raises SavingProblemError when scans would not find art there, or when it is not
    there now, and OSError when that cannot be told."""
    found = art_root
    for name in folder.split("/") if folder else ():
        if not name or name == ".." or "\0" in name or is_skipped_directory(name):
            raise folder_refused()
        found = _inside(found, name)
        if found.is_symlink():
            raise folder_refused()
    if not found.is_dir():
        raise folder_gone(folder)
    return found


def place_of(art_root: Path, wanted: Destination) -> FolderPlace:
    """Return where a picture goes. Raises like folder_on_disk and place_named."""
    if wanted.new_folder is None:
        return FolderPlace(wanted.folder, folder_on_disk(art_root, wanted.folder))
    return place_named(art_root, wanted.folder, wanted.new_folder)


def place_named(art_root: Path, folder: str, name: str) -> FolderPlace:
    """Return where a folder with a cleaned name is in another one, or would be. One of
    which the name differs only in capitals or in the form of its accents is the same.

    Raises SavingProblemError when no folder can have the name there or when the folder
    around it is not there now, and OSError when that cannot be told."""
    around = folder_on_disk(art_root, folder)
    # It comes from a request, so it can be anything.
    if not name or cleaned_folder(name) != name:
        raise folder_name_unusable()
    if is_skipped_directory(name):
        raise folder_name_skipped()

    there = _find(around, name)
    if there and not _is_folder(there):
        raise folder_name_unusable()
    called = there.name if there else name
    return FolderPlace(_path_in(folder, called), around / called, is_new=not there)


def _find(around: Path, name: str) -> Path | None:
    """Return what has a name in a folder already, whatever its capitals and the form of
    its accents."""
    same = [one for one in list_folder(around) if alike(one.name) == alike(name)]
    # A disk that tells capitals apart can have several.
    return min(
        same,
        key=lambda one: (not _is_folder(one), _composed(one.name) != _composed(name)),
        default=None,
    )


def _is_folder(entry: Path) -> bool:
    return entry.is_dir() and not entry.is_symlink()


def _path_in(folder: str, name: str) -> str:
    """Return the path of a folder in another one, as the catalog has it."""
    return f"{folder}/{_composed(name)}" if folder else _composed(name)


def _place_typed(art_root: Path, folder: str, typed: str) -> FolderPlace:
    """Return the place for a name as a user types it. A folder that is there can have
    one that no new folder would get, such as with a dot at its end."""
    around = folder_on_disk(art_root, folder)
    there = _find(around, typed.strip())
    if there and _is_folder(there) and not is_skipped_directory(there.name):
        return FolderPlace(_path_in(folder, there.name), there)
    return place_named(art_root, folder, cleaned_folder(typed))


def folder_named(
    art_root: Path, store: FolderMarkStore, folder: str, typed: str
) -> NamedFolder:
    """Tell what a name that a user types for a new folder leads to. It makes nothing.

    Raises like place_named, but for the name."""
    try:
        place = _place_typed(art_root, folder, typed)
    except SavingProblemError as error:
        if error.kind is not SavingProblemKind.FOLDER_NAME_REFUSED:
            raise
        return NamedFolder(cleaned_folder(typed), str(error), None, is_new=False)
    path = place.folder
    count, marks = store.count_and_marks(path)
    return NamedFolder(
        name=path.rpartition("/")[2],
        problem=None,
        folder=FolderToChoose(
            path=path,
            # What the catalog still knows there is gone from the disk.
            count=0 if place.is_new else count,
            # One that comes back can have its mark still.
            mark=marks.get(path),
            kind=mark_of(path, marks),
        ),
        is_new=place.is_new,
    )


def list_folder(folder: Path) -> Iterable[Path]:
    """List what is in a folder. Tests stand in another disk for it."""
    return folder.iterdir()


def _composed(name: str) -> str:
    """Write the accents of a name as the catalog does."""
    return unicodedata.normalize("NFC", name)


def _inside(folder: Path, name: str) -> Path:
    """Return a folder in another. The catalog writes accents in one form, and some
    disks have them in another."""
    path = folder / name
    if name.isascii() or path.exists():
        return path
    try:
        others = list(folder.iterdir())
    except FileNotFoundError:
        return path
    return next((one for one in others if _composed(one.name) == name), path)
