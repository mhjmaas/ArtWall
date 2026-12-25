"""The folders of the art root that a picture can go in, as they are on the disk."""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from pathlib import Path

from artwall.adding.exceptions import folder_gone, folder_refused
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
    """How many artworks are in it and below it. Not told of the art root."""
    mark: ArtworkKind | None
    kind: ArtworkKind | None
    """Its mark, or the nearest one around it, or None when there is none."""


def folders_to_choose(art_root: Path, store: FolderMarkStore) -> list[FolderToChoose]:
    """Return the art root and every folder with artwork that is on the disk now, in
    the order of the wall. It goes through the whole art root."""
    counts, marks = store.marked_folders()
    found = {one for one in find_folders(art_root) if one in counts}
    return [
        FolderToChoose(one, counts.get(one), marks.get(one), mark_of(one, marks))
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
    return next(
        (one for one in others if unicodedata.normalize("NFC", one.name) == name), path
    )
