"""Which sidecars a scan opens, of works that the catalog has."""

from __future__ import annotations

import os
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from artwall.art_root import metadata, sidecars
from artwall.artworks.sidecar import Sidecar
from support.client import ClientFactory, rescan, wait_for_art
from support.edit_requests import BLUE_RAY, SUNSET
from support.files import make_image
from support.sidecars import describe
from support.work_texts import titled

DAWN = "Albums/Dawn.jpg"


@pytest.fixture
def opened(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Collect the names of the sidecars that scans open."""
    names: list[str] = []

    def note(path: Path, log_level: int) -> Sidecar | None:
        names.append(path.name)
        return metadata.read_sidecar(path, log_level)

    monkeypatch.setattr(sidecars, "read_sidecar", note)
    return names


@pytest.fixture
def described(art_root: Path) -> None:
    """Have sidecars that were not changed for long."""
    describe(art_root, SUNSET, title="Avond", language="nl")
    describe(art_root, DAWN, title="Dawn")
    describe(art_root, BLUE_RAY, title="Straal")
    for picture in (SUNSET, DAWN, BLUE_RAY):
        make_old(art_root, picture)


def make_old(art_root: Path, picture: str) -> None:
    long_ago = time.time() - 100_000
    os.utime((art_root / picture).with_suffix(".json"), (long_ago, long_ago))


def scan_for_new_art(client: TestClient, art_root: Path) -> None:
    """Have an automatic scan, which another picture starts."""
    count = client.get("/api/art").json()["total"]
    make_image(art_root / f"New {count}.png", (count, 2, 3))
    wait_for_art(client, lambda page: page["total"] == count + 1, timeout=10)


@pytest.mark.usefixtures("described")
def test_an_automatic_scan_opens_only_what_can_have_changed(
    art_root: Path, client_factory: ClientFactory, opened: list[str]
) -> None:
    """That is a sidecar of another size or time, and one that was changed so shortly
    before it was read that it may have changed once more."""
    with client_factory() as client:
        assert sorted(opened) == ["Blue-Ray.json", "Dawn.json", "Sunset_One.json"]
        opened.clear()
        scan_for_new_art(client, art_root)
        assert opened == []

        describe(art_root, BLUE_RAY, title="Straal", language="nl")
        for _ in range(2):
            scan_for_new_art(client, art_root)
            assert set(opened) == {"Blue-Ray.json"}
            opened.clear()
        assert titled(client, BLUE_RAY) == {"nl": "Straal"}


@pytest.mark.usefixtures("described")
def test_after_a_start_every_sidecar_is_opened_once(
    art_root: Path, client_factory: ClientFactory, opened: list[str]
) -> None:
    with client_factory():
        opened.clear()
    describe(art_root, DAWN, title="Dawn", language="en")
    make_old(art_root, DAWN)

    with client_factory() as client:
        assert sorted(opened) == ["Blue-Ray.json", "Dawn.json", "Sunset_One.json"]
        assert titled(client, DAWN) == {"en": "Dawn"}


@pytest.mark.usefixtures("described")
def test_rescan_art_opens_every_sidecar_once(
    art_root: Path, client_factory: ClientFactory, opened: list[str]
) -> None:
    """Also one that looks the same, and one that two pictures share."""
    make_image(art_root / "Albums" / "Sunset_One.png", (1, 2, 3))
    with client_factory() as client:
        opened.clear()
        describe(art_root, SUNSET, title="Avond", language="de")
        make_old(art_root, SUNSET)

        rescan(client)

        assert sorted(opened) == ["Blue-Ray.json", "Dawn.json", "Sunset_One.json"]
        assert titled(client) == {"de": "Avond"}


def test_a_sidecar_that_could_not_be_read_is_tried_again(
    art_root: Path, client_factory: ClientFactory, opened: list[str]
) -> None:
    describe(art_root, SUNSET, title="Avond")
    make_old(art_root, SUNSET)
    sidecar = (art_root / SUNSET).with_suffix(".json")
    with client_factory() as client:
        describe(art_root, SUNSET, title="Avond", language="nl")
        make_old(art_root, SUNSET)
        sidecar.chmod(0)
        scan_for_new_art(client, art_root)
        assert titled(client) == {"und": "Avond"}

        sidecar.chmod(0o644)
        scan_for_new_art(client, art_root)
        assert titled(client) == {"nl": "Avond"}
