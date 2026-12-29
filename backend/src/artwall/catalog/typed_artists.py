"""What the edit form asks about an artist while a user types one."""

from __future__ import annotations

from pathlib import Path

from artwall.catalog.lists.artists.same_artist import (
    SameArtistQuestion,
    same_artist_question,
)
from artwall.catalog.queries import find_row
from artwall.catalog.saving.artists import read_alike_artists
from artwall.catalog.schema import initialize_database
from artwall.catalog.snapshot_cache import SnapshotCache
from artwall.catalog.texts.language import shown_language
from artwall.core.database import connect_database


class TypedArtists:
    """Looks up in the catalog's database what a name means that is not saved yet."""

    def __init__(self, data_dir: Path) -> None:
        self.data_dir = data_dir
        self.db_path = data_dir / "catalog.sqlite3"
        self._alike = SnapshotCache(read_alike_artists)

    def like(self, typed: str) -> list[str]:
        """Return the artists whose names are like what somebody typed so far."""
        initialize_database(self.data_dir, self.db_path)
        with connect_database(self.data_dir, self.db_path) as connection:
            connection.execute("BEGIN")
            artists = self._alike.read(connection)
        return artists.like_typed(typed)

    def same_as(
        self, artwork_id: str, typed: str, language: str | None = None
    ) -> SameArtistQuestion | None:
        """Return the question whether a name that is typed for the artist of a work is
        of the same artist, or None when there is nothing to ask. The work can be
        missing, and have the Artwork ID from before its file changed. The language is
        that of the form, or else the chosen one."""
        initialize_database(self.data_dir, self.db_path)
        with connect_database(self.data_dir, self.db_path) as connection:
            connection.execute("BEGIN")
            row = find_row(connection, artwork_id)
            return same_artist_question(
                connection,
                artwork_id if row is None else row["id"],
                typed,
                language or shown_language(connection),
            )
