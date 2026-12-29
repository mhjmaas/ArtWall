"""A copy of the catalog for a trial of the Curator, which can be in another language
than Artwall, and what a work would be there once a curation is saved.

Everything that shows follows the language of the catalog: the titles, the names of
artists, and the lists. So the trial gets a catalog of its own that is in its language,
and the user's stays as it is.

What the user changes meanwhile counts in a trial as well, above all what they hide from
the Curator. So the copy is made anew after every snapshot of the user's catalog, and
nothing has to know which parts of it matter."""

from __future__ import annotations

import shutil
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from artwall.artworks.record import ArtworkRecord
from artwall.artworks.texts import Texts
from artwall.catalog.lists.artists.stored import read_artist
from artwall.catalog.queries import read_artwork
from artwall.catalog.saving.choices import EVERYTHING
from artwall.catalog.saving.curation import Curation, NotArtError
from artwall.catalog.saving.works import save_curation
from artwall.catalog.store import Catalog
from artwall.catalog.texts.language_store import CatalogLanguage
from artwall.catalog.trial_folders import own_folder
from artwall.core.database import save_copy


class CopiedCatalog:
    """The user's catalog as it is now, in the language of a trial."""

    def __init__(self, users: Catalog, folder: Path, language: str) -> None:
        self._users = users
        self._language = CatalogLanguage(users.data_dir)
        self._folder = folder
        self._shows_in = language
        self._turn = threading.Lock()
        self._copies: list[Catalog] = []
        self._snapshot = -1

    def current(self) -> Catalog:
        """Return a copy that has all that the user changed until now."""
        with self._turn:
            snapshot = self._language.shown().snapshot
            if snapshot != self._snapshot:
                self._copy_again()
                # A change that came in between is only copied once more.
                self._snapshot = snapshot
            return self._copies[-1]

    def _copy_again(self) -> None:
        # A file of its own each time, because somebody can still read the one before.
        name = str(int(self._copies[-1].data_dir.name) + 1) if self._copies else "1"
        copy = Catalog(self._folder / name)
        copy.data_dir.mkdir()
        with self._users.connect() as connection:
            save_copy(connection, copy.db_path)
        CatalogLanguage(copy.data_dir).show_in(self._shows_in)
        self._copies.append(copy)
        while len(self._copies) > 2:
            shutil.rmtree(self._copies.pop(0).data_dir, ignore_errors=True)


@contextmanager
def copied_catalog(
    users: Catalog, around: Path, language: str
) -> Iterator[CopiedCatalog]:
    """Return the user's catalog in a language. The copies are in a folder of their own
    in the one around them, for as long as they are used."""
    with own_folder(around) as folder:
        copied = CopiedCatalog(users, folder, language)
        copied.current()
        yield copied


@dataclass(frozen=True)
class WouldBe:
    """A work as it would be once a curation is saved."""

    record: ArtworkRecord
    artist_names: Texts
    """What its artist would be called, by language."""


def as_it_would_be(
    copy: Catalog, artwork_id: str, curation: Curation
) -> WouldBe | None:
    """Return what saving a curation makes of a work, or None when that is unknown or no
    art any more. It is saved in the copy and taken back, so that the next work finds
    nothing of it."""
    with copy.connect() as connection:
        connection.execute("BEGIN IMMEDIATE")
        try:
            saved = save_curation(
                connection, artwork_id, curation, EVERYTHING, publish=False
            )
            record = saved and read_artwork(connection, saved.id)
            if record is None:
                return None
            [artist_id] = connection.execute(
                "SELECT artist_id FROM artworks WHERE id = ?", (record.id,)
            ).fetchone()
            names = (
                {} if artist_id is None else read_artist(connection, artist_id).names
            )
            return WouldBe(record, names)
        except NotArtError:
            return None
        finally:
            connection.rollback()
