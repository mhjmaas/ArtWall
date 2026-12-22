"""The pictures of artwork that is in several places, when one cannot be opened."""

from __future__ import annotations

from collections.abc import Iterator
from io import BytesIO
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from artwall.core.config import Settings
from support.client import rescan
from support.copies import copy_to
from support.edit_requests import SUNSET, detail
from support.files import cache_files

ZOO = "Zoo/Evening.jpg"


@pytest.fixture(params=["gone", "unreadable", "a folder"])
def sunset(
    client: TestClient, art_root: Path, request: pytest.FixtureRequest
) -> Iterator[dict[str, Any]]:
    """An artwork whose first file cannot be opened, before a scan notices that."""
    copy_to(art_root, SUNSET, ZOO)
    rescan(client)
    found = detail(client)
    first = art_root / SUNSET
    if request.param == "unreadable":
        first.chmod(0)
    else:
        first.unlink()
    if request.param == "a folder":
        first.mkdir()
    yield found
    if first.exists():
        first.chmod(0o755)


def test_another_file_gives_the_thumbnail(
    client: TestClient, sunset: dict[str, Any], settings: Settings
) -> None:
    """A new one, and one that is stored already."""
    for _ in range(2):
        response = client.get(sunset["thumbnail_url"])
        assert response.status_code == 200, response.text
        with Image.open(BytesIO(response.content)) as image:
            assert image.format == "WEBP"
    assert len(cache_files(settings)) == 1


def test_another_file_gives_the_original(
    client: TestClient, sunset: dict[str, Any], art_root: Path
) -> None:
    response = client.get(sunset["original_url"])

    assert response.status_code == 200
    assert response.content == (art_root / ZOO).read_bytes()


def test_without_any_file_there_is_nothing(
    client: TestClient, art_root: Path, sunset: dict[str, Any]
) -> None:
    (art_root / ZOO).unlink()

    assert client.get(sunset["original_url"]).status_code == 404
    assert client.get(sunset["thumbnail_url"]).status_code in (404, 422)
