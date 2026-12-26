"""Art that leaves the art root again while the first-time setup is at its first step,
which then starts from nothing, and later, when its drive may be away."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.app import create_app
from artwall.core.config import Settings
from support.client import ClientFactory, finish_setup, rescan, wait_for_scan_status
from support.curator_runs import mark_folders
from support.files import make_image


@pytest.fixture
def art_root(tmp_path: Path) -> Path:
    root = tmp_path / "art"
    make_image(root / "Copied" / "Boats.jpg", (10, 60, 120))
    make_image(root / "Copied" / "Dunes.jpg", (200, 160, 90))
    return root


@pytest.fixture
def marks() -> dict[str, str]:
    return {}


def _go_to(client: TestClient, step: str) -> None:
    assert client.put("/api/first-setup/step", json={"step": step}).status_code == 200


def _is_empty(status: dict[str, Any]) -> bool:
    return status["status"] == "completed" and status["count"] == 0


def _failed(status: dict[str, Any]) -> bool:
    return status["status"] == "failed"


@pytest.mark.parametrize("opened", [True, False])
def test_art_that_goes_at_the_first_step_leaves_nothing(
    client: TestClient, art_root: Path, opened: bool
) -> None:
    """The address of the setup opens its first step without keeping that."""
    if opened:
        _go_to(client, "folders")

    (art_root / "Copied").rename(art_root.with_name("away"))

    status = wait_for_scan_status(client, _is_empty)
    assert (status["missing"], status["stale"]) == (2, False)


def test_a_restart_at_the_first_step_finds_that_the_art_is_gone(
    client_factory: ClientFactory, settings: Settings, art_root: Path
) -> None:
    with client_factory() as client:
        assert client.get("/api/scan/status").json()["count"] == 2
    (art_root / "Copied").rename(art_root.with_name("away"))

    with TestClient(create_app(settings)) as client:
        assert wait_for_scan_status(client, _is_empty)["missing"] == 2


def test_art_that_returns_has_what_was_stored(
    client: TestClient, art_root: Path
) -> None:
    """Its drive may only have been away."""
    mark_folders(client, {"Copied": "art"})
    before = client.get("/api/art").json()["items"]
    away = art_root.with_name("away")
    (art_root / "Copied").rename(away)
    wait_for_scan_status(client, _is_empty)

    away.rename(art_root / "Copied")

    assert rescan(client)["items"] == before
    folders = client.get("/api/folders").json()["folders"]
    assert {one["path"]: one["mark"] for one in folders}["Copied"] == "art"


@pytest.mark.parametrize("finished", [True, False])
def test_after_the_first_step_the_art_stays(
    client: TestClient, art_root: Path, finished: bool
) -> None:
    if finished:
        finish_setup(client)
    else:
        _go_to(client, "frame")

    (art_root / "Copied").rename(art_root.with_name("away"))

    assert wait_for_scan_status(client, _failed)["count"] == 2


def test_an_art_root_that_is_not_there_is_not_empty(
    client: TestClient, art_root: Path
) -> None:
    art_root.rename(art_root.with_name("away"))

    assert wait_for_scan_status(client, _failed)["count"] == 2
