"""What Artwall knows of a picture that it had before: the work on the wall, or the
missing one that comes back with it."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from artwall.adding.exceptions import SavingProblemError
from artwall.adding.folders import folder_on_disk
from artwall.artworks.record import ArtworkKind, ArtworkRecord
from artwall.catalog.files.folders import parent_of
from artwall.catalog.files.returning import KnownWork


@dataclass(frozen=True)
class EarlierMark:
    """What a folder that a missing work was in is marked as, or follows."""

    folder: str
    kind: ArtworkKind
    marked: str
    """The folder that has the mark: itself, or the nearest one around it."""


@dataclass(frozen=True)
class EarlierFolder:
    """Where a missing work was."""

    folder: str
    is_there: bool
    marks: tuple[EarlierMark, ...]
    """Of all the folders that it was in. AI images and Other still win over the mark of
    a new folder."""


@dataclass(frozen=True)
class KnownPicture:
    """The work that is the very same file."""

    work: ArtworkRecord
    was_in: EarlierFolder | None
    """None while it hangs."""


def known_picture(art_root: Path, known: KnownWork) -> KnownPicture:
    """Tell what a page needs to know of the work that a picture is. For a missing one
    it looks whether a folder of it is there now."""
    work = known.work
    if not known.is_missing:
        return KnownPicture(work, None)
    folders = dict.fromkeys(
        parent_of(path)
        for path in (work.relative_path, *(one.relative_path for one in work.places))
    )
    there = next((one for one in folders if _is_there(art_root, one)), None)
    marks = [
        EarlierMark(folder, known.marks[marked], marked)
        for folder in dict.fromkeys(parent_of(one.relative_path) for one in work.places)
        if (marked := known.marked_folder(folder)) is not None
    ]
    return KnownPicture(
        work,
        EarlierFolder(
            folder=next(iter(folders)) if there is None else there,
            is_there=there is not None,
            marks=tuple(marks),
        ),
    )


def _is_there(art_root: Path, folder: str) -> bool:
    try:
        folder_on_disk(art_root, folder)
    except (SavingProblemError, OSError):
        return False
    return True
