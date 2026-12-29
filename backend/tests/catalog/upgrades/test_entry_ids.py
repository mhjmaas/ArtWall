"""What becomes of the styles, tags, and collections of a catalog from before each had a
hidden ID."""

from __future__ import annotations

import json
import shutil
import sqlite3
from collections.abc import Iterator
from contextlib import closing
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.app import create_app
from artwall.artworks.name_filters import filtered_name
from artwall.artworks.search_text import name_key
from artwall.core.config import Settings
from support.client import rescan, wait_for_initial_scan
from support.edit_requests import USER, detail
from support.list_requests import entry, lists, names, saved_search
from support.recorded_catalog import (
    ART,
    LENT_OUT,
    MOON,
    SEA,
    SKY,
    TREES,
    put_back,
    recorded,
)

# The last structure in which every name stood in the works themselves.
NAMES_IN_WORKS = 17
CURATOR = {"type": "curator"}
MUSEUM = {"type": "source", "name": "Museum", "link": "https://museum.example/1"}
_GROUPS = ("tags", "collections", "removed_tags", "removed_collections")


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    shutil.copytree(ART, tmp_path / "art")
    return Settings(art_root=tmp_path / "art", data_dir=tmp_path / "data")


@pytest.fixture
def old(settings: Settings) -> Iterator[sqlite3.Connection]:
    """A catalog of that structure, to change before Artwall starts on it."""
    put_back(NAMES_IN_WORKS, settings.data_dir)
    path = settings.data_dir / "catalog.sqlite3"
    with closing(sqlite3.connect(path)) as connection:
        yield connection


def store(
    connection: sqlite3.Connection,
    relative_path: str,
    origins: dict[str, Any] | None = None,
    **values: Any,
) -> None:
    """Give a work of the older catalog what it has of the lists."""
    row = {name: json.dumps(one) for name, one in values.items() if name in _GROUPS}
    row |= {name: one for name, one in values.items() if name not in _GROUPS}
    row["origins"] = json.dumps(origins or {})
    columns = ", ".join(f"{name} = :{name}" for name in row)
    for table in ("artworks", "missing_artworks"):
        connection.execute(
            f"UPDATE {table} SET {columns} WHERE relative_path = :path",
            {**row, "path": relative_path},
        )
    connection.commit()


def stored_names(path: Path) -> tuple[dict[str, Any], dict[str, Any]]:
    """Return what the works and the saved searches of an older catalog have, by the keys
    of the names."""

    def keys(value: str) -> list[str]:
        return list(dict.fromkeys(name_key(one) for one in json.loads(value)))

    works = {}
    with closing(sqlite3.connect(path)) as connection:
        connection.row_factory = sqlite3.Row
        tables = "SELECT name FROM sqlite_master WHERE name LIKE '%artworks'"
        for (table,) in connection.execute(tables).fetchall():
            for row in connection.execute(f"SELECT * FROM {table}"):
                origins = json.loads(row["origins"])
                works[row["id"]] = {
                    "style": row["style"] and name_key(row["style"]),
                    **{group: keys(row[group]) for group in _GROUPS},
                    "origins": {
                        group: {
                            name_key(name): origin
                            for name, origin in origins.get(group, {}).items()
                        }
                        for group in ("tags", "collections")
                    },
                }
        searches = {
            row["name"]: {
                "styles": [
                    name and name_key(name)
                    for name in map(filtered_name, json.loads(row["styles"]))
                ],
                "tags": keys(row["tags"]),
                "collections": keys(row["collections"]),
            }
            for row in connection.execute("SELECT * FROM saved_searches")
        }
    return works, searches


def test_every_work_and_saved_search_keeps_its_names(
    settings: Settings, old: sqlite3.Connection
) -> None:
    """With their origins, and with those that a user took off. A missing work too, whose
    names no list has any more."""
    store(
        old,
        SEA,
        {"tags": {"Boats": CURATOR, "salt": MUSEUM}, "fields": {"style": MUSEUM}},
        tags=["Boats", "salt", "Waves"],
        collections=["Top 10", "Hall"],
        removed_tags=["wood", "Clouds"],
        removed_collections=["Attic"],
        style="Marine",
    )
    store(
        old,
        LENT_OUT,
        {"tags": {"craters": USER}, "collections": {"Lent": CURATOR}},
        tags=["craters", "night"],
        collections=["Lent"],
        removed_tags=["moon"],
        style="Unlisted",
    )
    old.execute(
        "INSERT INTO saved_searches (name, styles, tags, collections)"
        " VALUES ('Many', ?, ?, ?)",
        (
            '["~none", "marine", "~~~odd"]',
            '["WAVES", "nowhere"]',
            '["sidecar:hall", "sidecar:Elsewhere"]',
        ),
    )
    old.commit()
    works, searches = stored_names(settings.data_dir / "catalog.sqlite3")
    assert len(works) == 4

    with TestClient(create_app(settings)) as client:
        # A scan that is asked for during the first one is that one, which can have looked
        # through the folder already.
        wait_for_initial_scan(client)
        shutil.copy(MOON, settings.art_root / "Moon.png")
        rescan(client)
        for artwork_id, before in works.items():
            now = client.get(f"/api/art/{artwork_id}").json()
            assert (now["style"] and name_key(now["style"])) == before["style"]
            for group in _GROUPS:
                assert [name_key(one) for one in now[group]] == before[group]
            for group, origins in before["origins"].items():
                found = {
                    name_key(name): origin
                    for name, origin in now["origins"][group].items()
                    if origin != {"type": "file"}
                }
                assert found == origins
        many = saved_search(client, "Many")
        assert many["styles"] == ["~none", "Marine", "~~~odd"]
        assert [name_key(one) for one in many["tags"]] == searches["Many"]["tags"]
        assert many["collections"] == ["sidecar:Hall", "sidecar:Elsewhere"]
        # No list has those that only a search or a tag that was taken off knows.
        assert {"wood", "moon", "nowhere"}.isdisjoint(names(lists(client), "tags"))
        assert {"craters", "Waves"} <= set(names(lists(client), "tags"))


def test_spellings_of_one_name_become_that_of_a_user_or_the_most_used(
    settings: Settings, old: sqlite3.Connection
) -> None:
    """But an entry of the starter lists, or one that a user changed, keeps its own."""
    store(old, SEA, collections=["TOP 10", "attic", "Attic"], tags=["Harbour"])
    store(old, TREES, collections=["Attic", "guests"], tags=["Harbour", "clouds"])
    store(
        old,
        SKY,
        {"collections": {"Guests": USER}},
        collections=["Attic", "Guests"],
    )
    store(old, LENT_OUT, collections=["guests"])
    old.executemany(
        "INSERT INTO list_entries VALUES ('collection', ?, ?, '', 0, 1, 0)",
        [("attic", "attic"), ("guests", "guests")],
    )
    old.commit()

    with TestClient(create_app(settings)) as client:
        rescan(client)
        assert detail(client, SEA)["collections"] == ["Top 10", "Attic"]
        assert detail(client, TREES)["collections"] == ["Attic", "Guests"]
        assert detail(client, TREES)["tags"] == ["harbour", "Clouds"]
        found = lists(client)
        assert {"Attic", "Guests", "Top 10"} <= set(names(found, "collections"))
        assert entry(found, "collections", "Attic")["count"] == 3
        assert entry(found, "collections", "Guests")["from_files"] is True
        options = client.get("/api/art/options").json()["collections"]
        counts = {one["name"]: one["count"] for one in options}
        assert counts == {"Top 10": 1, "Attic": 3, "Guests": 2, "By the sea": 0}


def test_new_files_follow_what_was_renamed_and_removed_before(
    settings: Settings, old: sqlite3.Connection
) -> None:
    old.execute("DELETE FROM list_changes")
    old.executemany(
        "INSERT INTO list_changes VALUES (?, ?, ?)",
        [
            ("tag", "evening", "Dusk"),
            ("tag", "guest picks", None),
            # What it became was removed as unused since.
            ("collection", "quiet", "Calm"),
        ],
    )
    # As a rename leaves the list.
    old.execute("DELETE FROM list_entries WHERE name_key = 'evening'")
    old.execute("INSERT INTO list_entries VALUES ('tag', 'dusk', 'Dusk', '', 1, 0, 1)")
    old.commit()

    with TestClient(create_app(settings)) as client:
        rescan(client)
        assert "Calm" not in names(lists(client), "collections")
        shutil.copy(MOON, settings.art_root / "Moon again.png")
        sidecar = settings.art_root / "Later.json"
        sidecar.write_text(
            '{"tags": ["Evening", "Guest picks"], "collections": ["Quiet"]}',
            encoding="utf-8",
        )
        (settings.art_root / "Later.png").write_bytes(MOON.read_bytes() + b"later")
        rescan(client)
        later = detail(client, "Later.png")
        assert (later["tags"], later["collections"]) == (["Dusk"], ["Calm"])
        assert entry(lists(client), "collections", "Calm")["count"] == 1


@pytest.mark.parametrize("structure", [one for one in recorded() if one < 18])
def test_the_recorded_catalogs_keep_their_names(
    settings: Settings, structure: int
) -> None:
    put_back(structure, settings.data_dir)
    works, _ = stored_names(settings.data_dir / "catalog.sqlite3")
    with TestClient(create_app(settings)) as client:
        rescan(client)
        for item in client.get("/api/art").json()["items"]:
            now = client.get(f"/api/art/{item['id']}").json()
            [before, *_] = [
                one for old_id, one in works.items() if old_id.startswith(item["id"])
            ]
            for group in _GROUPS:
                assert [name_key(one) for one in now[group]] == before[group]
