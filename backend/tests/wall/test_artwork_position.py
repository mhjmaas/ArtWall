"""Public API coverage for finding an artwork in the Active result set."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from support.client import rescan
from support.files import make_image


def position_of(
    client: TestClient, artwork_id: str, **filters: str | list[str]
) -> int | None:
    """Return where an artwork hangs among those that match the filters."""
    response = client.get(
        "/api/art/position", params={"id": artwork_id, **filters}
    )
    assert response.status_code == 200
    position: int | None = response.json()["position"]
    return position


@pytest.mark.parametrize(
    "filters",
    [
        {},
        {"q": "piece 1"},
        {"folder": ["Numbered", "Albums"]},
        {"favorite": "true"},
        {"collection": ["sidecar:Even"]},
        {"collection": ["saved-search:Ones", "sidecar:Even"], "folder": "Numbered"},
    ],
)
def test_position_agrees_with_the_wall(
    client: TestClient, art_root: Path, filters: dict[str, Any]
) -> None:
    """An offset at an artwork's position starts with that artwork."""
    for index in range(20):
        picture = art_root / "Numbered" / f"Piece_{index}.png"
        make_image(picture, (index, 40, 60))
        if index % 2 == 0:
            picture.with_suffix(".json").write_text(
                '{"collections": ["Even"]}', encoding="utf-8"
            )
    for artwork in rescan(client)["items"][::3]:
        client.put(f"/api/art/{artwork['id']}/favorite", json={"favorite": True})
    client.post("/api/saved-searches", json={"name": "Ones", "query": "piece_1"})

    hung = client.get("/api/art", params=filters).json()["items"]
    hung_ids = [artwork["id"] for artwork in hung]
    assert len(hung_ids) > 5
    for artwork in client.get("/api/art").json()["items"]:
        expected = (
            hung_ids.index(artwork["id"]) if artwork["id"] in hung_ids else None
        )
        assert position_of(client, artwork["id"], **filters) == expected


def test_position_follows_a_rescan(client: TestClient, art_root: Path) -> None:
    """New artwork before it moves an artwork along, and a deleted one is gone."""
    last = client.get("/api/art").json()["items"][-1]
    assert position_of(client, last["id"]) == 2

    make_image(art_root / "Aardvark.png", (1, 2, 3))
    rescan(client)
    assert position_of(client, last["id"]) == 3

    (art_root / last["relative_path"]).unlink()
    rescan(client)
    assert position_of(client, last["id"]) is None


def test_position_needs_an_id_and_valid_filters(client: TestClient) -> None:
    """A request without an artwork or with an unknown source is refused."""
    assert client.get("/api/art/position").status_code == 422
    refused = client.get(
        "/api/art/position", params={"id": "any", "collection": "nowhere:Blue"}
    )
    assert refused.status_code == 422


@pytest.mark.parametrize("change", ["rename", "edit"])
def test_position_finds_an_artwork_by_its_previous_id(
    client: TestClient, art_root: Path, change: str
) -> None:
    """An artwork whose file was renamed or changed is still the same one."""
    first = client.get("/api/art").json()
    old = first["items"][1]
    assert old["relative_path"] == "Albums/Sunset_One.jpg"
    source = art_root / "Albums" / "Sunset_One.jpg"
    if change == "rename":
        # Its copy stays, and is another artwork.
        source.rename(source.with_name("Zebra.jpg"))
    else:
        make_image(source, (9, 9, 9))
    current = rescan(client)["items"][1]

    place = client.get("/api/art/position", params={"id": old["id"]}).json()
    assert current["id"] != old["id"]
    assert place["id"] == current["id"]
    assert place["position"] == 1
    assert place["snapshot"] > first["snapshot"]
    # It stays known by that ID, whatever happens to the file next.
    (art_root / current["relative_path"]).rename(art_root / "Zzz.jpg")
    current = rescan(client)["items"][0]
    assert current["relative_path"] == "Zzz.jpg"
    again = client.get("/api/art/position", params={"id": old["id"]}).json()
    assert again["id"] == current["id"]


def test_position_tells_gone_from_not_matching(
    client: TestClient, art_root: Path
) -> None:
    """A deleted artwork has no ID any more, even when a copy of it remains."""
    copy = client.get("/api/art").json()["items"][0]
    assert copy["relative_path"] == "Albums/Copy.jpg"
    outside = client.get(
        "/api/art/position", params={"id": copy["id"], "q": "sunset"}
    ).json()
    assert (outside["id"], outside["position"]) == (copy["id"], None)

    (art_root / "Albums" / "Copy.jpg").unlink()
    rescan(client)
    gone = client.get("/api/art/position", params={"id": copy["id"]}).json()
    assert (gone["id"], gone["position"]) == (None, None)
