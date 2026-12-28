"""What the edit form asks about an artist while a user types one."""

from __future__ import annotations

from pathlib import Path

from artwall.catalog.saving.artists import read_alike_artists
from artwall.catalog.schema import initialize_database
from artwall.catalog.snapshot_cache import SnapshotCache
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
