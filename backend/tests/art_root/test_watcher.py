"""Which changes in the art root lead to a scan, through the real watcher."""

from __future__ import annotations

import os
import shutil
import sys
import time
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.app import create_app
from artwall.core.config import Settings
from support.client import ClientFactory, wait_for_art
from support.files import file_snapshot, make_image

# Longer than the pause before an automatic scan.
SETTLED = 0.8


def scan_status(client: TestClient) -> dict[str, Any]:
    """Return the status once what has changed must have been noticed."""
    time.sleep(SETTLED)
    status: dict[str, Any] = client.get("/api/scan/status").json()
    return status


def wait_for_paths(client: TestClient, paths: set[str]) -> None:
    """Wait until the catalog holds exactly these artworks."""
    wait_for_art(
        client,
        lambda page: {item["relative_path"] for item in page["items"]} == paths,
    )


ALBUMS = {
    "Albums/Dawn.jpg",
    "Albums/Sunset_One.jpg",
    "Albums/Nested/Blue-Ray.png",
}


def test_startup_scans_once(art_root: Path, client_factory: ClientFactory) -> None:
    """Art that was written just before the start does not need a second scan."""
    make_image(art_root / "Just_Before.png", (1, 2, 3))
    with client_factory() as client:
        status = scan_status(client)
        assert status["scan_id"] == 1
        assert status["last_trigger"] == "startup"
        assert status["count"] == 4


def test_what_is_not_art_leads_to_no_scan(client: TestClient, art_root: Path) -> None:
    """Sidecars, also in folders that come and go, and thumbnails do not matter."""
    before = scan_status(client)
    (art_root / "Albums" / "Sunset_One.json").write_text("{}", encoding="utf-8")
    metadata = art_root / "metadata"
    metadata.mkdir()
    (metadata / "Artwork.json").write_text("{}", encoding="utf-8")
    make_image(art_root / "thumbnails" / "new.jpg", (1, 2, 3))
    make_image(art_root / ".hidden" / "new.jpg", (1, 2, 3))
    (art_root / "Albums" / "Link.jpg").symlink_to(art_root / "Albums" / "Dawn.jpg")
    time.sleep(SETTLED)
    shutil.rmtree(metadata)

    assert scan_status(client) == before


def test_art_that_changes_back_leads_to_no_scan(
    client: TestClient, art_root: Path
) -> None:
    """A file that was there for a moment leaves the catalog as it is."""
    before = scan_status(client)
    passing = art_root / "Passing.png"
    make_image(passing, (1, 2, 3))
    passing.unlink()

    assert scan_status(client)["committed_at"] == before["committed_at"]


@pytest.mark.parametrize("album", ["Album", "Été"])
def test_folders_with_art_come_and_go(
    client: TestClient, art_root: Path, album: str
) -> None:
    """Moving a whole folder into the art root, within it, and out of it counts."""
    outside = art_root.with_name("outside")
    make_image(outside / "Deep" / "One.png", (10, 20, 30))

    outside.rename(art_root / album)
    wait_for_paths(client, {*ALBUMS, f"{album}/Deep/One.png"})
    (art_root / album / "Deep").rename(art_root / "Deeper")
    wait_for_paths(client, {*ALBUMS, "Deeper/One.png"})
    (art_root / "Deeper").rename(outside)
    wait_for_paths(client, ALBUMS)
    shutil.rmtree(art_root / "Albums" / "Nested")
    wait_for_paths(client, ALBUMS - {"Albums/Nested/Blue-Ray.png"})


def test_new_content_counts_though_size_and_time_stay(
    client: TestClient, art_root: Path
) -> None:
    """Some programs put the old modification time back."""
    picture = art_root / "Plain.bmp"
    make_image(picture, (1, 2, 3))
    wait_for_paths(client, {*ALBUMS, "Plain.bmp"})
    before, scan_id = picture.stat(), scan_status(client)["scan_id"]
    make_image(picture, (3, 2, 1))
    os.utime(picture, ns=(before.st_atime_ns, before.st_mtime_ns))
    assert picture.stat().st_size == before.st_size

    assert scan_status(client)["scan_id"] == scan_id + 1


@pytest.mark.skipif(sys.platform != "darwin", reason="Elsewhere these are two folders")
def test_art_root_may_be_spelled_differently(art_root: Path, tmp_path: Path) -> None:
    """Letter case in the settings that differs from the disk does not matter."""
    settings = Settings(art_root=tmp_path / "ART", data_dir=tmp_path / "data")
    with TestClient(create_app(settings)) as client:
        wait_for_paths(client, ALBUMS)
        make_image(art_root / "Added.png", (1, 2, 3))
        wait_for_paths(client, {*ALBUMS, "Added.png"})


def test_watching_changes_nothing(client: TestClient, art_root: Path) -> None:
    """The art root stays as it is."""
    before = file_snapshot(art_root)
    scan_status(client)
    assert file_snapshot(art_root) == before
