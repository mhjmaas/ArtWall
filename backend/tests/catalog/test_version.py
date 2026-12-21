"""A catalog from another version of Artwall is refused and left as it is."""

from __future__ import annotations

import os
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from artwall.app import create_app
from artwall.catalog.schema import CatalogStructureError
from artwall.core.config import Settings
from support.files import file_snapshot, thumbnail_folder


def _set_version(settings: Settings, version: int) -> None:
    """Make the catalog look like one of another version."""
    # A small part of the tables is enough: nothing may read or complete them.
    with sqlite3.connect(settings.data_dir / "catalog.sqlite3") as connection:
        connection.execute("CREATE TABLE IF NOT EXISTS artworks (id TEXT PRIMARY KEY)")
        connection.execute(f"PRAGMA application_id = {version}")
    connection.close()


@pytest.mark.parametrize("version", [0, 2])
def test_app_does_not_start_with_a_catalog_of_another_version(
    settings: Settings, version: int
) -> None:
    """Zero is what a catalog from before there were versions has."""
    thumbnail_folder(settings).mkdir(parents=True)
    (thumbnail_folder(settings) / "unused.webp").write_bytes(b"old")
    settings.data_dir.mkdir()
    _set_version(settings, version)
    before = file_snapshot(settings.data_dir), file_snapshot(settings.art_root)

    with (
        pytest.raises(CatalogStructureError, match="another version of Artwall"),
        TestClient(create_app(settings)),
    ):
        pass

    after = file_snapshot(settings.data_dir), file_snapshot(settings.art_root)
    assert after == before


def test_command_tells_what_to_do_about_another_version(settings: Settings) -> None:
    """Whoever starts Artwall reads one message, and no traceback."""
    settings.data_dir.mkdir()
    _set_version(settings, 0)
    before = file_snapshot(settings.data_dir)

    started = subprocess.run(
        [sys.executable, "-m", "artwall"],
        cwd=Path(__file__).parents[2],
        env={
            **os.environ,
            "ART_ROOT": str(settings.art_root),
            "DATA_DIR": str(settings.data_dir),
            "PORT": "0",
        },
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )

    assert started.returncode != 0
    assert str(settings.data_dir) in started.stderr
    assert "Move or remove that folder" in started.stderr
    assert "Traceback" not in started.stderr
    assert file_snapshot(settings.data_dir) == before


def test_app_starts_again_with_its_own_catalog(settings: Settings) -> None:
    """A new catalog gets the present version, so the next start accepts it."""
    for _ in range(2):
        with TestClient(create_app(settings)) as client:
            assert client.post("/api/rescan").status_code == 200
            assert client.get("/api/art").json()["total"] == 3
