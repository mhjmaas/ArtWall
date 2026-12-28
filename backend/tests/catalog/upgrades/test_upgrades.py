"""What an update does with the catalog of an older Artwall."""

from __future__ import annotations

import shutil
import sqlite3
from collections.abc import Iterator
from contextlib import closing
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from artwall.app import create_app
from artwall.catalog import schema
from artwall.catalog.schema import STRUCTURE_VERSION
from artwall.catalog.upgrades import steps as upgrades
from artwall.catalog.upgrades.steps import (
    COPY_NAME,
    OLDEST_STRUCTURE,
    CatalogStructureError,
    CatalogUpgradeError,
)
from artwall.core.config import Settings
from support.client import rescan
from support.copies import missing
from support.edit_requests import USER, detail
from support.file_name_requests import file_names
from support.files import file_snapshot
from support.language_requests import speak
from support.list_requests import entry, lists, names, saved_search
from support.lookup_requests import NOWHERE
from support.queue_requests import queue_status
from support.recorded_catalog import (
    ART,
    BELOW_TREES,
    GONE,
    LENT_OUT,
    MOON,
    READ_TREES,
    SEA,
    SKY,
    TREES,
    put_back,
    recorded,
    tables,
)


@pytest.fixture
def recorded_settings(tmp_path: Path) -> Settings:
    shutil.copytree(ART, tmp_path / "art")
    return Settings(
        art_root=tmp_path / "art",
        data_dir=tmp_path / "data",
        # A queue without a model does not tell that it is paused.
        curator_address=f"{NOWHERE}/v1",
        curator_model="any",
    )


def structure_of(path: Path) -> int:
    with closing(sqlite3.connect(path)) as connection:
        structure: int = connection.execute("PRAGMA application_id").fetchone()[0]
    return structure


def expect_everything(client: TestClient) -> None:
    """Check what a user would miss, as the recorded catalog was filled."""
    rescan(client)
    sea = detail(client, SEA)
    assert (sea["title"], sea["artist"], sea["year"]) == (
        "Zeegezicht",
        "Jan Étienne",
        1887,
    )
    assert sea["description"] == "Ships that leave."
    assert sea["collections"] == ["Top 10"]
    assert [tag.casefold() for tag in sea["tags"]] == ["boats"]
    assert sea["origins"]["title"] == USER
    assert (sea["favorite"], detail(client, SKY)["favorite"]) == (False, True)
    assert detail(client, TREES)["kind"] == "art"
    found = lists(client)
    assert entry(found, "tags", "Clouds")["description"] == "Any sky with clouds"
    assert "New name" in names(found, "collections")
    assert "Cubism" not in names(found, "styles")
    search = saved_search(client, "By the sea")
    # As the list spells it, whatever the user typed.
    assert search["tags"] == ["boats"]
    assert search["folders"] == ["Holland"]
    queue = queue_status(client)
    assert queue["state"] == "paused"
    assert queue["counts"]["waiting"] == 1


def test_the_present_structure_is_recorded_as_it_is(tmp_path: Path) -> None:
    """A change of the tables needs a new structure number, a step from the one
    before, and a recorded catalog. See the ADR about updates."""
    assert recorded() == list(range(OLDEST_STRUCTURE, STRUCTURE_VERSION + 1))
    assert set(upgrades.STEPS) == set(range(OLDEST_STRUCTURE, STRUCTURE_VERSION))
    put_back(STRUCTURE_VERSION, tmp_path / "recorded")
    schema.initialize_database(tmp_path, tmp_path / "new.sqlite3")
    recording = tables(tmp_path / "recorded" / "catalog.sqlite3")
    assert tables(tmp_path / "new.sqlite3") == recording


@pytest.mark.parametrize("structure", recorded())
def test_every_released_catalog_keeps_what_a_user_did(
    recorded_settings: Settings, structure: int
) -> None:
    data_dir = recorded_settings.data_dir
    put_back(structure, data_dir)
    with TestClient(create_app(recorded_settings)) as client:
        expect_everything(client)
        # Before that structure, there was nothing to switch on.
        assert file_names(client)["read"] == (structure >= 10)
        assert missing(client) == (int(structure >= 12), int(structure >= 11))
        # Nobody knows how the matches from before that structure were found.
        marked = client.get("/api/art", params={"status": "match-not-confirmed"})
        paths = [one["relative_path"] for one in marked.json()["items"]]
        assert paths == ([TREES] if structure >= 13 else [])
        steps = detail(client, TREES)["curator_steps"]
        assert steps == ([READ_TREES] if structure >= 16 else [])
        below = detail(client, TREES)["artwalls_notes"]
        assert below == ([*BELOW_TREES] if structure >= 17 else [])
        sky = detail(client, SKY)
        if structure >= 18:
            # Renamed, combined, removed, and taken off.
            assert (sky["tags"], sky["removed_tags"]) == (["Dusk"], ["oil"])
            assert {"evening", "night", "snow"}.isdisjoint(names(lists(client), "tags"))
        art_root = recorded_settings.art_root
        (art_root / GONE).parent.mkdir()
        shutil.copy(art_root / SKY, art_root / GONE)
        shutil.copy(MOON, art_root / LENT_OUT)
        rescan(client)
        assert missing(client) == (0, 0)
        assert detail(client, SKY)["favorite"] is True
        assert detail(client, LENT_OUT)["favorite"] == (structure >= 12)
        if structure >= 20:
            assert detail(client, LENT_OUT)["artist"] == "Anna Moon"
            some = saved_search(client, "By some")["artists"]
            assert some == ["Jan Étienne", "Nobody's artist", "~none"]
        speak(client, "nl")
        sea = detail(client, SEA)
        in_dutch = (
            ("Zee", None) if structure >= 21 else ("Zeegezicht", "Ships that leave.")
        )
        assert (sea["title"], sea["description"]) == in_dutch
    assert structure_of(data_dir / "catalog.sqlite3") == STRUCTURE_VERSION
    assert (data_dir / COPY_NAME).exists() == (structure < STRUCTURE_VERSION)
    schema.initialize_database(data_dir, data_dir / "new.sqlite3")
    assert tables(data_dir / "catalog.sqlite3") == tables(data_dir / "new.sqlite3")


@pytest.mark.parametrize("structure", [one for one in recorded() if one < 15])
def test_labels_that_were_words_become_codes(
    recorded_settings: Settings, structure: int
) -> None:
    """Saved searches find what they found: with the old words, the works without an
    artist and those whose artist has these very words."""
    data_dir = recorded_settings.data_dir
    put_back(structure, data_dir)
    with closing(sqlite3.connect(data_dir / "catalog.sqlite3")) as connection:
        connection.execute(
            "UPDATE artworks SET artist = 'Artist unknown',"
            " artist_key = 'artist unknown' WHERE relative_path = ?",
            (TREES,),
        )
        connection.execute(
            "INSERT INTO saved_searches (name, artists, styles, years) VALUES (?,?,?,?)",
            (
                "Old",
                '["Artist unknown", "~none"]',
                '["No style yet"]',
                '["Year unknown"]',
            ),
        )
        connection.execute(
            "INSERT INTO saved_searches (name, years) VALUES (?, ?)",
            ("Eighties", '["1880s", "Before 1600"]'),
        )
        connection.commit()

    with TestClient(create_app(recorded_settings)) as client:

        def found(**filters: str) -> set[str]:
            items = client.get("/api/art", params=filters).json()["items"]
            return {one["relative_path"] for one in items}

        old = saved_search(client, "Old")
        assert old["artists"] == ["~none", "~~Artist unknown", "~~~none"]
        assert old["styles"] == ["~none", "~~No style yet"]
        assert old["years"] == ["no-year"]
        eighties = saved_search(client, "Eighties")
        assert eighties["years"] == ["1880-1889", "before-1600"]
        assert found(collection="saved-search:Old") == {SKY, TREES}
        assert found(collection="saved-search:Eighties") == {SEA}
        assert found(artist="~none") == {SKY}
        assert found(artist="Artist unknown") == {SKY, TREES}
        assert found(year="no-year") == found(year="Year unknown") == {SKY, TREES}


def add_frame(connection: sqlite3.Connection) -> None:
    connection.execute("ALTER TABLE artworks ADD COLUMN wood TEXT")
    connection.execute("UPDATE artworks SET wood = 'oak'")


def add_glass(connection: sqlite3.Connection) -> None:
    connection.execute("ALTER TABLE artworks ADD COLUMN glass TEXT")


def fail(connection: sqlite3.Connection) -> None:
    connection.execute("DELETE FROM saved_searches")
    raise ValueError("no such glass")


def end_too_soon(connection: sqlite3.Connection) -> None:
    connection.executescript("DELETE FROM saved_searches")


@pytest.fixture
def two_later(monkeypatch: pytest.MonkeyPatch) -> Iterator[dict[int, upgrades.Step]]:
    """An Artwall whose structure is two further than the present one."""
    steps: dict[int, upgrades.Step] = {
        STRUCTURE_VERSION: add_frame,
        STRUCTURE_VERSION + 1: add_glass,
    }
    monkeypatch.setattr(upgrades, "STEPS", steps)
    monkeypatch.setattr(schema, "STRUCTURE_VERSION", STRUCTURE_VERSION + 2)
    yield steps


@pytest.mark.usefixtures("two_later")
def test_it_goes_step_by_step_and_keeps_a_copy(recorded_settings: Settings) -> None:
    data_dir = recorded_settings.data_dir
    put_back(STRUCTURE_VERSION, data_dir)
    (data_dir / COPY_NAME).write_bytes(b"of an earlier upgrade")
    for _ in range(2):
        with TestClient(create_app(recorded_settings)) as client:
            expect_everything(client)
    assert structure_of(data_dir / "catalog.sqlite3") == STRUCTURE_VERSION + 2
    assert structure_of(data_dir / COPY_NAME) == STRUCTURE_VERSION
    columns = tables(data_dir / "catalog.sqlite3")["artworks"]
    assert {"wood", "glass"} <= {column[0] for column in columns}
    # The copy is a catalog that the older Artwall can go on with.
    copies = [path.name for path in data_dir.glob("catalog*")]
    assert sorted(copies) == [COPY_NAME, "catalog.sqlite3"]


@pytest.mark.parametrize(
    ("failing", "why"), [(fail, "no such glass"), (end_too_soon, "not authorized")]
)
def test_a_failed_upgrade_leaves_the_catalog_and_tells_where_the_copy_is(
    recorded_settings: Settings,
    two_later: dict[int, upgrades.Step],
    failing: upgrades.Step,
    why: str,
) -> None:
    data_dir = recorded_settings.data_dir
    put_back(STRUCTURE_VERSION, data_dir)
    two_later[STRUCTURE_VERSION + 1] = failing
    before = file_snapshot(data_dir)
    with pytest.raises(CatalogUpgradeError, match=why) as told:
        start(recorded_settings)
    assert str(data_dir / COPY_NAME) in str(told.value)
    after = file_snapshot(data_dir)
    after.pop(COPY_NAME)
    assert after == before
    # The older Artwall goes on where it was.
    with pytest.MonkeyPatch.context() as older:
        older.setattr(schema, "STRUCTURE_VERSION", STRUCTURE_VERSION)
        with TestClient(create_app(recorded_settings)) as client:
            expect_everything(client)


def start(settings: Settings) -> None:
    with TestClient(create_app(settings)):
        pass


@pytest.mark.usefixtures("two_later")
def test_without_a_copy_nothing_is_upgraded(recorded_settings: Settings) -> None:
    data_dir = recorded_settings.data_dir
    put_back(STRUCTURE_VERSION, data_dir)
    # Nothing can replace a folder.
    (data_dir / COPY_NAME).mkdir()
    before = file_snapshot(data_dir)
    with pytest.raises(CatalogUpgradeError, match="could not save a copy"):
        start(recorded_settings)
    assert file_snapshot(data_dir) == before


def test_a_newer_catalog_is_refused_and_left_alone(recorded_settings: Settings) -> None:
    data_dir = recorded_settings.data_dir
    put_back(STRUCTURE_VERSION, data_dir)
    with closing(sqlite3.connect(data_dir / "catalog.sqlite3")) as connection:
        connection.execute(f"PRAGMA application_id = {STRUCTURE_VERSION + 1}")
    before = file_snapshot(data_dir)
    with pytest.raises(CatalogStructureError, match="Update Artwall") as told:
        start(recorded_settings)
    assert "remove" not in str(told.value)
    assert file_snapshot(data_dir) == before
