"""External API tests for Active result text and folder filters."""

from __future__ import annotations

from fastapi.testclient import TestClient
from httpx import Response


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
