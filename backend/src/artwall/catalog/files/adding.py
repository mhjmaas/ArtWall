"""Adding one new work to the catalog, without a scan.

The catalog is afterwards as a scan of the same files would leave it, apart from what
the user chose. Only what one work needs is changed, because publishing all works of a
large library again takes seconds.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Collection, Iterator
from dataclasses import replace
from pathlib import Path
from typing import Protocol

from artwall.art_root.file_names import title_fallback
from artwall.art_root.new_picture import ToldDetails, read_told_details
from artwall.art_root.scanner import ImageFile
from artwall.artworks.origins import FILE
from artwall.artworks.record import ArtworkKind, ArtworkRecord
from artwall.catalog.edit import (
    ArtworkEdit,
    add_to_lists,
    spelled_as_listed,
    with_changes,
)
from artwall.catalog.file_names import is_reading
from artwall.catalog.files.folders import parent_of
from artwall.catalog.files.hanging import hang
from artwall.catalog.files.returning import KnownWork, bring_back, find_known
from artwall.catalog.files.table import read_places
from artwall.catalog.filters.conditions import Condition, file_is_inside
from artwall.catalog.folder_marks import (
    UNMARKED_ROOT,
    apply_folder_marks,
    has_folder,
    mark_of,
    read_marks,
    set_mark,
)
from artwall.catalog.lists.entries import add_entry
from artwall.catalog.lists.from_files import add_names_in_use, tags_following_lists
from artwall.catalog.queries import read_artworks
from artwall.catalog.queue.entries import add as add_to_queue
from artwall.catalog.queue.entries import tidy, was_started
from artwall.catalog.schema import initialize_database
from artwall.catalog.snapshot import advance_snapshot
from artwall.core.database import connect_database
from artwall.languages.offered import NOT_KNOWN


class AlreadyThereError(Exception):
    """A work on the wall is this very file."""

    def __init__(self, artwork_id: str) -> None:
        super().__init__(artwork_id)
        self.artwork_id = artwork_id


class KnownOtherwiseError(Exception):
    """The work of this file went missing, or a missing one is gone, since the user
    filled in the form."""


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

    def __init__(self, data_dir: Path, art_root: Path) -> None:
        self.data_dir = data_dir
        self.art_root = art_root
        self.db_path = data_dir / "catalog.sqlite3"

    def has_art(self) -> bool:
        """Tell whether any work hangs on the wall."""
        initialize_database(self.data_dir, self.db_path)
        with connect_database(self.data_dir, self.db_path) as connection:
            row = connection.execute("SELECT 1 FROM artworks LIMIT 1").fetchone()
            return row is not None

    def known(self, sha256: str) -> KnownWork | None:
        """Return the work that a file with this content is of, if there is one."""
        initialize_database(self.data_dir, self.db_path)
        with connect_database(self.data_dir, self.db_path) as connection:
            connection.execute("BEGIN")
            return find_known(connection, self.art_root, sha256)

    def known_names(self, folder: str, returning: KnownWork | None) -> set[str]:
        """Return the names of the files that the catalog knows in a folder, but not of
        the missing work that is to return there."""
        initialize_database(self.data_dir, self.db_path)
        with connect_database(self.data_dir, self.db_path) as connection:
            return _known_names(connection, folder, returning)

    def told_by(self, picture: Path, name: str) -> ToldDetails:
        """Return the details that a picture and its name tell, as a scan would read
        them now."""
        initialize_database(self.data_dir, self.db_path)
        with connect_database(self.data_dir, self.db_path) as connection:
            told = read_told_details(picture, name, bool(is_reading(connection)))
            return replace(told, tags=tags_following_lists(connection, told.tags))

    def add(
        self,
        file: NewFile,
        edit: ArtworkEdit,
        holds: ArtworkKind | None = None,
        *,
        returns: bool = False,
    ) -> ArtworkRecord:
        """Add a new work with everything that belongs to it, or bring a missing one
        back, with what the user changed in the form, and give its file its name last.
        Without a kind in the edit, that follows its folder. What a new or empty folder
        holds marks it.

        Raises AlreadyThereError, KnownOtherwiseError unless a work is missing as the
        caller says, KindNotChosenError, HoldsNotChosenError, and what giving the name
        raises. Then the catalog is as it was, and the caller takes the file away.
        """
        initialize_database(self.data_dir, self.db_path)
        with connect_database(self.data_dir, self.db_path) as connection:
            connection.execute("BEGIN IMMEDIATE")
            returning = find_known(connection, self.art_root, file.sha256)
            if returning and not returning.is_missing:
                raise AlreadyThereError(returning.work.id)
            if returns != (returning is not None):
                raise KnownOtherwiseError
            edit = _with_folder_marked(connection, file, edit, holds, returning)
            known = _known_names(connection, file.folder, returning)
            for name in file.free_names(known):
                connection.execute("SAVEPOINT under_this_name")
                work = _hang(connection, file, name, edit, returning)
                try:
                    named = file.give_name(name)
                except FileExistsError:
                    # Its title and its place on the wall can follow its name.
                    connection.execute("ROLLBACK TO under_this_name")
                    continue
                _follow_file(connection, work, named)
                return next(iter(read_artworks(connection, [work])))
        raise FileExistsError(f"No name is free in {file.folder}")


def _known_names(
    connection: sqlite3.Connection, folder: str, returning: KnownWork | None
) -> set[str]:
    # A file that was just deleted is still a work until the next scan.
    inside = (
        file_is_inside([folder])
        if folder
        else Condition("missing = 0 AND instr(relative_path, '/') = 0")
    )
    paths = connection.execute(
        f"SELECT relative_path FROM artwork_files WHERE {inside.sql}"
        " AND artwork_id IS NOT ?",
        (*inside.values, returning and returning.work.id),
    )
    return {path.rpartition("/")[2] for (path,) in paths if parent_of(path) == folder}


def _with_folder_marked(
    connection: sqlite3.Connection,
    file: NewFile,
    edit: ArtworkEdit,
    holds: ArtworkKind | None,
    returning: KnownWork | None,
) -> ArtworkEdit:
    """Mark a new or empty folder with what the user said that it holds, and return the
    edit. When it has artwork by now, its mark stays, and what the user said is the kind
    of this work alone. The art root is never marked by one picture."""
    marks = read_marks(connection)
    mark = mark_of(file.folder, marks)
    has_kind = edit.changes.get("kind") is not None or (
        returning is not None and _brings_kind(returning, edit)
    )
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


def _brings_kind(returning: KnownWork, edit: ArtworkEdit) -> bool:
    """Tell whether a missing work has a kind whatever its new folder says: one that the
    user chose for it once and leaves, or one of an earlier folder."""
    own = "kind" in returning.work.origins.fields and "kind" not in edit.changes
    return own or returning.earlier_kind is not None


def _hang(
    connection: sqlite3.Connection,
    file: NewFile,
    name: str,
    edit: ArtworkEdit,
    returning: KnownWork | None,
) -> str:
    """Add the work with its file under this name, and return its Artwork ID."""
    if returning is None:
        work = _hang_new(connection, file, name, edit)
    else:
        work = _hang_again(connection, file, name, edit)
    # An earlier work had this content. Its address leads to this one from now on.
    connection.execute("DELETE FROM former_ids WHERE former_id = ?", (work.id,))
    if work.curation_status == "not-curated" and was_started(connection):
        add_to_queue(connection, [work.id], "chosen", None)
    # The time of the last scan stays, because scans trust older files by it.
    connection.execute(
        "UPDATE catalog_commit SET count = (SELECT count(*) FROM artworks)"
    )
    advance_snapshot(connection)
    return work.id


def _hang_new(
    connection: sqlite3.Connection, file: NewFile, name: str, edit: ArtworkEdit
) -> ArtworkRecord:
    mark = mark_of(file.folder, read_marks(connection))
    if edit.changes.get("kind") is None and mark is None:
        raise KindNotChosenError
    folder_kind = mark or UNMARKED_ROOT
    work = replace(file.described_as(name), folder_kind=folder_kind, kind=folder_kind)
    work = _finished(with_changes(work, spelled_as_listed(connection, work, edit)))
    for tag in work.tags:
        if tag not in work.origins.tags:
            add_entry(
                connection,
                "tag",
                tag,
                language=NOT_KNOWN,
                origin=FILE,
                from_files=True,
            )
    add_to_lists(connection, work)
    hang(connection, work, mark)
    _take_missing_copies(connection, work)
    return work


def _hang_again(
    connection: sqlite3.Connection, file: NewFile, name: str, edit: ArtworkEdit
) -> ArtworkRecord:
    is_changed = False

    def change(before: ArtworkRecord) -> ArtworkRecord:
        nonlocal is_changed
        work = with_changes(before, spelled_as_listed(connection, before, edit))
        is_changed = work != before
        return _finished(work) if is_changed else before

    work = bring_back(connection, file.described_as(name), change)
    marks = {place.mark for place in read_places(connection, [work.id])[work.id]}
    if (
        "kind" not in work.origins.fields
        and mark_of(file.folder, read_marks(connection)) is None
        and marks <= {None, "art"}
    ):
        raise KindNotChosenError
    add_names_in_use(connection)
    if is_changed:
        add_to_lists(connection, work)
    tidy(connection)
    return work


def _finished(work: ArtworkRecord) -> ArtworkRecord:
    """Return a work as it is saved after the user filled in the form."""
    work = _called_after_file(work)
    if not _is_all_filled_in(work):
        return work
    return replace(work, curation_status="checked-by-you", match_not_confirmed=False)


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
