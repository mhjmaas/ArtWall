"""Test helpers that look up artworks in the fake museum."""

from __future__ import annotations

from io import BytesIO
from typing import Any

from fastapi.testclient import TestClient
from PIL import Image

from support.fake_source import BEDROOM, Answer, Museum

PICTURE_PATH = "/pictures/6644/829f.jpg"


def settings_with_pictures(museum: Museum, **changes: object) -> dict[str, Any]:
    """Return the settings of a source whose pictures the museum has as well."""
    settings = museum.settings(**changes)
    settings["fields"]["picture"] = f"{museum.base}/pictures/{{image_id}}.jpg"
    return settings


def picture(size: tuple[int, int] = (800, 600), kind: str = "JPEG") -> Answer:
    """Return an answer with a picture."""
    content = BytesIO()
    Image.new("RGB", size, (40, 90, 160)).save(content, format=kind)
    return Answer(content.getvalue(), headers={"Content-Type": "image/jpeg"})


def add_museum(client: TestClient, museum: Museum, **changes: object) -> str:
    """Store the museum as a source, and return its ID."""
    settings = settings_with_pictures(museum, **changes)
    response = client.post("/api/sources", json=settings)
    assert response.status_code == 201, response.text
    source_id: str = response.json()["id"]
    return source_id


def look_up(
    client: TestClient, source_id: str, words: str = "the bedroom"
) -> list[dict[str, Any]]:
    """Search a stored source, and return its results."""
    response = client.post(f"/api/sources/{source_id}/search", json={"words": words})
    assert response.status_code == 200, response.text
    results: list[dict[str, Any]] = response.json()["results"]
    return results


def find_bedroom(
    client: TestClient, museum: Museum, **changes: object
) -> dict[str, Any]:
    """Look up the one work of the museum, with other details if given."""
    museum.answers["/search"] = {"data": [{**BEDROOM, **changes}]}
    [found] = look_up(client, add_museum(client, museum))
    return found
