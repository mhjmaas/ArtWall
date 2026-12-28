"""What filters and groups works without an artist, a style, or a year, and the periods:
codes, which no name can be, and the words that addresses had for them before."""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from support.client import ClientFactory
from support.files import make_image
from support.list_requests import add, rename, saved_search

WORKS: dict[str, dict[str, Any]] = {
    "Nobody": {"tags": ["Favorites"], "collections": ["Favorites"]},
    "Early": {"artist": "Anna Ode", "year": 1550},
    "Named": {"artist": "Artist unknown", "year": 1885, "tags": ["No tags yet"]},
    "Tilde": {"artist": "~none", "year": 1960, "collections": ["In no collection"]},
}


@pytest.fixture
def client(art_root: Path, client_factory: ClientFactory) -> Iterator[TestClient]:
    """Works of which some have the very words and codes as names."""
    for old in list((art_root / "Albums").rglob("*.*")):
        old.unlink()
    for index, (name, details) in enumerate(WORKS.items()):
        picture = art_root / f"{name}.png"
        make_image(picture, (index * 20, 40, 60))
        picture.with_suffix(".json").write_text(json.dumps(details), encoding="utf-8")
    with client_factory() as opened:
        yield opened


def found(client: TestClient, **params: object) -> set[str]:
    page = client.get("/api/art", params=params)
    assert page.status_code == 200, page.text
    return {one["title"] for one in page.json()["items"]}


def give_style(client: TestClient, title: str, style: str) -> None:
    [work] = client.get("/api/art", params={"title": title}).json()["items"]
    response = client.patch(f"/api/art/{work['id']}", json={"style": style})
    assert response.status_code == 200, response.text


def test_a_name_like_a_label_or_a_code_is_an_entry_of_its_own(
    client: TestClient,
) -> None:
    options = client.get("/api/art/options").json()
    assert options["artists"] == [
        {"name": "Anna Ode", "count": 1},
        {"name": "Artist unknown", "count": 1},
        {"name": "~none", "count": 1},
        {"name": None, "count": 1},
    ]
    assert found(client, artist="~none") == {"Nobody"}
    assert found(client, artist="~~artist UNKNOWN") == {"Named"}
    assert found(client, artist="~~~none") == {"Tilde"}
    assert found(client, artist=["~none", "Anna Ode"]) == {"Nobody", "Early"}

    add(client, "styles", "No style yet")
    give_style(client, "Early", "No style yet")
    assert client.get("/api/art/options").json()["styles"] == [
        {"name": "No style yet", "count": 1},
        {"name": None, "count": 3},
    ]
    assert found(client, style="~~No style yet") == {"Early"}
    assert found(client, style="~none") == {"Nobody", "Named", "Tilde"}


def test_groups_keep_such_names_apart(client: TestClient) -> None:
    def sections(**params: object) -> list[tuple[str, str | None, int]]:
        """Return the sections, each with its code when no user named it."""
        found = client.get("/api/art/sections", params=params).json()["sections"]
        codes = {one["key"] for one in found if one["name"] is None}
        named = [one["key"] for one in found if one["name"] is not None]
        assert len(set(named) - codes) == len(named)
        return [
            (one["key"] if one["name"] is None else "named", one["name"], one["count"])
            for one in found
        ]

    assert sections(group="artist") == [
        ("named", "Anna Ode", 1),
        ("named", "Artist unknown", 1),
        ("named", "~none", 1),
        ("", None, 1),
    ]
    assert sections(group="artist", artist="~none") == [("", None, 1)]
    assert sections(group="artist", artist="~~Artist unknown") == [
        ("named", "Artist unknown", 1)
    ]
    assert sections(group="tag") == [
        ("named", "Favorites", 1),
        ("named", "No tags yet", 1),
        ("", None, 2),
    ]
    [work] = client.get("/api/art", params={"title": "Early"}).json()["items"]
    client.put(f"/api/art/{work['id']}/favorite", json={"favorite": True})
    assert sections(group="collection") == [
        ("favorites", None, 1),
        ("named", "Favorites", 1),
        ("named", "In no collection", 1),
        ("", None, 1),
    ]


def test_the_words_of_old_addresses_find_what_they_found(client: TestClient) -> None:
    """They stood for the works without a name, and for those with these very words."""
    assert found(client, artist="Artist unknown") == {"Nobody", "Named"}
    assert found(client, artist=" artist  UNKNOWN") == {"Nobody", "Named"}
    assert found(client, style="No style yet") == set(WORKS)
    assert found(client, year="Before 1600") == {"Early"}
    assert found(client, year=["1880s", "1950 and later"]) == {"Named", "Tilde"}
    assert found(client, year="Year unknown") == {"Nobody"}
    # Only what stands for no artist is another word for a style.
    assert found(client, style="Artist unknown") == set()


def test_a_saved_search_keeps_codes_also_when_it_was_sent_the_words(
    client: TestClient,
) -> None:
    add(client, "styles", "No style yet")
    give_style(client, "Early", "No style yet")
    search = {
        "name": "Old",
        "artists": ["Artist unknown", "Anna Ode"],
        "styles": ["No style yet"],
        "years": ["Before 1600", "Year unknown", "1880s"],
    }
    assert client.post("/api/saved-searches", json=search).status_code == 201

    kept = saved_search(client, "Old")
    assert kept["artists"] == ["~none", "~~Artist unknown", "Anna Ode"]
    assert kept["styles"] == ["~none", "~~No style yet"]
    assert kept["years"] == ["before-1600", "no-year", "1880-1889"]
    assert found(client, collection="saved-search:Old") == {"Nobody", "Named", "Early"}

    # What is renamed is the user's own style, and never the works without one.
    rename(client, "styles", "No style yet", "~Loose")
    assert saved_search(client, "Old")["styles"] == ["~none", "~~~Loose"]
    assert found(client, collection="saved-search:Old") == {"Nobody", "Named", "Early"}
