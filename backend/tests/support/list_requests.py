"""Test helpers that read and change the lists of styles, tags, and collections."""

from __future__ import annotations

import unicodedata
from collections.abc import Iterable
from typing import Any

from fastapi.testclient import TestClient
from httpx import Response

from artwall.artworks.origins import Origin
from artwall.artworks.search_text import name_key
from artwall.catalog.saving.curation import Curation
from support.edit_requests import detail


def lists(client: TestClient) -> dict[str, Any]:
    response = client.get("/api/lists")
    assert response.status_code == 200, response.text
    found: dict[str, Any] = response.json()
    return found


def entry(found: dict[str, Any], list_name: str, name: str) -> dict[str, Any]:
    """Return an entry by its name, without its ID, which only tells it apart."""
    [one] = [one for one in found[list_name] if one["name"] == name]
    return {key: value for key, value in one.items() if key != "id"}


def names(found: dict[str, Any], list_name: str) -> list[str]:
    return [one["name"] for one in found[list_name]]


def add(client: TestClient, list_name: str, name: str) -> dict[str, Any]:
    response = client.post(f"/api/lists/{list_name}", json={"name": name})
    assert response.status_code == 200, response.text
    found: dict[str, Any] = response.json()
    assert found == lists(client)
    return found


def id_of(client: TestClient, list_name: str, name: str) -> int:
    """Return the ID of the entry that shows a name, in any letter case. It is the first
    one of two."""
    found = lists(client)[list_name]
    return int(
        next(one["id"] for one in found if name_key(one["name"]) == name_key(name))
    )


def change(
    client: TestClient, list_name: str, name: str, **changes: object
) -> dict[str, Any]:
    entry_id = id_of(client, list_name, name)
    return _changed(
        client,
        client.patch(f"/api/lists/{list_name}", json={"id": entry_id, **changes}),
    )


def _changed(client: TestClient, response: Response) -> dict[str, Any]:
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


def rename(client: TestClient, list_name: str, name: str, to: str) -> dict[str, Any]:
    entry = {"id": id_of(client, list_name, name), "to": to}
    return _changed(client, client.post(f"/api/lists/{list_name}/rename", json=entry))


def combine(client: TestClient, list_name: str, name: str, into: str) -> dict[str, Any]:
    """Let one entry go on as another one."""
    both = {
        "id": id_of(client, list_name, name),
        "into": id_of(client, list_name, into),
    }
    return _changed(client, client.post(f"/api/lists/{list_name}/combine", json=both))


def remove(client: TestClient, list_name: str, name: str) -> dict[str, Any]:
    which = {"id": id_of(client, list_name, name)}
    return _changed(client, client.delete(f"/api/lists/{list_name}", params=which))


def alphabetical(names: Iterable[str]) -> list[str]:
    """Return names from A to Z, where accents and capitals make no difference."""

    def plain(name: str) -> str:
        letters = unicodedata.normalize("NFD", name)
        return letters.encode("ascii", "ignore").decode().lower()

    return sorted(names, key=plain)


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


def suggested_tags(client: TestClient) -> dict[str, str]:
    """Return the tags that the Curator suggested, each with its language."""
    waits = client.get("/api/lists/proposal").json()["suggestions"]["tags"]
    return {one["name"]: one["language"] for one in waits}
