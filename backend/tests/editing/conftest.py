"""Works by artists whom a user calls otherwise."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from support.artist_names import from_museum, match_artist
from support.client import rescan
from support.curator_runs import mark_folders
from support.edit_requests import SUNSET, save
from support.files import make_image
from support.language_requests import speak
from support.same_artist import BOSCH, DAWN, NIGHT, REMBRANDT, RIJN, WAVE


@pytest.fixture
def five_works(client: TestClient, art_root: Path) -> None:
    """Two works beside the three that hang, all of them art and without an artist."""
    make_image(art_root / WAVE, (3, 2, 1))
    make_image(art_root / NIGHT, (1, 2, 3))
    mark_folders(client, {"Albums": "art"})
    rescan(client)


@pytest.fixture
def bosch(client: TestClient, five_works: None) -> TestClient:
    """Three works by Bosch in English, in an Artwall that is in Dutch now."""
    for path in (SUNSET, DAWN, WAVE):
        match_artist(client, path, from_museum(en=BOSCH))
    speak(client, "nl")
    return client


@pytest.fixture
def rembrandts(client: TestClient, five_works: None) -> TestClient:
    """Two works by Rembrandt van Rijn and two by Rembrandt, as a user typed them."""
    for path, artist in {
        SUNSET: RIJN,
        DAWN: RIJN,
        WAVE: REMBRANDT,
        NIGHT: REMBRANDT,
    }.items():
        save(client, {"artist": artist}, path)
    return client
