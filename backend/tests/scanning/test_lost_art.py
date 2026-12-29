"""A scan that finds no art at all, such as when a drive is not connected."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.app import create_app
from artwall.core.config import Settings
from support.client import ClientFactory, finish_setup, wait_for_scan_status
from support.files import make_image

REASON = {"code": "no-art-found", "values": {}}


def _failed(status: dict[str, Any]) -> bool:
    return status["status"] == "failed"


def _recovered(status: dict[str, Any]) -> bool:
    return status["status"] == "completed" and not status["stale"]


def _curate(client: TestClient) -> dict[str, Any]:
    """Make the first artwork a Favorite with an edited title."""
    artwork_id = client.get("/api/art").json()["items"][0]["id"]
    client.put(f"/api/art/{artwork_id}/favorite", json={"favorite": True})
    response = client.patch(f"/api/art/{artwork_id}", json={"title": "Mine"})
    assert response.status_code == 200
    curated: dict[str, Any] = response.json()
    return curated


def test_unmounted_art_root_keeps_the_catalog_until_the_art_returns(
    client: TestClient, art_root: Path
) -> None:
    """What a user stored outlives an empty folder where the art was."""
    finish_setup(client)
    curated = _curate(client)
    before = client.get("/api/art").json()
    away = art_root.with_name("away")
    art_root.rename(away)
    art_root.mkdir()

    status = wait_for_scan_status(client, _failed)
    assert status["error"] == REASON
    assert status["stale"] is True
    assert status["count"] == 3
    response = client.post("/api/rescan")
    assert response.status_code == 400
    assert response.json()["detail"] == REASON
    assert client.get("/api/art").json() == before

    art_root.rmdir()
    away.rename(art_root)
    assert wait_for_scan_status(client, _recovered)["error"] is None
    assert client.get(f"/api/art/{curated['id']}").json() == curated


def test_art_that_leaves_and_returns_in_the_same_folder(
    client: TestClient, art_root: Path
) -> None:
    """The watcher notices both, without a manual rescan."""
    finish_setup(client)
    curated = _curate(client)
    away = art_root.with_name("away")
    (art_root / "Albums").rename(away)
    assert wait_for_scan_status(client, _failed)["error"] == REASON
    assert client.get("/api/art").json()["total"] == 3

    away.rename(art_root / "Albums")
    wait_for_scan_status(client, _recovered)
    assert client.get(f"/api/art/{curated['id']}").json() == curated


def test_start_without_the_art_keeps_the_catalog(
    client_factory: ClientFactory, settings: Settings, art_root: Path
) -> None:
    """The startup scan has the same safeguard."""
    with client_factory() as client:
        finish_setup(client)
        curated = _curate(client)
    away = art_root.with_name("away")
    art_root.rename(away)
    art_root.mkdir()
    with TestClient(create_app(settings)) as client:
        assert wait_for_scan_status(client, _failed)["error"] == REASON
        assert client.get(f"/api/art/{curated['id']}").json() == curated


def test_an_art_root_that_is_a_file(client: TestClient, art_root: Path) -> None:
    """Whoever set the wrong path is told which one it is."""
    art_root.rename(art_root.with_name("away"))
    art_root.write_text("No folder", encoding="utf-8")

    response = client.post("/api/rescan")

    assert response.status_code == 400
    assert response.json()["detail"] == {
        "code": "art-folder-is-file",
        "values": {"folder": str(art_root.resolve())},
    }


@pytest.mark.parametrize("remaining", [0, 1])
def test_other_scans_succeed(
    art_root: Path, client_factory: ClientFactory, remaining: int
) -> None:
    """A library that never had art may be empty, and one may lose most of its art."""
    if remaining:
        with client_factory():
            pass
    shutil.rmtree(art_root / "Albums")
    if remaining:
        make_image(art_root / "Last.png", (1, 2, 3))
    with client_factory() as client:
        assert client.post("/api/rescan").status_code == 200
        assert client.get("/api/art").json()["total"] == remaining
