"""External API tests for the folders and collections that can filter the wall."""

from __future__ import annotations

import shutil
import sqlite3
import threading
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

import pytest
from fastapi.testclient import TestClient

from artwall.app import create_app
from artwall.catalog.store import Catalog
from artwall.core.addresses import from_address
from artwall.core.config import Settings
from support.artist_names import call_artist, forget_the_language
from support.client import ClientFactory, rescan, wait_for_initial_scan
from support.edit_requests import save
from support.files import make_image, put_in
from support.language_requests import speak
from support.list_requests import alphabetical


def options_of(client: TestClient) -> dict[str, Any]:
    """Return the filter options of the current catalog."""
    response = client.get("/api/art/options")
    assert response.status_code == 200
    options: dict[str, Any] = response.json()
    return options


def counts_of(options: dict[str, Any]) -> dict[str, int]:
    """Return the count of each collection by its source and name."""
    return {
        f"{option['source']}:{option['name']}": option["count"]
        for option in options["collections"]
    }


def cover_path(client: TestClient, option: dict[str, Any]) -> str:
    """Return the relative path of the artwork on an option's cover."""
    query = parse_qs(urlsplit(option["cover"]["thumbnail_url"]).query)
    work = client.get(f"/api/art/{from_address(query['id'][0])}").json()
    assert work["sha256"] == option["cover"]["sha256"]
    return str(work["relative_path"])


def test_folders_count_their_descendants_in_wall_order(
    client: TestClient, art_root: Path
) -> None:
    """Every folder is listed after its parent, with everything below it."""
    for name in ("Set 10", "Set 2/Deep/Deeper", "Set 2"):
        make_image(art_root / name / "Work.png", (len(name), 2, 3))
    make_image(art_root / "Loose.png", (9, 9, 9))
    page = rescan(client)

    options = options_of(client)
    assert options["folders"] == [
        {"folder": "Albums", "count": 3},
        {"folder": "Albums/Nested", "count": 1},
        {"folder": "Set 2", "count": 2},
        {"folder": "Set 2/Deep", "count": 1},
        {"folder": "Set 2/Deep/Deeper", "count": 1},
        {"folder": "Set 10", "count": 1},
    ]
    assert options["snapshot"] == page["snapshot"]
    for option in options["folders"]:
        matches = client.get("/api/art", params={"folder": option["folder"]})
        assert matches.json()["total"] == option["count"]


def test_collections_have_a_count_and_a_cover_of_their_own(
    art_root: Path, client_factory: ClientFactory
) -> None:
    """A cover is the first artwork on the wall that no other collection shows."""
    put_in(art_root / "Albums" / "Sunset_One.jpg", "Sea", "Sea", "Warm", "Zest")
    put_in(art_root / "Albums" / "Nested" / "Blue-Ray.png", "Sea")
    with client_factory() as client:
        options = options_of(client)
        assert counts_of(options) == {
            "sidecar:Sea": 2,
            "sidecar:Warm": 1,
            "sidecar:Zest": 1,
        }
        assert [cover_path(client, option) for option in options["collections"]] == [
            "Albums/Nested/Blue-Ray.png",
            "Albums/Sunset_One.jpg",
            "Albums/Sunset_One.jpg",
        ]
        for option in options["collections"]:
            assert client.get(option["cover"]["thumbnail_url"]).status_code == 200
        assert options["favorites"] == {"count": 0, "cover": None}


def test_favorites_are_counted_as_they_change(client: TestClient) -> None:
    """Marking an artwork shows at once, without another scan."""
    items = client.get("/api/art").json()["items"]
    for item in reversed(items[1:]):
        client.put(f"/api/art/{item['id']}/favorite", json={"favorite": True})
    favorites = options_of(client)["favorites"]
    assert favorites["count"] == 2
    assert cover_path(client, favorites) == items[1]["relative_path"]


def test_saved_searches_count_what_they_find_now(
    art_root: Path, client_factory: ClientFactory
) -> None:
    """Counts and covers follow the predicate and every published scan."""
    put_in(art_root / "Albums" / "Sunset_One.jpg", "Sea")
    with client_factory() as client:

        def save(method: str, name: str, **predicate: object) -> None:
            path = "/api/saved-searches" + (f"/{name}" if method == "PUT" else "")
            saved = client.request(method, path, json={"name": name, **predicate})
            assert saved.is_success

        save("POST", "Sea", query="blue")
        save(
            "POST", "Nested sea", folders=["Albums/Nested"], collections=["sidecar:Sea"]
        )
        save("POST", "Everything")
        options = options_of(client)
        assert counts_of(options) == {
            "saved-search:Everything": 3,
            "saved-search:Nested sea": 0,
            "saved-search:Sea": 1,
            "sidecar:Sea": 1,
        }
        by_count = {option["count"]: option for option in options["collections"]}
        assert by_count[0]["cover"] is None
        assert cover_path(client, by_count[3]) == "Albums/Dawn.jpg"

        save("PUT", "Sea", query="sunset dawn")
        assert counts_of(options_of(client))["saved-search:Sea"] == 0
        save("PUT", "Sea", query="albums")
        assert counts_of(options_of(client))["saved-search:Sea"] == 3

        make_image(art_root / "Albums" / "Another.png", (1, 2, 3))
        rescan(client)
        sea = next(
            option
            for option in options_of(client)["collections"]
            if option["name"] == "Sea" and option["source"] == "saved-search"
        )
        assert sea["count"] == 4
        assert cover_path(client, sea) == "Albums/Another.png"

        assert client.delete("/api/saved-searches/Sea").status_code == 204
        assert "saved-search:Sea" not in counts_of(options_of(client))


def test_batches_leave_the_filter_options_out(client: TestClient) -> None:
    """The options describe the whole catalog and are only loaded when needed."""
    assert set(client.get("/api/art").json()) == {
        "items",
        "total",
        "works",
        "snapshot",
    }


def test_an_empty_catalog_has_no_options(
    client_factory: ClientFactory, art_root: Path
) -> None:
    """A library without any artwork only has the common styles to choose from."""
    shutil.rmtree(art_root / "Albums")
    with client_factory() as client:
        options = options_of(client)
    assert options["folders"] == options["collections"] == options["styles"] == []
    assert len(options["style_choices"]) > 20
    assert [kind["count"] for kind in options["kinds"]] == [0, 0, 0]
    assert [status["count"] for status in options["statuses"]] == [0] * 6


def test_a_scan_succeeds_when_its_options_cannot_be_prepared(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The snapshot is published before the options are worked out."""

    def fail(_: Catalog) -> None:
        raise sqlite3.OperationalError("disk I/O error")

    with monkeypatch.context() as broken:
        broken.setattr(Catalog, "filter_options", fail)
        with TestClient(create_app(settings)) as client:
            wait_for_initial_scan(client)
            assert rescan(client)["total"] == 3
            broken.undo()
            assert len(options_of(client)["folders"]) == 2


def test_options_are_prepared_at_startup_from_the_existing_catalog(
    client_factory: ClientFactory, settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    """After a restart they do not wait for the scan, nor for the first request."""
    with client_factory():
        pass
    prepared = threading.Event()
    scan_may_go_on = threading.Event()
    work_out_options = Catalog.filter_options

    def note_options(catalog: Catalog) -> object:
        options = work_out_options(catalog)
        assert [folder.count for folder in options.folders] == [3, 1]
        prepared.set()
        return options

    def scan_slowly(*_: object) -> list[object]:
        scan_may_go_on.wait(10)
        raise OSError("The art root went away")

    monkeypatch.setattr(Catalog, "filter_options", note_options)
    monkeypatch.setattr("artwall.scanning.art_reader.scan_art_root", scan_slowly)
    with TestClient(create_app(settings)):
        try:
            assert prepared.wait(5)
        finally:
            scan_may_go_on.set()


def option(found: dict[str, Any]) -> tuple[str | None, int, dict[str, str]]:
    """Return what a user sees of an option, and what else finds it."""
    return found["name"], found["count"], found["also_called"]


def test_options_follow_the_language(client: TestClient) -> None:
    """With the same counts, and sorted by the names that show."""
    save(client, {"tags": ["harbour", "autumn", "winter"], "style": "Ancient Art"})
    save(client, {"tags": ["harbour"], "style": "Cubism"}, "Albums/Dawn.jpg")
    english = options_of(client)

    speak(client, "nl")

    dutch = options_of(client)
    assert dutch["snapshot"] == english["snapshot"] + 1
    assert [option(one) for one in dutch["tags"]] == [
        ("haven", 2, {"en": "harbour"}),
        ("herfst", 1, {"en": "autumn"}),
        ("winter", 1, {}),
    ]
    assert [option(one) for one in dutch["styles"]] == [
        ("Kubisme", 1, {"en": "Cubism"}),
        ("Kunst uit de oudheid", 1, {"en": "Ancient Art"}),
        (None, 1, {}),
    ]
    assert dutch["styles"][-1]["value"] == "~none"
    choices = [one["name"] for one in dutch["style_choices"]]
    assert choices == alphabetical(choices)
    assert dutch["tag_choices"][0] == {
        "name": "haven",
        "also_called": {"en": "harbour"},
    }
    tags = {one["name"] for one in dutch["tag_choices"]}
    assert tags.isdisjoint({"harbour", "autumn"})

    speak(client, "en")
    assert {**options_of(client), "snapshot": 0} == {**english, "snapshot": 0}


def test_options_come_with_all_of_their_names(client: TestClient) -> None:
    """The browser looks through them itself. A name is not told twice, one whose
    language nobody told comes last, and a saved search has only its own."""
    details = {"artist": "Jheronimus Bosch", "collections": ["Logeerkamer"]}
    save(client, details)
    forget_the_language(client, "Jheronimus Bosch")
    call_artist(client, "Jheronimus Bosch", nl="Jeroen Bosch")
    [entry] = client.get("/api/lists").json()["collections"]
    to_dutch = {"id": entry["id"], "to": "Guest Room", "language": "nl"}
    client.post("/api/lists/collections/rename", json=to_dutch).raise_for_status()
    client.post("/api/saved-searches", json={"name": "Sea"}).raise_for_status()

    options = options_of(client)
    assert options["artists"][0] == {
        "name": "Jeroen Bosch",
        "count": 1,
        "value": "Jeroen Bosch",
        "also_called": {"und": "Jheronimus Bosch"},
        "other_name": None,
    }
    found = {one["name"]: one["also_called"] for one in options["collections"]}
    assert found == {"Logeerkamer": {"nl": "Guest Room"}, "Sea": {}}
    assert options["collection_choices"] == [
        {"name": "Logeerkamer", "also_called": {"nl": "Guest Room"}}
    ]
    assert options["years"] == [{"name": "no-year", "count": 3}]
