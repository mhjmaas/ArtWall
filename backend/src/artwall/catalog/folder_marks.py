"""What each folder holds, as a user marked it, and the kind it gives artworks."""

from __future__ import annotations

import sqlite3
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import cast, get_args

from artwall.artworks.record import ArtworkKind
from artwall.catalog.order import folder_key
from artwall.catalog.snapshot import Move, Moves

# The art root is other until it is marked.
UNMARKED_ROOT: ArtworkKind = "other"

# The folder of an artwork, as "a/b/" or "" for the art root: what is left after
# taking every character but a slash off the end of its path.
FOLDER_OF_PATH = "rtrim(relative_path, replace(relative_path, '/', ''))"
# Whether a user chose the artwork's kind, which then wins over its folder.
OWN_KIND = "json_extract(origins, '$.fields.kind') IS NOT NULL"


@dataclass(frozen=True)
class Folder:
    """A folder with artwork in it or below it, and what it holds."""

    path: str
    # Its pictures and those in its subfolders.
    count: int
    # Of those, the ones with a kind of their own.
    own: int
    mark: ArtworkKind | None
    # Its mark, or else the one around it.
    kind: ArtworkKind


@dataclass(frozen=True)
class FolderKinds:
    """Every folder in wall order, and how many artworks are of each kind."""

    folders: list[Folder]
    summary: Mapping[ArtworkKind, int] = field(default_factory=dict)


def parent_of(folder: str) -> str:
    """Return the folder around one, which is "" for the art root's own folders."""
    return folder.rpartition("/")[0]


def kind_of(folder: str, marks: Mapping[str, ArtworkKind]) -> ArtworkKind:
    """Return the mark of a folder, or else that of the nearest one around it."""
    while folder not in marks:
        if not folder:
            return UNMARKED_ROOT
        folder = parent_of(folder)
    return marks[folder]


def read_marks(connection: sqlite3.Connection) -> dict[str, ArtworkKind]:
    """Return the mark of every folder that has one, also of those now missing."""
    rows = connection.execute("SELECT folder, kind FROM folder_marks")
    return {folder: cast(ArtworkKind, kind) for folder, kind in rows}


def folder_kinds(connection: sqlite3.Connection) -> FolderKinds:
    """Return every folder with what it holds, and the artworks by kind."""
    rows = connection.execute(
        f"SELECT {FOLDER_OF_PATH}, {OWN_KIND}, kind, count(*) FROM artworks"
        " GROUP BY 1, 2, 3"
    ).fetchall()
    marks = read_marks(connection)
    counts: Counter[str] = Counter()
    owns: Counter[str] = Counter()
    summary: Counter[ArtworkKind] = Counter()
    for folder_path, own, kind, count in rows:
        folder = folder_path.removesuffix("/")
        summary[kind] += count
        for around in _with_folders_around(folder):
            counts[around] += count
            if own:
                owns[around] += count
    return FolderKinds(
        folders=[
            Folder(
                path=path,
                count=counts[path],
                own=owns[path],
                mark=marks.get(path),
                kind=kind_of(path, marks),
            )
            for path in sorted(counts, key=folder_key)
        ],
        summary={kind: summary[kind] for kind in get_args(ArtworkKind)},
    )


def _with_folders_around(folder: str) -> list[str]:
    folders = [folder]
    while folder:
        folder = parent_of(folder)
        folders.append(folder)
    return folders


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
    """Tell whether artwork is in a folder or below it."""
    if not folder:
        return True
    prefix = f"{folder}/"
    row = connection.execute(
        "SELECT 1 FROM artworks WHERE substr(relative_path, 1, ?) = ? LIMIT 1",
        (len(prefix), prefix),
    ).fetchone()
    return row is not None


def apply_folder_marks(connection: sqlite3.Connection) -> None:
    """Give every artwork the kind of its folder, unless it has one of its own."""
    marks = read_marks(connection)
    kinds: dict[str, ArtworkKind] = {}
    changes = []
    rows = connection.execute(
        f"SELECT rowid, {FOLDER_OF_PATH}, folder_kind, kind, {OWN_KIND} FROM artworks"
    )
    for rowid, folder, folder_kind, kind, own in rows:
        if folder not in kinds:
            kinds[folder] = kind_of(folder.removesuffix("/"), marks)
        new_folder_kind = kinds[folder]
        new_kind = kind if own else new_folder_kind
        if (folder_kind, kind) != (new_folder_kind, new_kind):
            changes.append((new_folder_kind, new_kind, rowid))
    connection.executemany(
        "UPDATE artworks SET folder_kind = ?, kind = ? WHERE rowid = ?", changes
    )


def follow_moved_folders(connection: sqlite3.Connection, moves: Moves) -> None:
    """Move the marks of a folder that is gone to where its works are now.

    That is a folder that was renamed or moved, when the scan found all of its
    works again in one other folder. Not the art root, which stays other until a
    user marks it. The marks of the folders inside it go along,
    but a mark that the other folder has already stays. Without such a folder, the
    marks wait for it to return, and they also stay while works of it are missing.

    Works that were missing tell where their folder is now too. But one that turns up
    among other pictures, while the rest is still missing, says nothing about those.
    """
    marks = read_marks(connection)
    gone = sorted(
        (folder for folder in marks if not has_folder(connection, folder)),
        key=lambda folder: folder.count("/"),
    )
    if not gone:
        return
    missing_from = _folders_with_missing_works(connection)
    held_art = {
        around
        for folder in moves.folders_before
        for around in _with_folders_around(folder)
    }
    for folder in gone:
        waits = folder in missing_from
        target = _moved_to(folder, [*moves.moved, *moves.returned])
        if waits and target in held_art:
            target = _moved_to(folder, moves.moved)
        if folder not in marks or target is None:
            continue
        for inner in [m for m in marks if m == folder or m.startswith(f"{folder}/")]:
            kind = marks.pop(inner)
            if not waits:
                set_mark(connection, inner, None)
            moved = f"{target}{inner.removeprefix(folder)}"
            if moved not in marks:
                marks[moved] = kind
                set_mark(connection, moved, kind)


def _folders_with_missing_works(connection: sqlite3.Connection) -> set[str]:
    """Return the folders that works are missing from, with those around them."""
    rows = connection.execute(f"SELECT DISTINCT {FOLDER_OF_PATH} FROM missing_artworks")
    return {
        around
        for (folder,) in rows
        for around in _with_folders_around(folder.removesuffix("/"))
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
