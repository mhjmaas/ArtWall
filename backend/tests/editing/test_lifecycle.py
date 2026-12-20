"""What becomes of edits when files change and scans run."""

from __future__ import annotations

import json
import threading
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.art_root import scanner
from support.client import ClientFactory, rescan
from support.edit_requests import SUNSET, USER, detail, save
from support.files import file_snapshot, make_image


@pytest.fixture
def client(art_root: Path, client_factory: ClientFactory) -> Iterator[TestClient]:
    """Serve a catalog in which one artwork has a sidecar."""
    sidecar = {"artist": "Ada Painter", "year": 1888, "description": "A harbor."}
    (art_root / SUNSET).with_suffix(".json").write_text(
        json.dumps({**sidecar, "tags": ["Sea"]}), encoding="utf-8"
    )
    with client_factory() as test_client:
        yield test_client


def test_a_former_artwork_id_still_saves(client: TestClient, art_root: Path) -> None:
    """The file may be renamed while the form is open."""
    artwork_id = detail(client)["id"]
    (art_root / SUNSET).rename(art_root / "Renamed.jpg")
    rescan(client)

    response = client.patch(f"/api/art/{artwork_id}", json={"title": "Boats"})

    assert response.status_code == 200
    assert response.json()["relative_path"] == "Renamed.jpg"
    assert detail(client, "Renamed.jpg")["title"] == "Boats"


def test_edits_survive_rescans_and_nothing_is_written_to_the_art_root(
    client: TestClient, art_root: Path
) -> None:
    """Also cleared values, whatever happens to the file."""
    before = file_snapshot(art_root)
    changes = {
        "title": "Boats",
        "artist": None,
        "year": None,
        "style": "Baroque",
        "kind": "art",
        "description": None,
        "tags": [],
        "collections": ["Mine"],
    }
    save(client, changes)
    assert file_snapshot(art_root) == before

    def assert_kept(relative_path: str) -> None:
        rescan(client)
        found = detail(client, relative_path)
        assert {field: found[field] for field in changes} == changes

    assert_kept(SUNSET)
    make_image(art_root / SUNSET, (1, 2, 3))
    assert_kept(SUNSET)
    (art_root / SUNSET).rename(art_root / "Moved.jpg")
    assert_kept("Moved.jpg")


def test_edit_during_a_scan_is_kept(
    client: TestClient, art_root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The scan had read the artwork before, and still does not undo the edit."""
    reading = threading.Event()
    release = threading.Event()
    read_metadata = scanner.read_image_metadata

    def slow_read(path: Path) -> Any:
        if path.name == "Last.png":
            reading.set()
            assert release.wait(5)
        return read_metadata(path)

    monkeypatch.setattr(scanner, "read_image_metadata", slow_read)
    with ThreadPoolExecutor() as executor:
        make_image(art_root / "Last.png", (9, 9, 9))
        finished = executor.submit(client.post, "/api/rescan")
        try:
            assert reading.wait(5)
            save(client, {"title": "During", "description": None})
        finally:
            release.set()
        assert finished.result(timeout=10).status_code == 200
    assert client.get("/api/art").json()["total"] == 4
    after = detail(client)
    assert after["title"] == "During"
    assert after["description"] is None
    assert after["origins"]["description"] == USER
