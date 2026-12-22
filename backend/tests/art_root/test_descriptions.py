"""Artwork descriptions: import, persistence, and API shape."""

from __future__ import annotations

import json
import logging
import os
import sqlite3
from pathlib import Path
from typing import Any

import pytest

from support.client import ClientFactory, wait_for_scan_status
from support.files import make_image

# isort: split
from fastapi.testclient import TestClient

# isort: split
from artwall.app import create_app
from artwall.core.config import Settings

SUNSET = "Albums/Sunset_One.jpg"
DAWN = "Albums/Dawn.jpg"
BLUE_RAY = "Albums/Nested/Blue-Ray.png"


def _write_sidecar(art_root: Path, relative_path: str, **fields: object) -> None:
    sidecar = (art_root / relative_path).with_suffix(".json")
    sidecar.write_text(json.dumps(fields), encoding="utf-8")


def _detail(client: TestClient, relative_path: str) -> dict[str, Any]:
    items = client.get("/api/art").json()["items"]
    item = next(item for item in items if item["relative_path"] == relative_path)
    response = client.get(f"/api/art/{item['id']}")
    assert response.status_code == 200
    detail: dict[str, Any] = response.json()
    return detail


def test_first_discovery_imports_a_trimmed_description_into_detail_only(
    art_root: Path, client_factory: ClientFactory
) -> None:
    """Detail returns the description with its line breaks; wall batches omit it."""
    _write_sidecar(
        art_root, SUNSET, description="  \n First line.\n\nSecond paragraph. \n"
    )

    with client_factory() as client:
        detail = _detail(client, SUNSET)
        favorite = client.put(
            f"/api/art/{detail['id']}/favorite", json={"favorite": True}
        ).json()
        page = client.get("/api/art").json()

    assert detail["description"] == "First line.\n\nSecond paragraph."
    assert favorite["description"] == detail["description"]
    assert len(page["items"]) == 3
    assert all("description" not in item for item in page["items"])


@pytest.mark.parametrize("fields", [{}, {"description": None}, {"description": " \n"}])
def test_missing_or_empty_description_means_none(
    art_root: Path, client_factory: ClientFactory, fields: dict[str, object]
) -> None:
    """Absent and blank values both leave the artwork without a description."""
    _write_sidecar(art_root, SUNSET, title="Curated", **fields)

    with client_factory() as client:
        detail = _detail(client, SUNSET)

    assert detail["title"] == "Curated"
    assert detail["description"] is None


@pytest.mark.parametrize("value", [42, ["text"], "\ud800"])
def test_malformed_description_ignores_the_sidecar_and_reports_it(
    art_root: Path,
    client_factory: ClientFactory,
    caplog: pytest.LogCaptureFixture,
    value: object,
) -> None:
    """A description that is not valid text is handled like other bad fields."""
    _write_sidecar(art_root, SUNSET, title="Ignored", description=value)

    with caplog.at_level(logging.WARNING), client_factory() as client:
        detail = _detail(client, SUNSET)

    assert detail["title"] == "Sunset One"
    assert detail["description"] is None
    assert "Ignoring sidecar" in caplog.text
    assert "Sunset_One.json" in caplog.text


def test_description_survives_rescans_changed_bytes_and_renames(
    art_root: Path, client_factory: ClientFactory
) -> None:
    """Later sidecar edits never replace, add, or remove a description."""
    _write_sidecar(art_root, SUNSET, description="First import")
    with client_factory() as client:
        _write_sidecar(art_root, SUNSET, description="Changed")
        _write_sidecar(art_root, BLUE_RAY, description="Too late")
        make_image(art_root / SUNSET, (1, 2, 3))
        client.post("/api/rescan")
        assert _detail(client, SUNSET)["description"] == "First import"
        assert _detail(client, BLUE_RAY)["description"] is None

        (art_root / SUNSET).rename(art_root / "Albums" / "Moved.jpg")
        client.post("/api/rescan")
        assert _detail(client, "Albums/Moved.jpg")["description"] == "First import"


def test_catalog_stays_writable_while_a_scan_reads_sidecars(
    settings: Settings, art_root: Path, client_factory: ClientFactory
) -> None:
    """A slow art root does not lock out favorites during a scan."""
    with client_factory() as client:
        dawn_id = _detail(client, DAWN)["id"]
    make_image(art_root / "Albums" / "Slow.jpg", (5, 6, 7))
    slow_sidecar = art_root / "Albums" / "Slow.json"
    os.mkfifo(slow_sidecar)

    with TestClient(create_app(settings)) as client:
        # Opening the pipe for writing waits until the scan is reading it.
        with slow_sidecar.open("w", encoding="utf-8") as sidecar:
            response = client.put(
                f"/api/art/{dawn_id}/favorite", json={"favorite": True}
            )
            sidecar.write('{"description": "Slow"}')
        wait_for_scan_status(client, lambda status: status["status"] == "completed")
        assert response.status_code == 200
        assert _detail(client, DAWN)["favorite"] is True
        assert _detail(client, "Albums/Slow.jpg")["description"] == "Slow"


def test_rescans_do_not_refill_a_cleared_description(
    settings: Settings, art_root: Path, client_factory: ClientFactory
) -> None:
    """Clearing a description lasts, even when the sidecar still has one."""
    _write_sidecar(art_root, SUNSET, description="Imported")
    with client_factory() as client:
        assert _detail(client, SUNSET)["description"] == "Imported"
    with sqlite3.connect(settings.data_dir / "catalog.sqlite3") as connection:
        connection.execute(
            "UPDATE artworks SET description = NULL WHERE relative_path = ?", (SUNSET,)
        )

    make_image(art_root / SUNSET, (9, 8, 7))
    with client_factory() as client:
        assert _detail(client, SUNSET)["description"] is None
