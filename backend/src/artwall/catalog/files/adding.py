"""Adding one new work to the catalog, without a scan.

The catalog is afterwards as a scan of the same files would leave it, apart from what
the user chose. Only what one work needs is changed, because publishing all works of a
large library again takes seconds.
"""

from __future__ import annotations

import sqlite3
from bisect import bisect
from collections.abc import Collection, Iterator
from dataclasses import replace
from pathlib import Path
from typing import Protocol

from artwall.art_root.file_names import title_fallback
from artwall.art_root.new_picture import ToldDetails, read_told_details
from artwall.art_root.scanner import ImageFile
from artwall.artworks.record import ArtworkKind, ArtworkRecord, make_artwork_id
from artwall.artworks.search_text import search_paths
from artwall.artworks.wall_order import wall_key
from artwall.catalog.codec import row_from_record
from artwall.catalog.conditions import Condition, file_is_inside
from artwall.catalog.edit import (
    ArtworkEdit,
    add_to_lists,
    spelled_as_listed,
    with_changes,
)
from artwall.catalog.file_names import is_reading
from artwall.catalog.files.folders import parent_of
from artwall.catalog.files.table import StoredFile, add_files
from artwall.catalog.folder_marks import (
    UNMARKED_ROOT,
    apply_folder_marks,
    has_folder,
    mark_of,
    read_marks,
    set_mark,
)
from artwall.catalog.lists.changes import tags_following_lists
from artwall.catalog.lists.entries import add_entry
from artwall.catalog.queries import read_artworks
from artwall.catalog.queue.entries import add as add_to_queue
from artwall.catalog.queue.entries import tidy, was_started
from artwall.catalog.schema import initialize_database
from artwall.catalog.snapshot import advance_snapshot
from artwall.core.database import connect_database


class AlreadyThereError(Exception):
    """A work on the wall is this very file."""

    def __init__(self, artwork_id: str) -> None:
        super().__init__(artwork_id)
        self.artwork_id = artwork_id


class KnownAsMissingError(Exception):
    """A missing work is this very file."""


class KindNotChosenError(Exception):
    """No folder around the picture says what it is, and neither did the user."""


class HoldsNotChosenError(Exception):
    """Nor did the user say what the new or empty folder holds that the picture is in."""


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


class ArtAdder:
    """Adds works to the SQLite database of the catalog."""

    def __init__(self, data_dir: Path) -> None:
        self.data_dir = data_dir
        self.db_path = data_dir / "catalog.sqlite3"

    def has_art(self) -> bool:
        """Tell whether any work hangs on the wall."""
        initialize_database(self.data_dir, self.db_path)
        with connect_database(self.data_dir, self.db_path) as connection:
            row = connection.execute("SELECT 1 FROM artworks LIMIT 1").fetchone()
            return row is not None

    def check_new(self, sha256: str) -> None:
        """Raise AlreadyThereError or KnownAsMissingError for a file that the catalog
        has a work of."""
        initialize_database(self.data_dir, self.db_path)
        with connect_database(self.data_dir, self.db_path) as connection:
            _check_new(connection, sha256)

    def known_names(self, folder: str) -> set[str]:
        """Return the names of the files that the catalog knows in a folder."""
        initialize_database(self.data_dir, self.db_path)
        with connect_database(self.data_dir, self.db_path) as connection:
            return _known_names(connection, folder)

    def told_by(self, picture: Path, name: str) -> ToldDetails:
        """Return the details that a picture and its name tell, as a scan would read
        them now."""
        initialize_database(self.data_dir, self.db_path)
        with connect_database(self.data_dir, self.db_path) as connection:
            told = read_told_details(picture, name, bool(is_reading(connection)))
            return replace(told, tags=tags_following_lists(connection, told.tags))

    def add(
        self, file: NewFile, edit: ArtworkEdit, holds: ArtworkKind | None = None
    ) -> ArtworkRecord:
        """Add a new work with everything that belongs to it, and what the user changed
        in the form, and give its file its name last. Without a kind in the edit, that
        follows its folder. What a new or empty folder holds marks it.

        Raises AlreadyThereError, KnownAsMissingError, KindNotChosenError,
        HoldsNotChosenError, and what giving the name raises. Then the catalog is as it
        was, and the caller takes the file away.
        """
        initialize_database(self.data_dir, self.db_path)
        with connect_database(self.data_dir, self.db_path) as connection:
            connection.execute("BEGIN IMMEDIATE")
            _check_new(connection, file.sha256)
            edit = _with_folder_marked(connection, file, edit, holds)
            for name in file.free_names(_known_names(connection, file.folder)):
                connection.execute("SAVEPOINT under_this_name")
                work = _hang(connection, file, name, edit)
                try:
                    named = file.give_name(name)
                except FileExistsError:
                    # Its title and its place on the wall can follow its name.
                    connection.execute("ROLLBACK TO under_this_name")
                    continue
                _follow_file(connection, work, named)
                return next(iter(read_artworks(connection, [work])))
        raise FileExistsError(f"No name is free in {file.folder}")


def _check_new(connection: sqlite3.Connection, sha256: str) -> None:
    artwork_id = make_artwork_id(sha256)
    for table, error in (
        ("artworks", AlreadyThereError(artwork_id)),
        ("missing_artworks", KnownAsMissingError()),
    ):
        row = connection.execute(f"SELECT 1 FROM {table} WHERE id = ?", (artwork_id,))
        if row.fetchone() is not None:
            raise error


def _known_names(connection: sqlite3.Connection, folder: str) -> set[str]:
    # A file that was just deleted is still a work until the next scan.
    inside = (
        file_is_inside([folder])
        if folder
        else Condition("missing = 0 AND instr(relative_path, '/') = 0")
    )
    paths = connection.execute(
        f"SELECT relative_path FROM artwork_files WHERE {inside.sql}", inside.values
    )
    return {path.rpartition("/")[2] for (path,) in paths if parent_of(path) == folder}


def _with_folder_marked(
    connection: sqlite3.Connection,
    file: NewFile,
    edit: ArtworkEdit,
    holds: ArtworkKind | None,
) -> ArtworkEdit:
    """Mark a new or empty folder with what the user said that it holds, and return the
    edit. When it has artwork by now, its mark stays, and what the user said is the kind
    of this work alone. The art root is never marked by one picture."""
    marks = read_marks(connection)
    mark = mark_of(file.folder, marks)
    has_kind = edit.changes.get("kind") is not None
    is_empty = file.folder_is_new or not has_folder(connection, file.folder)
    if is_empty:
        if holds is None and mark is None and not has_kind:
            raise HoldsNotChosenError
        if holds is not None and holds != marks.get(file.folder):
            set_mark(connection, file.folder, holds)
            # Files that are missing from it get the mark too.
            apply_folder_marks(connection)
            tidy(connection)
    elif holds not in (None, mark) and not has_kind:
        return replace(edit, changes={**edit.changes, "kind": holds})
    return edit


def _hang(
    connection: sqlite3.Connection, file: NewFile, name: str, edit: ArtworkEdit
) -> str:
    """Add the work with its file under this name, and return its Artwork ID."""
    mark = mark_of(file.folder, read_marks(connection))
    if edit.changes.get("kind") is None and mark is None:
        raise KindNotChosenError
    folder_kind = mark or UNMARKED_ROOT
    work = replace(
        file.described_as(name), folder_kind=folder_kind, kind=folder_kind
    )
    work = with_changes(work, spelled_as_listed(connection, work, edit))
    work = _called_after_file(work)
    if _is_all_filled_in(work):
        work = replace(work, curation_status="checked-by-you")
    rank = _make_room(connection, work.relative_path)
    _insert(connection, work, rank)
    add_files(
        connection,
        [
            StoredFile(
                artwork_id=work.id,
                relative_path=work.relative_path,
                sha256=work.sha256,
                file_size=work.file_size,
                modified_at=work.modified_at,
                missing=False,
                mark=mark,
            )
        ],
    )
    connection.execute(
        "UPDATE artwork_files SET file_order = ? WHERE artwork_id = ?", (rank, work.id)
    )
    _take_missing_copies(connection, work)
    for tag in work.tags:
        if tag not in work.origins.tags:
            add_entry(connection, "tag", tag, from_files=True)
    add_to_lists(connection, work)
    # An earlier work had this content. Its address leads to this one from now on.
    connection.execute("DELETE FROM former_ids WHERE former_id = ?", (work.id,))
    if work.curation_status != "checked-by-you" and was_started(connection):
        add_to_queue(connection, [work.id], "chosen", None)
    # The time of the last scan stays, because scans trust older files by it.
    connection.execute(
        "UPDATE catalog_commit SET count = (SELECT count(*) FROM artworks)"
    )
    advance_snapshot(connection)
    return work.id


def _called_after_file(work: ArtworkRecord) -> ArtworkRecord:
    """Give a work without a title the name of its file, as a scan does, and forget that
    a name told what the user changed since."""
    names_read = {
        field: path
        for field, path in work.names_read.items()
        if field not in work.origins.fields
    }
    if work.title:
        return replace(work, names_read=names_read)
    if "title" not in work.origins.fields:
        names_read["title"] = work.relative_path
    return replace(
        work,
        title=title_fallback(work.relative_path),
        title_from_name=True,
        names_read=names_read,
    )


def _is_all_filled_in(work: ArtworkRecord) -> bool:
    """Tell whether the Curator would have nothing to find, wherever it came from."""
    return bool(work.artist and work.year and work.style and work.description)


def _make_room(connection: sqlite3.Connection, relative_path: str) -> int:
    """Let the works after a new file hang one place further, and return its rank."""
    paths = [
        path
        for (path,) in connection.execute(
            "SELECT relative_path FROM artwork_files WHERE missing = 0"
            " ORDER BY file_order"
        )
    ]
    rank = bisect(paths, wall_key(relative_path), key=wall_key)
    connection.execute(
        "UPDATE artwork_files SET file_order = file_order + 1"
        " WHERE missing = 0 AND file_order >= ?",
        (rank,),
    )
    connection.execute(
        "UPDATE artworks SET catalog_order = catalog_order + 1"
        " WHERE catalog_order >= ?",
        (rank,),
    )
    return rank


def _insert(connection: sqlite3.Connection, work: ArtworkRecord, rank: int) -> None:
    values = {
        **row_from_record(work),
        "catalog_order": rank,
        "search_paths": search_paths([work.relative_path]),
    }
    connection.execute(
        f"INSERT INTO artworks ({', '.join(values)})"
        f" VALUES ({', '.join(f':{column}' for column in values)})",
        values,
    )


def _take_missing_copies(connection: sqlite3.Connection, work: ArtworkRecord) -> None:
    """Let the missing copies with this content belong to the work, as a scan does.

    They are of another work, which went on with other content while they were away. The
    marks of their folders count for the kind of the work that they belong to."""
    connection.execute(
        "DELETE FROM artwork_files WHERE missing = 1 AND sha256 = ?"
        " AND relative_path = ?",
        (work.sha256, work.relative_path),
    )
    taken = connection.execute(
        "UPDATE OR REPLACE artwork_files SET artwork_id = ?"
        " WHERE missing = 1 AND sha256 = ?",
        (work.id, work.sha256),
    ).rowcount
    if taken:
        apply_folder_marks(connection)
        tidy(connection)


def _follow_file(
    connection: sqlite3.Connection, artwork_id: str, file: ImageFile
) -> None:
    """Keep the size and the time that the file has under its own name."""
    for table, column in (("artworks", "id"), ("artwork_files", "artwork_id")):
        connection.execute(
            f"UPDATE {table} SET file_size = ?, modified_at = ?"
            f" WHERE {column} = ? AND relative_path = ?",
            (file.size, file.modified_at, artwork_id, file.relative_path),
        )
