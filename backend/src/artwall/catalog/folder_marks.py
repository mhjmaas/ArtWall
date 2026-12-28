"""What each folder holds, as a user marked it, and the kind it gives artworks."""

from __future__ import annotations

import sqlite3
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from functools import lru_cache
from itertools import groupby
from operator import itemgetter
from typing import cast, get_args

from artwall.artworks.record import ArtworkKind
from artwall.artworks.wall_order import folder_key
from artwall.catalog.files.folders import parent_of, with_folders_around
from artwall.catalog.files.moves import Move, still_counts, strongest
from artwall.catalog.files.table import StoredFile, add_files
from artwall.catalog.filters.conditions import file_is_inside
from artwall.catalog.matcher import Matches

# The art root is other until it is marked.
UNMARKED_ROOT: ArtworkKind = "other"

# Whether a user chose the artwork's kind, which then wins over its folder.
OWN_KIND = "json_extract(origins, '$.fields.kind') IS NOT NULL"


@dataclass(frozen=True)
class Folder:
    """A folder with artwork in it or below it, and what it holds."""

    path: str
    # The artworks with a file in it or in its subfolders.
    count: int
    # Of those, the ones with a kind of their own.
    own: int
    # And the ones that have another kind than the folder gives them, because they are
    # also in another folder.
    by_other_folder: int
    mark: ArtworkKind | None
    # Its mark, or else the one around it.
    kind: ArtworkKind


@dataclass(frozen=True)
class FolderKinds:
    """Every folder in wall order, and how many artworks are of each kind."""

    folders: list[Folder]
    summary: Mapping[ArtworkKind, int] = field(default_factory=dict)


def mark_of(folder: str, marks: Mapping[str, ArtworkKind]) -> ArtworkKind | None:
    """Return the mark of a folder, or else that of the nearest one around it."""
    while folder not in marks:
        if not folder:
            return None
        folder = parent_of(folder)
    return marks[folder]


def read_marks(connection: sqlite3.Connection) -> dict[str, ArtworkKind]:
    """Return the mark of every folder that has one, also of those now missing."""
    rows = connection.execute("SELECT folder, kind FROM folder_marks")
    return {folder: cast(ArtworkKind, kind) for folder, kind in rows}


def folder_kinds(connection: sqlite3.Connection) -> FolderKinds:
    """Return every folder with what it holds, and the artworks by kind."""
    marks = read_marks(connection)
    counts: Counter[str] = Counter()
    owns: Counter[str] = Counter()
    by_others: Counter[str] = Counter()
    summary: Counter[ArtworkKind] = Counter()
    rows = connection.execute(
        f"SELECT artwork_id, artwork_files.relative_path, missing, mark, {OWN_KIND},"
        " kind, folder_kind FROM artwork_files JOIN artworks ON id = artwork_id"
        " ORDER BY artwork_id"
    )
    for _, files in groupby(rows, key=itemgetter(0)):
        places = []
        for _, path, missing, mark, own, kind, folder_kind in files:
            places.append((with_folders_around(parent_of(path)), missing, mark))
        summary[kind] += 1
        around = {
            folder
            for folders, missing, _ in places
            if not missing
            for folder in folders
        }
        counts.update(around)
        if own:
            owns.update(around)
        elif len(places) > 1:
            by_others.update(
                folder
                for folder in around
                if _kind_inside(folder, places) != folder_kind
            )
    return FolderKinds(
        folders=[
            Folder(
                path=path,
                count=counts[path],
                own=owns[path],
                by_other_folder=by_others[path],
                mark=marks.get(path),
                kind=mark_of(path, marks) or UNMARKED_ROOT,
            )
            for path in sorted(counts, key=folder_key)
        ],
        summary={kind: summary[kind] for kind in get_args(ArtworkKind)},
    )


def _kind_inside(
    folder: str, places: Iterable[tuple[tuple[str, ...], bool, ArtworkKind | None]]
) -> ArtworkKind:
    """Return the kind that an artwork would have by its files in one folder alone."""
    return (
        strongest(mark for folders, _, mark in places if folder in folders)
        or UNMARKED_ROOT
    )


def set_mark(
    connection: sqlite3.Connection, folder: str, kind: ArtworkKind | None
) -> None:
    """Mark what a folder holds, or with None let it follow the one around it."""
    if kind is None:
        connection.execute("DELETE FROM folder_marks WHERE folder = ?", (folder,))
    else:
        connection.execute(
            "INSERT OR REPLACE INTO folder_marks (folder, kind) VALUES (?, ?)",
            (folder, kind),
        )


def has_folder(connection: sqlite3.Connection, folder: str) -> bool:
    """Tell whether a file is in a folder or below it."""
    if not folder:
        return True
    inside = file_is_inside([folder])
    row = connection.execute(
        f"SELECT 1 FROM artwork_files WHERE {inside.sql} LIMIT 1", inside.values
    ).fetchone()
    return row is not None


def apply_folder_marks(connection: sqlite3.Connection) -> None:
    """Give every file the mark of its folder, and every artwork the strongest mark of
    its files, unless it has a kind of its own.

    Files that are missing count too, so that a picture does not become art because a
    drive is not connected."""
    marks = read_marks(connection)
    mark_in = lru_cache(maxsize=None)(lambda folder: mark_of(folder, marks))
    changed_files = []
    marks_of: defaultdict[str, set[ArtworkKind | None]] = defaultdict(set)
    for rowid, artwork_id, path, old in connection.execute(
        "SELECT rowid, artwork_id, relative_path, mark FROM artwork_files"
    ):
        mark = mark_in(parent_of(path))
        marks_of[artwork_id].add(mark)
        if mark != old:
            changed_files.append((mark, rowid))
    connection.executemany(
        "UPDATE artwork_files SET mark = ? WHERE rowid = ?", changed_files
    )
    changes = []
    for rowid, artwork_id, folder_kind, kind, own in connection.execute(
        f"SELECT rowid, id, folder_kind, kind, {OWN_KIND} FROM artworks"
    ):
        new_folder_kind = strongest(marks_of[artwork_id]) or UNMARKED_ROOT
        new_kind = kind if own else new_folder_kind
        if (folder_kind, kind) != (new_folder_kind, new_kind):
            changes.append((new_folder_kind, new_kind, rowid))
    connection.executemany(
        "UPDATE artworks SET folder_kind = ?, kind = ? WHERE rowid = ?", changes
    )


def follow_moved_folders(connection: sqlite3.Connection, matches: Matches) -> None:
    """Move the marks of a folder that is gone to where its files are now.

    That is a folder that was renamed or moved, when the scan found all of its
    files again in one other folder. Not the art root, which stays other until a
    user marks it. The marks of the folders inside it go along,
    but a mark that the other folder has already stays. Without such a folder, the
    marks wait for it to return, and they also stay while files of it are missing, or
    when they still count for a file that moved to another folder.

    Works that were missing tell where their folder is now too. But one that turns up
    among other pictures, while the rest is still missing, says nothing about those.
    Nor does a new copy of a work that is there, of which another copy is missing.
    """
    marks = read_marks(connection)
    gone = sorted(
        (folder for folder in marks if not has_folder(connection, folder)),
        key=lambda folder: folder.count("/"),
    )
    if not gone:
        return
    missing_from = _folders_with_missing_files(connection)
    returned = [move for found in matches.returned_elsewhere.values() for move in found]
    held_art = {
        around
        for folder in matches.folders_before
        for around in with_folders_around(folder)
    }
    left: list[str] = []
    for folder in gone:
        waits = folder in missing_from
        target = _moved_to(folder, [*matches.moved, *returned])
        if waits and target in held_art:
            target = _moved_to(folder, matches.moved)
        if folder not in marks or target is None:
            continue
        for inner in [m for m in marks if m == folder or m.startswith(f"{folder}/")]:
            kind = marks.pop(inner)
            if not waits:
                left.append(inner)
            moved = f"{target}{inner.removeprefix(folder)}"
            if moved not in marks:
                marks[moved] = kind
                set_mark(connection, moved, kind)

    kept = {
        around
        for file in _files_whose_mark_counts(matches, marks)
        for around in with_folders_around(parent_of(file.relative_path))
    }
    # A mark counts for the files in the folders inside it too.
    for folder in left:
        if folder not in kept:
            set_mark(connection, folder, None)


def keep_places_that_count(
    connection: sqlite3.Connection, matches: Matches
) -> None:
    """Keep the place that a file moved from as a missing one, when its mark still
    counts.

    A scan cannot tell a file that a user moved from one on a drive that was
    disconnected while a copy was added elsewhere. So an AI image does not become art
    by it, until the user chooses its kind or removes the missing copy.
    """
    add_files(
        connection,
        [
            file._replace(missing=True)
            for file in _files_whose_mark_counts(matches, read_marks(connection))
        ],
    )


def _files_whose_mark_counts(
    matches: Matches, marks: Mapping[str, ArtworkKind]
) -> list[StoredFile]:
    """Return the files that moved, but for which the mark of the old place counts."""
    return [
        file
        for file, new in matches.moved_files
        if still_counts(file.mark, mark_of(parent_of(new), marks))
    ]


def _folders_with_missing_files(connection: sqlite3.Connection) -> set[str]:
    """Return the folders that files are missing from, with those around them."""
    paths = connection.execute(
        "SELECT relative_path FROM artwork_files WHERE missing = 1"
    )
    return {
        around for (path,) in paths for around in with_folders_around(parent_of(path))
    }


def _moved_to(folder: str, moves: Sequence[Move]) -> str | None:
    """Return the one folder where the works of a folder went, keeping their places.

    None when they went to several folders, or when none of them was found again.
    """
    prefix = f"{folder}/"
    targets = set()
    for old, new in moves:
        if not old.startswith(prefix):
            continue
        place = old.removeprefix(prefix)
        if new != place and not new.endswith(f"/{place}"):
            return None
        targets.add(new.removesuffix(place).removesuffix("/"))
    return targets.pop() if len(targets) == 1 and "" not in targets else None
