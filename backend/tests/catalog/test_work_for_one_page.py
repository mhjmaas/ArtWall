"""How much of the catalog is read for the page of one artwork, and for the artists of all
art. It is counted in steps of SQLite, which are the same on every computer."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path

import pytest

from artwall.artworks.origins import USER
from artwall.artworks.record import ArtworkRecord
from artwall.artworks.texts import Text
from artwall.artworks.work_texts import with_texts
from artwall.catalog import schema
from artwall.catalog.records import update_record
from artwall.catalog.saving.artists import read_known_artists
from artwall.catalog.store import Catalog
from artwall.core.database import connect_database
from support.queue_runs import record

FEW, MANY = 20, 200
SHOWN = "Art/0000.png"


class Steps:
    """Counts what SQLite does on the connections that it follows."""

    def __init__(self) -> None:
        self.count = 0

    def follow(self, connection: sqlite3.Connection) -> None:
        def one_more() -> int:
            self.count += 1
            return 0

        connection.set_progress_handler(one_more, 1)


def by_file_names(data_dir: Path, works: int, artist: str | None) -> Catalog:
    """Hang art of which only the names of the files tell the artists. The first work is
    curated, with a Dutch title, and is the only one by its artist."""
    catalog = Catalog(data_dir)
    records = [_told(f"Art/{n:04}.png", f"Artist {n % 7}") for n in range(1, works)]
    shown = _told(SHOWN, artist)
    catalog.replace_all([shown, *records])
    catalog.folder_marks.mark("", "art")
    stored = catalog.get(shown.id)
    assert stored is not None
    titled = with_texts(stored, "title", {"nl": Text("De oogst", USER)})
    with catalog.connect() as connection:
        update_record(connection, replace(titled, curation_status="curated"))
    return catalog


def _told(path: str, artist: str | None) -> ArtworkRecord:
    names_read = {"artist": path} if artist else {}
    return replace(record(path), artist=artist, names_read=names_read)


@pytest.mark.parametrize("artist", [None, "Vincent van Gogh"])
def test_whether_a_work_lacks_a_name_takes_no_longer_with_more_art(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, artist: str | None
) -> None:
    """The page shows its details only after this. All texts of the work are there, so
    the names of its artist and lists decide."""

    def steps_for(works: int) -> int:
        catalog = by_file_names(tmp_path / str(works), works, artist)
        shown = catalog.get(record(SHOWN).id, "nl")
        assert shown is not None
        steps = Steps()

        @contextmanager
        def counted(data_dir: Path, db_path: Path) -> Iterator[sqlite3.Connection]:
            with connect_database(data_dir, db_path) as connection:
                steps.follow(connection)
                yield connection

        with monkeypatch.context() as patched:
            patched.setattr(schema, "connect_database", counted)
            state = catalog.translations.by_curator.state_of(shown)
        assert state["is_missing"] == (artist is not None)
        return steps.count

    few, many = steps_for(FEW), steps_for(MANY)

    assert few > 0
    assert many < 1.5 * few


def test_artists_from_file_names_do_not_go_through_all_files_for_each_work(
    tmp_path: Path,
) -> None:
    def steps_for(works: int) -> int:
        catalog = by_file_names(tmp_path / str(works), works, "Vincent van Gogh")
        steps = Steps()
        with catalog.connect() as connection:
            steps.follow(connection)
            known = read_known_artists(connection, without="")
        assert len(known.names) == 8
        return steps.count

    few, many = steps_for(FEW), steps_for(MANY)

    # Ten times the art is ten times the work, and not a hundred times.
    assert few > 0
    assert many < 1.5 * (MANY / FEW) * few
