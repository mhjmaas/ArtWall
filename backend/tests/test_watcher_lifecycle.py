"""Watcher supervision and recovery tests."""

from __future__ import annotations

from pathlib import Path

from conftest import make_image, wait_for_art, wait_for_scan_status
from fastapi.testclient import TestClient

from artwall.config import Settings
from artwall.main import create_app


def test_idle_observer_restart_schedules_scan(tmp_path: Path) -> None:
    """An observer lost while idle is restored without a manual request."""
    art_root = tmp_path / "art"
    art_root.mkdir()
    make_image(art_root / "One.png", (10, 20, 30))
    settings = Settings(art_root=art_root, data_dir=tmp_path / "data")
    app = create_app(settings)
    with TestClient(app) as client:
        wait_for_art(client, lambda payload: payload["total"] == 1)
        manager = app.state.scan_manager
        status = wait_for_scan_status(
            client,
            lambda payload: (
                payload["status"] == "completed"
                and manager._active is None
                and manager._pending is None
                and not manager._automatic_pending
            ),
        )
        assert status["status"] == "completed", status
        initial_status = status
        manager._watcher.close()

        status = wait_for_scan_status(
            client,
            lambda payload: (
                payload["scan_id"] > initial_status["scan_id"]
                and payload["status"] == "completed"
            ),
        )
        assert status["scan_id"] > initial_status["scan_id"], status
        assert status["status"] == "completed", status
