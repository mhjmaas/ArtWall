"""The settings for a recorded catalog, and the older catalogs that the tests of
combining copies start Artwall on."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from artwall.app import create_app
from artwall.core.config import Settings
from artwall.first_setup.store import SetupStore
from support.client import wait_for_scan_status
from support.lookup_requests import NOWHERE
from support.old_catalogs import Fill, Upgrade, old_catalog
from support.recorded_catalog import ART


@pytest.fixture
def recorded_settings(tmp_path: Path) -> Settings:
    shutil.copytree(ART, tmp_path / "art")
    return Settings(
        art_root=tmp_path / "art",
        data_dir=tmp_path / "data",
        # A queue without a model does not tell that it is paused.
        curator_address=f"{NOWHERE}/v1",
        curator_model="any",
        wikidata_address=NOWHERE,
        rijksmuseum_address=NOWHERE,
    )


@pytest.fixture
def drive_settings(tmp_path: Path) -> Settings:
    """An art folder in which nothing is, as while its drive is not connected."""
    (tmp_path / "art").mkdir()
    return Settings(
        art_root=tmp_path / "art",
        data_dir=tmp_path / "data",
        # A queue without a model does not tell that it is paused.
        curator_address=f"{NOWHERE}/v1",
        curator_model="any",
        wikidata_address=NOWHERE,
        rijksmuseum_address=NOWHERE,
    )


@pytest.fixture
def upgraded(drive_settings: Settings, request: pytest.FixtureRequest) -> Upgrade:
    """Fill a catalog of the older Artwall, and start this one on it."""

    def start(fill: Fill) -> TestClient:
        with old_catalog(drive_settings.data_dir) as catalog:
            fill(catalog)
        # An older catalog is of a wall that was set up.
        SetupStore(drive_settings.data_dir).finish()
        client = TestClient(create_app(drive_settings))
        client.__enter__()
        request.addfinalizer(lambda: client.__exit__(None, None, None))
        # An art folder without any art leaves the catalog as it is.
        wait_for_scan_status(client, lambda status: status["status"] == "failed")
        return client

    return start
