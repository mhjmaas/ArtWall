"""Test helpers that read and change the lists of styles, tags, and collections."""

from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient

from artwall.artworks.origins import Origin
from artwall.catalog.saving.curation import Curation
from support.edit_requests import detail


def lists(client: TestClient) -> dict[str, Any]:
    response = client.get("/api/lists")
    assert response.status_code == 200, response.text
    found: dict[str, Any] = response.json()
    return found


def entry(found: dict[str, Any], list_name: str, name: str) -> dict[str, Any]:
    [one] = [one for one in found[list_name] if one["name"] == name]
    return dict(one)


def names(found: dict[str, Any], list_name: str) -> list[str]:
    return [one["name"] for one in found[list_name]]


def add(client: TestClient, list_name: str, name: str) -> dict[str, Any]:
    response = client.post(f"/api/lists/{list_name}", json={"name": name})
    assert response.status_code == 200, response.text
    found: dict[str, Any] = response.json()
    assert found == lists(client)
    return found


def change(client: TestClient, list_name: str, **changes: object) -> dict[str, Any]:
    response = client.patch(f"/api/lists/{list_name}", json=changes)
    assert response.status_code == 200, response.text
    found: dict[str, Any] = response.json()
    assert found == lists(client)
    return found


def search(client: TestClient, name: str, **filters: list[str]) -> None:
    response = client.post("/api/saved-searches", json={"name": name, **filters})
    assert response.status_code == 201, response.text


def saved_search(client: TestClient, name: str) -> dict[str, Any]:
    [found] = [
        one
        for one in client.get("/api/saved-searches").json()["items"]
        if one["name"] == name
    ]
    return dict(found)


def rename(
    client: TestClient, list_name: str, name: str, to: str, combine: bool = False
) -> dict[str, Any]:
    response = client.post(
        f"/api/lists/{list_name}/rename",
        json={"name": name, "to": to, "combine": combine},
    )
    assert response.status_code == 200, response.text
    found: dict[str, Any] = response.json()
    assert found == lists(client)
    return found


def remove(client: TestClient, list_name: str, name: str) -> dict[str, Any]:
    response = client.delete(f"/api/lists/{list_name}", params={"name": name})
    assert response.status_code == 200, response.text
    found: dict[str, Any] = response.json()
    assert found == lists(client)
    return found


def total(client: TestClient, **filters: str) -> int:
    count: int = client.get("/api/art", params=filters).json()["total"]
    return count


def curate(client: TestClient, path: str, **found: Any) -> dict[str, Any]:
    """Let the Curator save something for a work, and return the work."""
    mark = {"folder": "Albums", "kind": "art"}
    assert client.put("/api/folders/mark", json=mark).status_code == 200
    curation = Curation("curated", "Found it.", **found)
    catalog = client.app.state.catalog  # type: ignore[attr-defined]
    catalog.save_curation(detail(client, path)["id"], curation)
    return detail(client, path)


def by_curator(*tags: str) -> dict[str, Origin]:
    return {name: Origin("curator") for name in tags}
