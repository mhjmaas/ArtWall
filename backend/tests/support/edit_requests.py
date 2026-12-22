"""Test helpers that read and edit artworks through the API."""

from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient

SUNSET = "Albums/Sunset_One.jpg"
BLUE_RAY = "Albums/Nested/Blue-Ray.png"
USER = {"type": "user"}


def detail(client: TestClient, relative_path: str = SUNSET) -> dict[str, Any]:
    """Return an artwork by its path."""
    items = client.get("/api/art").json()["items"]
    [artwork_id] = [i["id"] for i in items if i["relative_path"] == relative_path]
    found: dict[str, Any] = client.get(f"/api/art/{artwork_id}").json()
    return found


def save(
    client: TestClient, changes: dict[str, Any], relative_path: str = SUNSET
) -> dict[str, Any]:
    """Save changes and return the artwork as the API answers it."""
    artwork_id = detail(client, relative_path)["id"]
    response = client.patch(f"/api/art/{artwork_id}", json=changes)
    assert response.status_code == 200, response.text
    saved: dict[str, Any] = response.json()
    assert saved == client.get(f"/api/art/{saved['id']}").json()
    return saved
