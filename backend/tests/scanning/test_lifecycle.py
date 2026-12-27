"""Public API coverage for automatic catalog refresh lifecycle."""

from __future__ import annotations

import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from artwall.app import create_app
from artwall.art_root import metadata, scanner
from artwall.core.config import Settings
from support.client import rescan, wait_for_art, wait_for_scan_status
from support.files import make_image


def test_image_addition_burst_automatically_refreshes_catalog(
    client: TestClient, art_root: Path
) -> None:
    """A burst of image additions produces one automatic catalog refresh."""
    wait_for_art(client, lambda payload: payload["total"] == 3)
    initial_status = client.get("/api/scan/status").json()

    make_image(art_root / "Albums" / "Automatic_One.png", (10, 20, 30))
    make_image(art_root / "Albums" / "Automatic_Two.png", (40, 50, 60))

    payload = wait_for_art(client, lambda payload: payload["total"] == 5)
    assert {item["relative_path"] for item in payload["items"]} >= {
        "Albums/Automatic_One.png",
        "Albums/Automatic_Two.png",
    }
    final_status = client.get("/api/scan/status").json()
    assert final_status["last_trigger"] == "watch"
    assert final_status["scan_id"] == initial_status["scan_id"] + 1


def test_image_modification_and_deletion_automatically_refresh_catalog(
    client: TestClient, art_root: Path
) -> None:
    """Content edits and removals also publish automatic snapshots."""
    wait_for_art(client, lambda payload: payload["total"] == 3)
    source = art_root / "Albums" / "Sunset_One.jpg"
    original_hash = next(
        item["sha256"]
        for item in client.get("/api/art").json()["items"]
        if item["relative_path"] == "Albums/Sunset_One.jpg"
    )

    make_image(source, (200, 10, 20))
    modified = wait_for_art(
        client,
        lambda payload: any(
            item["relative_path"] == "Albums/Sunset_One.jpg"
            and item["sha256"] != original_hash
            for item in payload["items"]
        ),
    )
    assert modified["total"] == 3

    (art_root / "Albums" / "Dawn.jpg").unlink()
    deleted = wait_for_art(
        client,
        lambda payload: (
            payload["total"] == 2
            and all(
                item["relative_path"] != "Albums/Dawn.jpg" for item in payload["items"]
            )
        ),
    )
    assert deleted["total"] == 2


def test_sidecar_change_does_not_trigger_automatic_scan(
    client: TestClient, art_root: Path
) -> None:
    """Sidecar-only writes retain the manual freshness path."""
    wait_for_art(client, lambda payload: payload["total"] == 3)
    before = client.get("/api/scan/status").json()

    (art_root / "Albums" / "Sunset_One.json").write_text("{}", encoding="utf-8")
    time.sleep(0.6)

    after = client.get("/api/scan/status").json()
    assert after["scan_id"] == before["scan_id"]
    assert after["committed_at"] == before["committed_at"]


def test_root_deletion_retains_catalog_until_manual_retry(
    client: TestClient, art_root: Path
) -> None:
    """Losing the art root fails safely and a manual retry can recover."""
    wait_for_art(client, lambda payload: payload["total"] == 3)
    initial_status = client.get("/api/scan/status").json()
    missing_root = art_root.with_name("missing-art")
    art_root.rename(missing_root)

    status = wait_for_scan_status(
        client, lambda payload: payload["status"] == "failed"
    )
    assert status["status"] == "failed", status
    assert status["error"] == {
        "code": "art-folder-missing",
        "values": {"folder": str(art_root.resolve())},
    }
    assert status["committed_at"] == initial_status["committed_at"]
    assert status["count"] == initial_status["count"]

    retained = client.get("/api/art").json()
    assert retained["total"] == 3

    missing_root.rename(art_root)
    make_image(art_root / "Recovered.png", (10, 20, 30))
    assert rescan(client)["total"] == 4


def test_initial_scan_failure_can_be_retried(tmp_path: Path) -> None:
    """A failed startup scan leaves an empty catalog and allows a manual retry."""
    art_root = tmp_path / "missing-art"
    settings = Settings(art_root=art_root, data_dir=tmp_path / "data")
    with TestClient(create_app(settings)) as client:
        status = wait_for_scan_status(
            client, lambda payload: payload["status"] == "failed"
        )
        assert status["status"] == "failed", status
        assert status["last_trigger"] == "startup"
        assert client.get("/api/art").json()["total"] == 0

        art_root.mkdir()
        make_image(art_root / "Recovered.png", (10, 20, 30))
        response = client.post("/api/rescan")
        assert response.status_code == 200
        assert response.json()["count"] == 1
        assert client.get("/api/art").json()["total"] == 1
        assert response.json()["last_trigger"] == "manual"


def test_running_scan_reports_progress_and_the_last_commit(
    client: TestClient, art_root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """While a scan runs, its status counts artworks and keeps the last commit."""
    before = client.get("/api/scan/status").json()
    reading_last = threading.Event()
    release = threading.Event()
    read_metadata = scanner.read_image_metadata

    def slow_read(path: Path) -> metadata.ImageMetadata:
        if path.name == "Sunset_One.jpg":
            reading_last.set()
            assert release.wait(5)
        return read_metadata(path)

    monkeypatch.setattr(scanner, "read_image_metadata", slow_read)
    with ThreadPoolExecutor() as executor:
        finished = executor.submit(client.post, "/api/rescan")
        try:
            assert reading_last.wait(5)
            running = client.get("/api/scan/status").json()
        finally:
            release.set()
        assert finished.result(timeout=5).status_code == 200

    assert running["status"] == "scanning"
    assert running["scanned"] == 1
    assert running["committed_at"] == before["committed_at"]
    assert running["count"] == before["count"] == 3
    assert client.get("/api/scan/status").json()["scanned"] == 0
