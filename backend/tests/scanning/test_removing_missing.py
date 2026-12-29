"""Removing what is kept about missing artwork, which only a user does."""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from httpx import Response

from artwall.art_root.scanner import scan_art_root
from artwall.catalog.missing import Missing, OtherWorksMissingError
from artwall.catalog.saving.edit import ArtworkEdit
from artwall.catalog.store import Catalog
from artwall.core.config import Settings
from artwall.scanning.lifecycle import ScanManager
from support.client import rescan
from support.edit_requests import BLUE_RAY, detail, save
from support.files import make_image


def status(client: TestClient) -> dict[str, Any]:
    found: dict[str, Any] = client.get("/api/scan/status").json()
    return found


def remove_missing(client: TestClient, works: int, copies: int = 0) -> Response:
    """Remove them, after a warning that told this many."""
    told = {"works": works, "copies": copies}
    return client.delete("/api/scan/missing", params=told)


def test_a_removed_work_returns_as_a_new_one(
    client: TestClient, art_root: Path
) -> None:
    """With its sidecar read again, and open pages hear that nothing is missing."""
    blue = save(client, {"title": "Mine"}, BLUE_RAY)
    away = art_root.with_name("away.png")
    (art_root / BLUE_RAY).rename(away)
    rescan(client)
    before = status(client)
    assert (before["missing"], before["count"]) == (1, 2)

    assert remove_missing(client, 1).status_code == 204

    after = status(client)
    assert (after["missing"], after["count"]) == (0, 2)
    assert after["snapshot"] > before["snapshot"]
    away.rename(art_root / BLUE_RAY)
    (art_root / BLUE_RAY).with_suffix(".json").write_text('{"title": "From the file"}')
    rescan(client)
    returned = detail(client, BLUE_RAY)
    assert returned["title"] == "From the file"
    assert returned["origins"]["title"] == {"type": "file"}
    assert returned["id"] == blue["id"]


@pytest.mark.parametrize("told", [1, 3])
def test_more_or_fewer_works_than_the_user_was_told_stay(
    client: TestClient, art_root: Path, told: int
) -> None:
    """A drive may go while the warning is open."""
    (art_root / "Albums" / "Sunset_One.jpg").unlink()
    (art_root / BLUE_RAY).unlink()
    rescan(client)

    refused = remove_missing(client, told)

    assert refused.status_code == 409
    assert refused.json()["detail"] == {
        "code": "other-works-missing",
        "values": {"works": 2, "copies": 0},
    }
    assert status(client)["missing"] == 2


def test_nothing_is_left_to_remove(client: TestClient) -> None:
    """A drive may be back while the warning is open."""
    refused = remove_missing(client, 2)

    assert refused.status_code == 409
    assert refused.json()["detail"] == {"code": "nothing-missing", "values": {}}


def test_both_numbers_that_the_user_was_told_are_needed(client: TestClient) -> None:
    for told in ({}, {"works": 1}, {"copies": 1}, {"works": -1, "copies": 1}):
        assert client.delete("/api/scan/missing", params=told).status_code == 422


def test_a_scan_under_way_starts_again_when_missing_works_are_removed(
    tmp_path: Path,
) -> None:
    """It did not read the sidecar of a work that was missing when it began."""
    root = tmp_path / "art"
    make_image(root / "Stays.png", (1, 2, 3))
    make_image(root / "Original.png", (10, 20, 30))
    settings = Settings(art_root=root, data_dir=tmp_path / "data")
    catalog = Catalog(settings.data_dir)
    catalog.replace_all(scan_art_root(root))
    [work] = [
        one for one in catalog.snapshot_page(10, 0).records if one.title == "Original"
    ]
    catalog.save_edit(work.id, ArtworkEdit({"title": "Mine"}))
    (root / "Original.png").rename(tmp_path / "away.png")
    catalog.replace_all(scan_art_root(root))
    (tmp_path / "away.png").rename(root / "Original.png")
    (root / "Original.json").write_text('{"title": "From the file"}')
    started = threading.Event()
    release = threading.Event()

    def scanner():
        records = scan_art_root(root, catalog.match)
        started.set()
        assert release.wait(2)
        return records

    manager = ScanManager(settings, catalog, scanner=scanner)
    try:
        manager.start()
        assert started.wait(1)
        with pytest.raises(OtherWorksMissingError):
            manager.remove_missing(Missing(2, 0))
        manager.remove_missing(Missing(1, 0))
        execution = manager.request_execution("manual")
        release.set()
        assert manager.wait_for_execution(execution, 5)["status"] == "completed"
        titles = {one.title for one in catalog.snapshot_page(10, 0).records}
        assert titles == {"Stays", "From the file"}
    finally:
        release.set()
        manager.close()
