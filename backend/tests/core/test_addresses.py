"""How an ID or a name travels in the address of a request."""

from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import unquote

import pytest
from fastapi.testclient import TestClient

from artwall.core.addresses import from_address, to_address
from support.client import ClientFactory
from support.files import make_image

# What a file can be called, and what a proxy may read as something else. Home
# Assistant refuses the last two in any address, as an attack.
NAMES = [
    "50% #1?.png",
    "literal%20space.png",
    "Étretat, à l'aube + more & less.png",
    "~tilde.png",
    "Concatenation (1962).png",
    "Union, select works (all)....png",
]


@pytest.mark.parametrize("name", NAMES)
def test_an_address_has_only_letters_that_no_proxy_changes(name: str) -> None:
    address = to_address(name)

    assert re.fullmatch(r"~[A-Za-z0-9_-]+", address)
    assert unquote(address) == address
    assert from_address(address) == name


def test_a_known_address_stays_the_same() -> None:
    """The frontend writes them too, and links are shared, so they cannot change."""
    assert to_address("Blå #1?") == "~QmzDpSAjMT8"


@pytest.mark.parametrize("text", ["sha256:ab:Sea/a.png", "~", "~not base64!", "~/w"])
def test_what_is_no_address_is_taken_as_it_is(text: str) -> None:
    """Such as an Artwork ID that somebody wrote in an address themselves."""
    assert from_address(text) == text


@pytest.mark.parametrize("name", NAMES)
def test_an_artwork_with_any_name_is_found_by_its_address(
    client_factory: ClientFactory, art_root: Path, name: str
) -> None:
    make_image(art_root / "Odd" / name, (9, 90, 30))
    with client_factory() as client:
        artwork = _named(client, name)
        address = to_address(artwork["id"])

        opened = client.get(f"/api/art/{address}")
        assert opened.json()["filename"] == name
        favorite = client.put(f"/api/art/{address}/favorite", json={"favorite": True})
        assert favorite.json()["favorite"] is True
        edited = client.patch(f"/api/art/{address}", json={"title": "Mine"})
        assert edited.json()["title"] == "Mine"
        body = {"frame": None, "mat": None}
        assert client.post(f"/api/art/{address}/send", json=body).status_code == 200
        place = client.get("/api/art/position", params={"id": address})
        assert place.json()["id"] == artwork["id"]
        after = client.get("/api/art", params={"after": address, "limit": 1})
        assert artwork["id"] not in [one["id"] for one in after.json()["items"]]
        assert client.get(f"/artwork/{address}").status_code == 200


def test_the_addresses_of_pictures_pass_any_proxy(
    client_factory: ClientFactory, art_root: Path
) -> None:
    make_image(art_root / "Concatenation (1962) #2.png", (9, 90, 30))
    with client_factory() as client:
        artwork = _named(client, "Concatenation (1962) #2.png")
        for address in (artwork["thumbnail_url"], artwork["original_url"]):
            assert re.fullmatch(r"/api/art/[a-z]+\?id=~[A-Za-z0-9_-]+", address)
            assert client.get(address).headers["content-type"].startswith("image/")


def test_a_saved_search_with_any_name_can_be_changed(client: TestClient) -> None:
    name = "Concat (50% #1?)"
    address = f"/api/saved-searches/{to_address(name)}"
    assert client.post("/api/saved-searches", json={"name": name}).status_code == 201

    changed = client.put(address, json={"name": name, "query": "sea"})
    assert changed.json()["query"] == "sea"
    assert client.delete(address).status_code == 204
    assert client.get("/api/saved-searches").json() == {"items": []}


def _named(client: TestClient, filename: str) -> dict:
    items = client.get("/api/art").json()["items"]
    return next(item for item in items if item["filename"] == filename)
