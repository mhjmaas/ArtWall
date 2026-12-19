"""Public API coverage for automatic catalog refresh lifecycle."""

from __future__ import annotations

import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from conftest import make_image
from fastapi.testclient import TestClient


def wait_for_art(
    client: TestClient,
    predicate: Callable[[dict[str, Any]], bool],
    timeout: float = 5,
) -> dict[str, Any]:
    """Poll the public artwork API until the expected snapshot is visible."""
    deadline = time.monotonic() + timeout
    latest: dict[str, Any] = {}
    while time.monotonic() < deadline:
        response = client.get("/api/art")
        assert response.status_code == 200
        latest = response.json()
        if predicate(latest):
            return latest
        time.sleep(0.05)
    raise AssertionError(f"Artwork snapshot did not reach expected state: {latest}")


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

    (art_root / "Albums" / "Copy.jpg").unlink()
    deleted = wait_for_art(
        client,
        lambda payload: (
            payload["total"] == 2
            and all(
                item["relative_path"] != "Albums/Copy.jpg" for item in payload["items"]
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
