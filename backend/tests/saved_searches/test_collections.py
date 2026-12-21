"""External API tests for live saved-search collections."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient
from httpx import Response

from support.client import ClientFactory
from support.files import make_image


def artwork_paths(response: Response) -> list[str]:
    """Return relative paths from a successful artwork-page response."""
    assert response.status_code == 200
    return [item["relative_path"] for item in response.json()["items"]]


def test_saved_search_selection_reevaluates_against_current_catalog(
    client: TestClient, art_root: Path
) -> None:
    """A named saved predicate follows newly cataloged artwork."""
    created = client.post(
        "/api/saved-searches",
        json={"name": "Blue", "query": "blue"},
    )
    assert created.status_code == 201
    assert created.json() == {
        "name": "Blue",
        "query": "blue",
        "folders": [],
        "collections": [],
        "artists": [],
        "years": [],
        "tags": [],
        "styles": [],
        "kinds": [],
        "statuses": [],
    }

    selected = client.get("/api/art", params={"collection": "saved-search:Blue"})
    assert artwork_paths(selected) == ["Albums/Nested/Blue-Ray.png"]
    [option] = client.get("/api/art/options").json()["collections"]
    assert (option["source"], option["name"]) == ("saved-search", "Blue")

    make_image(art_root / "Albums" / "Blue_New.png", (20, 60, 180))
    assert client.post("/api/rescan").status_code == 200

    assert artwork_paths(
        client.get("/api/art", params={"collection": "saved-search:Blue"})
    ) == ["Albums/Blue_New.png", "Albums/Nested/Blue-Ray.png"]


def test_saved_search_predicates_compose_and_keep_source_identity(
    art_root: Path, client_factory: ClientFactory
) -> None:
    """Saved predicates OR within their group and intersect other groups."""
    (art_root / "Albums" / "Sunset_One.json").write_text(
        '{"collections": ["Favorites", "Landscape"]}', encoding="utf-8"
    )
    (art_root / "Albums" / "Nested" / "Blue-Ray.json").write_text(
        '{"collections": ["Favorites", "Landscape"]}', encoding="utf-8"
    )
    make_image(art_root / "Favorites" / "Physical.jpg", (90, 40, 120))

    with client_factory() as client:
        for search in (
            {"name": "Favorites", "query": "sunset"},
            {
                "name": "Curated",
                "collections": ["sidecar:Favorites", "sidecar:Landscape"],
            },
            {
                "name": "NestedCurated",
                "folders": ["Albums/Nested"],
                "collections": ["sidecar:Landscape"],
            },
        ):
            assert client.post("/api/saved-searches", json=search).status_code == 201

        options = client.get("/api/art/options").json()["collections"]
        assert {(option["source"], option["name"]) for option in options} == {
            ("sidecar", "Favorites"),
            ("sidecar", "Landscape"),
            ("saved-search", "Favorites"),
            ("saved-search", "Curated"),
            ("saved-search", "NestedCurated"),
        }

        assert artwork_paths(
            client.get("/api/art", params={"collection": "saved-search:Favorites"})
        ) == ["Albums/Sunset_One.jpg"]
        assert artwork_paths(
            client.get("/api/art", params={"collection": "sidecar:Favorites"})
        ) == ["Albums/Sunset_One.jpg", "Albums/Nested/Blue-Ray.png"]
        assert artwork_paths(
            client.get("/api/art", params={"folder": "Favorites"})
        ) == ["Favorites/Physical.jpg"]

        curated = client.get("/api/art", params={"collection": "saved-search:Curated"})
        assert artwork_paths(curated) == [
            "Albums/Sunset_One.jpg",
            "Albums/Nested/Blue-Ray.png",
        ]
        assert curated.json()["total"] == 2
        assert artwork_paths(
            client.get(
                "/api/art",
                params={"collection": "saved-search:NestedCurated"},
            )
        ) == ["Albums/Nested/Blue-Ray.png"]
        assert artwork_paths(
            client.get(
                "/api/art",
                params={
                    "collection": "saved-search:Curated",
                    "q": "blue",
                },
            )
        ) == ["Albums/Nested/Blue-Ray.png"]
        assert artwork_paths(
            client.get(
                "/api/art",
                params={
                    "collection": "saved-search:Curated",
                    "folder": "Albums/Nested",
                },
            )
        ) == ["Albums/Nested/Blue-Ray.png"]

        combined = client.get(
            "/api/art",
            params=[
                ("collection", "saved-search:Curated"),
                ("collection", "saved-search:Favorites"),
            ],
        )
        assert artwork_paths(combined) == [
            "Albums/Sunset_One.jpg",
            "Albums/Nested/Blue-Ray.png",
        ]
        assert combined.json()["total"] == 2


def test_saved_search_uses_stored_sidecar_collections(
    art_root: Path, client_factory: ClientFactory
) -> None:
    """Sidecar edits do not rewrite an existing saved predicate's inputs."""
    sidecar = art_root / "Albums" / "Sunset_One.json"
    sidecar.write_text('{"collections": ["Landscape"]}', encoding="utf-8")

    with client_factory() as client:
        assert (
            client.post(
                "/api/saved-searches",
                json={
                    "name": "Landscape",
                    "collections": ["sidecar:Landscape"],
                },
            ).status_code
            == 201
        )
        selected = client.get(
            "/api/art", params={"collection": "saved-search:Landscape"}
        )
        assert artwork_paths(selected) == ["Albums/Sunset_One.jpg"]

        sidecar.write_text('{"collections": ["Other"]}', encoding="utf-8")
        assert artwork_paths(
            client.get("/api/art", params={"collection": "saved-search:Landscape"})
        ) == ["Albums/Sunset_One.jpg"]
        assert artwork_paths(
            client.get("/api/art", params={"collection": "sidecar:Landscape"})
        ) == ["Albums/Sunset_One.jpg"]
        assert client.post("/api/rescan").status_code == 200
        assert artwork_paths(
            client.get("/api/art", params={"collection": "saved-search:Landscape"})
        ) == ["Albums/Sunset_One.jpg"]
        assert artwork_paths(
            client.get("/api/art", params={"collection": "sidecar:Landscape"})
        ) == ["Albums/Sunset_One.jpg"]
        sunset = client.get("/api/art", params={"q": "sunset"}).json()["items"][0]
        assert sunset["collections"] == ["Landscape"]

        make_image(art_root / "Albums" / "New.jpg", (10, 100, 160))
        (art_root / "Albums" / "New.json").write_text(
            '{"collections": ["Landscape"]}', encoding="utf-8"
        )
        assert client.post("/api/rescan").status_code == 200
        assert artwork_paths(
            client.get("/api/art", params={"collection": "saved-search:Landscape"})
        ) == ["Albums/New.jpg", "Albums/Sunset_One.jpg"]


def test_saved_search_management_api_validates_updates_and_deletes(
    client: TestClient,
) -> None:
    """Saved searches have a validated HTTP management lifecycle."""
    assert client.get("/api/saved-searches").json() == {"items": []}
    for name in ("", "   "):
        assert (
            client.post("/api/saved-searches", json={"name": name}).status_code == 422
        )
    assert (
        client.post(
            "/api/saved-searches",
            json={"name": "Bad", "collections": ["folder:Albums"]},
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/saved-searches",
            json={"name": "Bad", "collections": ["Landscape"]},
        ).status_code
        == 422
    )

    created = client.post("/api/saved-searches", json={"name": "Blue", "query": "blue"})
    assert created.status_code == 201
    assert (
        client.post(
            "/api/saved-searches", json={"name": "Blue", "query": "ray"}
        ).status_code
        == 409
    )
    assert client.get("/api/saved-searches").json() == {"items": [created.json()]}
    assert artwork_paths(
        client.get("/api/art", params={"collection": "saved-search:Blue"})
    ) == ["Albums/Nested/Blue-Ray.png"]

    updated = client.put(
        "/api/saved-searches/Blue",
        json={
            "name": "Blue",
            "query": "ray",
            "folders": ["Albums/Nested"],
        },
    )
    assert updated.status_code == 200
    assert updated.json()["query"] == "ray"
    assert updated.json()["folders"] == ["Albums/Nested"]
    assert artwork_paths(
        client.get("/api/art", params={"collection": "saved-search:Blue"})
    ) == ["Albums/Nested/Blue-Ray.png"]
    assert (
        client.put("/api/saved-searches/Blue", json={"name": "Other"}).status_code
        == 422
    )
    assert (
        client.put("/api/saved-searches/Missing", json={"name": "Missing"}).status_code
        == 404
    )

    assert client.delete("/api/saved-searches/Blue").status_code == 204
    assert client.get("/api/saved-searches").json() == {"items": []}
    assert (
        client.get("/api/art", params={"collection": "saved-search:Blue"}).json()[
            "total"
        ]
        == 0
    )
    assert client.delete("/api/saved-searches/Blue").status_code == 404

    slash_created = client.post(
        "/api/saved-searches", json={"name": "a/b", "query": "blue"}
    )
    assert slash_created.status_code == 201
    assert (
        client.put(
            "/api/saved-searches/a/b", json={"name": "a/b", "query": "ray"}
        ).status_code
        == 200
    )
    assert client.delete("/api/saved-searches/a/b").status_code == 204
    assert client.get("/api/saved-searches").json() == {"items": []}
