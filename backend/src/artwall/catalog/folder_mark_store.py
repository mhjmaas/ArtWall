"""Reading and changing the marks of folders, in the catalog's database."""

from __future__ import annotations

from pathlib import Path

from artwall.artworks.record import ArtworkKind
from artwall.catalog.files.folders import count_folders, count_in
from artwall.catalog.folder_marks import (
    FolderKinds,
    apply_folder_marks,
    folder_kinds,
    has_folder,
    read_marks,
    set_mark,
)
from artwall.catalog.queue.entries import tidy
from artwall.catalog.schema import initialize_database
from artwall.catalog.snapshot import advance_snapshot
from artwall.catalog.texts.works import hold_nothing_back
from artwall.core.database import connect_database


class UnknownFolderError(LookupError):
    """Raised for a folder that holds no artwork."""


class FolderMarkStore:
    """Keep what each folder holds in the same SQLite database as the catalog."""

    def __init__(self, data_dir: Path) -> None:
        self.data_dir = data_dir
        self.db_path = data_dir / "catalog.sqlite3"

    def folders(self) -> FolderKinds:
        """Return every folder with what it holds, and the artworks by kind."""
        initialize_database(self.data_dir, self.db_path)
        with connect_database(self.data_dir, self.db_path) as connection:
            connection.execute("BEGIN")
            return folder_kinds(connection)

    def marked_folders(self) -> tuple[dict[str, int], dict[str, ArtworkKind]]:
        """Return how many artworks each folder holds, and the mark of every folder
        that has one."""
        initialize_database(self.data_dir, self.db_path)
        with connect_database(self.data_dir, self.db_path) as connection:
            connection.execute("BEGIN")
            return dict(count_folders(connection)), read_marks(connection)

    def count_and_marks(self, folder: str) -> tuple[int, dict[str, ArtworkKind]]:
        """Return how many artworks one folder holds, and the mark of every folder that
        has one."""
        initialize_database(self.data_dir, self.db_path)
        with connect_database(self.data_dir, self.db_path) as connection:
            connection.execute("BEGIN")
            return count_in(connection, folder), read_marks(connection)

    def mark(self, folder: str, kind: ArtworkKind | None) -> FolderKinds:
        """Mark what a folder holds, or let it follow the one around it with None.

        Its artworks get their kind at once, except for those with one of their own.
        Those that are no art any more leave the Curator's queue, and it looks again at
        what of the others it may translate.
        """
        initialize_database(self.data_dir, self.db_path)
        with connect_database(self.data_dir, self.db_path) as connection:
            connection.execute("BEGIN IMMEDIATE")
            if not has_folder(connection, folder):
                raise UnknownFolderError(folder)
            set_mark(connection, folder, kind)
            apply_folder_marks(connection)
            hold_nothing_back(connection)
            tidy(connection)
            advance_snapshot(connection)
            return folder_kinds(connection)
