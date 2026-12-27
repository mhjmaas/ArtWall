"""Public API coverage for persisted artwork favorites."""

from __future__ import annotations

from pathlib import Path
from urllib.parse import quote

from fastapi.testclient import TestClient

# isort: split
from support.client import ClientFactory
from support.files import make_image


def _favorite_url(artwork_id: str) -> str:
    return f"/api/art/{quote(artwork_id, safe='')}/favorite"


def _artwork(payload: dict[str, object], relative_path: str) -> dict[str, object]:
    items = payload["items"]
    assert isinstance(items, list)
    return next(item for item in items if item["relative_path"] == relative_path)


def _paths(payload: dict[str, object]) -> list[str]:
    items = payload["items"]
    assert isinstance(items, list)
    return [item["relative_path"] for item in items]


def _set_favorite(
    client: TestClient, artwork: dict[str, object], favorite: bool
) -> None:
    response = client.put(
        _favorite_url(str(artwork["id"])), json={"favorite": favorite}
    )
    assert response.status_code == 200


def test_favorite_toggle_survives_rescans_and_image_byte_changes(
    client: TestClient, art_root: Path
) -> None:
    """Favorite state belongs to the catalog entry, not the current image bytes."""
    original = _artwork(client.get("/api/art").json(), "Albums/Sunset_One.jpg")
    assert original["favorite"] is False

    response = client.put(_favorite_url(str(original["id"])), json={"favorite": True})

    assert response.status_code == 200
    assert response.json()["favorite"] is True
    assert client.get(f"/api/art/{original['id']}").json()["favorite"] is True
    assert client.post("/api/rescan").status_code == 200
    after_rescan = _artwork(client.get("/api/art").json(), "Albums/Sunset_One.jpg")
    assert after_rescan["favorite"] is True

    make_image(art_root / "Albums" / "Sunset_One.jpg", (20, 100, 180))
    assert client.post("/api/rescan").status_code == 200
    after_byte_change = _artwork(client.get("/api/art").json(), "Albums/Sunset_One.jpg")
    assert after_byte_change["id"] != original["id"]
    assert after_byte_change["favorite"] is True

    response = client.put(
        _favorite_url(str(after_byte_change["id"])), json={"favorite": False}
    )
    assert response.status_code == 200
    assert response.json()["favorite"] is False


def test_favorites_filter_intersects_with_existing_filter_groups(
    art_root: Path, client_factory: ClientFactory
) -> None:
    """Favorites is an independent filter group, not a collection or view."""
    (art_root / "Albums" / "Sunset_One.json").write_text(
        '{"collections": ["Landscape"]}', encoding="utf-8"
    )
    (art_root / "Albums" / "Nested" / "Blue-Ray.json").write_text(
        '{"collections": ["Landscape"]}', encoding="utf-8"
    )

    with client_factory() as client:
        payload = client.get("/api/art").json()
        sunset = _artwork(payload, "Albums/Sunset_One.jpg")
        blue = _artwork(payload, "Albums/Nested/Blue-Ray.png")
        _set_favorite(client, sunset, True)
        _set_favorite(client, blue, True)

        favorites = client.get("/api/art", params={"favorite": "true"})
        assert favorites.status_code == 200
        assert _paths(favorites.json()) == [
            "Albums/Sunset_One.jpg",
            "Albums/Nested/Blue-Ray.png",
        ]
        assert _paths(
            client.get("/api/art", params={"favorite": "true", "q": "sunset"}).json()
        ) == ["Albums/Sunset_One.jpg"]
        assert _paths(
            client.get(
                "/api/art",
                params={"favorite": "true", "folder": "Albums/Nested"},
            ).json()
        ) == ["Albums/Nested/Blue-Ray.png"]
        assert _paths(
            client.get(
                "/api/art",
                params={"favorite": "true", "collection": "sidecar:Landscape"},
            ).json()
        ) == ["Albums/Sunset_One.jpg", "Albums/Nested/Blue-Ray.png"]

        assert client.post(
            "/api/saved-searches",
            json={"name": "Nested", "folders": ["Albums/Nested"]},
        ).status_code == 201
        assert _paths(
            client.get(
                "/api/art",
                params={"favorite": "true", "collection": "saved-search:Nested"},
            ).json()
        ) == ["Albums/Nested/Blue-Ray.png"]
        assert _paths(
            client.get(
                "/api/art",
                params={"favorite": "true", "collection": "saved-search:Nested", "q": "sunset"},
            ).json()
        ) == []
        assert _paths(
            client.get(
                "/api/art",
                params=[
                    ("favorite", "true"),
                    ("q", "blue"),
                    ("folder", "Albums"),
                    ("collection", "sidecar:Landscape"),
                    ("collection", "saved-search:Nested"),
                ],
            ).json()
        ) == ["Albums/Nested/Blue-Ray.png"]


def test_favorite_survives_application_restart(
    client_factory: ClientFactory,
) -> None:
    """The SQLite catalog, rather than a running app, owns favorite state."""
    with client_factory() as client:
        artwork = _artwork(
            client.get("/api/art").json(), "Albums/Sunset_One.jpg"
        )
        _set_favorite(client, artwork, True)

    with client_factory() as client:
        persisted = _artwork(
            client.get("/api/art").json(), "Albums/Sunset_One.jpg"
        )
        assert persisted["favorite"] is True


def test_favorite_toggle_rejects_unknown_artwork(client: TestClient) -> None:
    """Unknown artwork IDs return a not-found response."""
    response = client.put(_favorite_url("missing"), json={"favorite": True})

    assert response.status_code == 404
    assert response.json()["detail"] == {"code": "artwork-not-found", "values": {}}


def test_favorite_input_validation(client: TestClient) -> None:
    """Invalid favorite payloads and query values are rejected."""
    artwork = _artwork(client.get("/api/art").json(), "Albums/Sunset_One.jpg")
    url = _favorite_url(str(artwork["id"]))

    assert client.put(url, json={}).status_code == 422
    assert client.put(url, json={"favorite": "not-a-boolean"}).status_code == 422
    assert client.get(
        "/api/art", params={"favorite": "not-a-boolean"}
    ).status_code == 422
