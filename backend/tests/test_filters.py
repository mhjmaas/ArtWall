"""External API tests for Active result text and folder filters."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient
from httpx import Response

from artwall.config import Settings
from conftest import ClientFactory, make_image


def artwork_paths(response: Response) -> list[str]:
    """Return relative paths from a successful artwork-page response."""
    assert response.status_code == 200
    return [item["relative_path"] for item in response.json()["items"]]


def test_text_query_terms_are_anded(client: TestClient) -> None:
    """Every whitespace-separated term must match a searchable field."""
    response = client.get("/api/art", params={"q": "ray BLUE"})

    assert artwork_paths(response) == ["Albums/Nested/Blue-Ray.png"]
    assert artwork_paths(client.get("/api/art", params={"q": "blue sunset"})) == []
    assert artwork_paths(client.get("/api/art", params={"q": "nested blue"})) == [
        "Albums/Nested/Blue-Ray.png"
    ]


def test_folder_filters_compose_without_duplicate_artworks(
    client: TestClient,
) -> None:
    """Descendants, ORed folders, and text constraints compose without duplicates."""
    all_paths = [
        "Albums/Copy.jpg",
        "Albums/Nested/Blue-Ray.png",
        "Albums/Sunset_One.jpg",
    ]

    assert (
        artwork_paths(client.get("/api/art", params={"folder": "Albums"})) == all_paths
    )

    overlapping = client.get(
        "/api/art",
        params=[("folder", "Albums"), ("folder", "Albums/Nested")],
    )
    assert artwork_paths(overlapping) == all_paths
    assert overlapping.json()["total"] == len(all_paths)
    assert len({item["id"] for item in overlapping.json()["items"]}) == len(all_paths)

    assert (
        artwork_paths(
            client.get("/api/art", params={"folder": "Albums/Nested", "q": "sunset"})
        )
        == []
    )
    assert artwork_paths(
        client.get("/api/art", params={"folder": "Albums/Nested", "q": "blue"})
    ) == ["Albums/Nested/Blue-Ray.png"]

    assert artwork_paths(client.get("/api/art", params={"q": ""})) == all_paths


def test_artwork_pages_include_physical_folder_choices(
    client: TestClient,
) -> None:
    """Folder choices include direct and ancestor physical folders."""
    payload = client.get("/api/art").json()

    assert payload["folders"] == ["Albums", "Albums/Nested"]


def test_empty_folder_values_are_ignored(client: TestClient) -> None:
    """Empty folder entries neither select the root nor override valid values."""
    all_paths = [
        "Albums/Copy.jpg",
        "Albums/Nested/Blue-Ray.png",
        "Albums/Sunset_One.jpg",
    ]

    assert artwork_paths(client.get("/api/art", params={"folder": ""})) == all_paths
    assert artwork_paths(
        client.get(
            "/api/art",
            params=[("folder", "Albums/Nested"), ("folder", "")],
        )
    ) == ["Albums/Nested/Blue-Ray.png"]


def test_collection_filter_input_validation(client: TestClient) -> None:
    """Empty values are ignored, while ambiguous or unsupported values fail."""
    assert client.get("/api/art", params={"collection": ""}).status_code == 200
    assert client.get("/api/art", params={"collection": ""}).json()["total"] == 3

    for value in ("Favorites", "sidecar:", "folder:Favorites"):
        response = client.get("/api/art", params={"collection": value})
        assert response.status_code == 422
        assert "collection" in response.json()["detail"].lower()


def test_sidecar_collection_filters_are_source_qualified(
    settings: Settings, art_root: Path, client_factory: ClientFactory
) -> None:
    """Sidecar collections compose without conflating same-named folders."""
    (art_root / "Albums" / "Sunset_One.json").write_text(
        '{"collections": ["Favorites", "Landscape"]}', encoding="utf-8"
    )
    (art_root / "Albums" / "Nested" / "Blue-Ray.json").write_text(
        '{"collections": ["Favorites"]}', encoding="utf-8"
    )
    make_image(art_root / "Favorites" / "Physical.jpg", (90, 40, 120))

    with client_factory() as client:
        assert client.post("/api/rescan").status_code == 200

        payload = client.get("/api/art").json()
        assert payload["collections"] == [
            {"source": "sidecar", "name": "Favorites"},
            {"source": "sidecar", "name": "Landscape"},
        ]

        selected = client.get(
            "/api/art",
            params=[
                ("collection", "sidecar:Favorites"),
                ("collection", "sidecar:Landscape"),
            ],
        )
        assert artwork_paths(selected) == [
            "Albums/Nested/Blue-Ray.png",
            "Albums/Sunset_One.jpg",
        ]
        assert selected.json()["total"] == 2
        assert len({item["id"] for item in selected.json()["items"]}) == 2

        assert artwork_paths(
            client.get(
                "/api/art",
                params={"collection": "sidecar:Favorites", "q": "sunset"},
            )
        ) == ["Albums/Sunset_One.jpg"]
        assert artwork_paths(
            client.get(
                "/api/art",
                params={
                    "collection": "sidecar:Favorites",
                    "folder": "Albums/Nested",
                },
            )
        ) == ["Albums/Nested/Blue-Ray.png"]

        assert artwork_paths(
            client.get("/api/art", params={"folder": "Favorites"})
        ) == ["Favorites/Physical.jpg"]
        assert (
            artwork_paths(
                client.get(
                    "/api/art",
                    params={"folder": "Favorites", "collection": "sidecar:Favorites"},
                )
            )
            == []
        )
