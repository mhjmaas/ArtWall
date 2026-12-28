"""Public API coverage for a wall in groups other than its folders."""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from support.client import ClientFactory, rescan
from support.files import make_image
from support.language_requests import speak

WORKS: dict[str, dict[str, Any]] = {
    "A/Beach": {
        "artist": "Émile Zed",
        "year": 1885,
        "tags": ["sea", "evening"],
        "collections": ["Guest Room", "Boats"],
    },
    "A/Cliff": {"artist": "anna Ode", "year": 1550, "tags": ["Sea"]},
    "A/In/Dune": {"artist": "Anna Ode", "tags": ["sea"], "collections": ["Boats"]},
    "B/Elm": {"artist": "Anna Ode", "year": 1601, "tags": ["trees"]},
    "B/Fog": {},
}

Sections = list[tuple[str, int]]

# How sections_of tells a section that has a code and no name.
NONE, FAVORITES = "code ", "code favorites"


@pytest.fixture
def wall(art_root: Path, client_factory: ClientFactory) -> Iterator[TestClient]:
    """An art root with these works alone, and their details from sidecar files."""
    for old in list((art_root / "Albums").rglob("*.*")):
        old.unlink()
    for index, (name, details) in enumerate(WORKS.items()):
        picture = art_root / f"{name}.png"
        make_image(picture, (index * 20, 40, 60))
        picture.with_suffix(".json").write_text(json.dumps(details), encoding="utf-8")
    with client_factory() as client:
        yield client


def sections_of(client: TestClient, **params: Any) -> Sections:
    """Return the name, or else the code, and the size of every section."""
    response = client.get("/api/art/sections", params=params)
    assert response.status_code == 200
    return [
        (f"code {one['key']}" if one["name"] is None else one["name"], one["count"])
        for one in response.json()["sections"]
    ]


def tag_keys(client: TestClient) -> dict[str, str]:
    """Return the keys of the sections by tag, by their names."""
    answer = client.get("/api/art/sections", params={"group": "tag"})
    return {one["name"]: one["key"] for one in answer.json()["sections"]}


def titles_of(client: TestClient, **params: Any) -> list[str]:
    """Return the title in every place of the wall."""
    response = client.get("/api/art", params={"limit": 100, **params})
    assert response.status_code == 200
    page = response.json()
    assert page["total"] == len(page["items"])
    return [artwork["title"] for artwork in page["items"]]


def id_of(client: TestClient, title: str) -> str:
    """Return the Artwork ID of the work with this title."""
    items = client.get("/api/art").json()["items"]
    return str(next(one["id"] for one in items if one["title"] == title))


def like(client: TestClient, title: str) -> None:
    """Make a work a Favorite."""
    address = f"/api/art/{id_of(client, title)}/favorite"
    assert client.put(address, json={"favorite": True}).status_code == 200


def test_artists_go_by_name_and_the_unknown_one_comes_last(wall: TestClient) -> None:
    """Spellings of one name are one section, by the most common one."""
    assert sections_of(wall, group="artist") == [
        ("Anna Ode", 3),
        ("Émile Zed", 1),
        (NONE, 1),
    ]
    assert titles_of(wall, group="artist") == ["Cliff", "Dune", "Elm", "Beach", "Fog"]


def test_years_go_by_time(wall: TestClient) -> None:
    """The oldest works come first, and those without a year last."""
    assert sections_of(wall, group="year") == [
        ("code before-1600", 1),
        ("code 1600-1699", 1),
        ("code 1880-1889", 1),
        ("code no-year", 2),
    ]


def test_works_without_a_style_come_last(wall: TestClient) -> None:
    """A style that was given makes a section before the works without one."""
    assert sections_of(wall, group="style") == [(NONE, 5)]
    style = wall.get("/api/art/options").json()["style_choices"][0]["name"]
    edited = wall.patch(f"/api/art/{id_of(wall, 'Fog')}", json={"style": style})
    assert edited.status_code == 200
    assert sections_of(wall, group="style") == [(style, 1), (NONE, 4)]


def test_a_work_hangs_with_each_of_its_tags(wall: TestClient) -> None:
    """The wall has more places than works then, and tells both numbers."""
    assert sections_of(wall, group="tag") == [
        ("evening", 1),
        ("sea", 3),
        ("trees", 1),
        (NONE, 1),
    ]
    assert titles_of(wall, group="tag") == [
        "Beach",
        *("Beach", "Cliff", "Dune"),
        "Elm",
        "Fog",
    ]
    page = wall.get("/api/art", params={"group": "tag"}).json()
    assert (page["total"], page["works"]) == (6, 5)


def test_collections_include_favorites_and_saved_searches(wall: TestClient) -> None:
    """Favorites come first, and the works in no collection last."""
    like(wall, "Elm")
    search = {"name": "By Anna", "artists": ["Anna Ode"], "folders": ["A"]}
    assert wall.post("/api/saved-searches", json=search).status_code == 201

    assert sections_of(wall, group="collection") == [
        (FAVORITES, 1),
        ("Boats", 2),
        ("By Anna", 2),
        ("Guest Room", 1),
        (NONE, 1),
    ]
    assert titles_of(wall, group="collection") == [
        "Elm",
        *("Beach", "Dune"),
        *("Cliff", "Dune"),
        "Beach",
        "Fog",
    ]


def test_favorites_and_saved_searches_change_the_groups_at_once(
    wall: TestClient,
) -> None:
    """Neither needs a new snapshot, so nothing old may be kept."""
    before = sections_of(wall, group="collection")
    like(wall, "Fog")
    liked = sections_of(wall, group="collection")
    assert liked == [(FAVORITES, 1), *before[:-1], (NONE, 2)]

    wall.post("/api/saved-searches", json={"name": "Elms", "query": "elm"})
    assert ("Elms", 1) in sections_of(wall, group="collection")
    wall.put("/api/saved-searches/Elms", json={"name": "Elms", "query": "b"})
    assert ("Elms", 3) in sections_of(wall, group="collection")


@pytest.mark.parametrize(
    ("params", "expected"),
    [
        ({"group": "tag", "tag": ["SEA", "trees"]}, [("sea", 3), ("trees", 1)]),
        ({"group": "artist", "artist": "anna ode"}, [("Anna Ode", 3)]),
        (
            {"group": "collection", "collection": ["sidecar:Guest Room"]},
            [("Guest Room", 1)],
        ),
        ({"group": "folder", "folder": ["B", "A"]}, [("A", 3), ("B", 2)]),
        ({"group": "folder", "folder": ["A", "A/In"]}, [("A", 2), ("A/In", 1)]),
        ({"group": "folder", "tag": "sea"}, [("A", 2), ("A/In", 1)]),
        ({"group": "folder", "q": "elm"}, [("B", 1)]),
        ({"group": "artist", "q": "nothing"}, []),
    ],
)
def test_picked_filters_are_the_only_groups(
    wall: TestClient, params: dict[str, Any], expected: Sections
) -> None:
    """Other names of the matching works make no groups of their own."""
    assert sections_of(wall, **params) == expected
    assert len(titles_of(wall, **params)) == sum(count for _, count in expected)


def test_favorites_alone_are_one_group(wall: TestClient) -> None:
    """They do not hang in their other collections too."""
    like(wall, "Beach")
    params = {"group": "collection", "favorite": "true"}
    assert sections_of(wall, **params) == [(FAVORITES, 1)]


@pytest.mark.parametrize("group", ["folder", "artist", "year", "tag", "collection"])
def test_every_place_is_found_again(wall: TestClient, group: str) -> None:
    """An artwork's position in a section is where the wall has it."""
    like(wall, "Elm")
    params = {"group": group}
    items = wall.get("/api/art", params=params).json()["items"]
    sections = wall.get("/api/art/sections", params=params).json()["sections"]
    keys = [one["key"] for one in sections for _ in range(one["count"])]
    for place, (artwork, key) in enumerate(zip(items, keys, strict=True)):
        asked = {**params, "id": artwork["id"], "section": key}
        assert wall.get("/api/art/position", params=asked).json()["position"] == place


def test_leaving_a_section_is_not_leaving_the_wall(wall: TestClient) -> None:
    """The answer tells the two apart, also by folder."""
    beach, keys = id_of(wall, "Beach"), tag_keys(wall)
    for params, matches in (
        ({"group": "tag", "section": keys["trees"]}, True),
        ({"group": "folder", "section": "B"}, True),
        ({"group": "tag", "section": keys["sea"], "tag": "trees"}, False),
        ({"q": "elm"}, False),
    ):
        answer = wall.get("/api/art/position", params={"id": beach, **params}).json()
        assert (answer["position"], answer["matches"]) == (None, matches)


def test_a_work_that_left_a_section_has_no_place_there(wall: TestClient) -> None:
    """Its other places do not count, and without a section the first one does."""
    beach, keys = {"id": id_of(wall, "Beach"), "group": "tag"}, tag_keys(wall)

    def place(**params: str) -> int | None:
        answer = wall.get("/api/art/position", params={**beach, **params}).json()
        position: int | None = answer["position"]
        return position

    assert place() == 0
    assert place(section=keys["sea"]) == 1
    assert place(section=keys["trees"]) is None
    assert place(section="gone") is None
    assert place(tag="trees") is None


@pytest.mark.parametrize("group", ["artist", "tag", "collection"])
def test_batches_fit_together(wall: TestClient, group: str) -> None:
    """An offset starts anywhere, also between two places of one work."""
    whole = titles_of(wall, group=group)
    parts = [
        wall.get("/api/art", params={"group": group, "limit": 2, "offset": offset})
        for offset in range(0, len(whole) + 2, 2)
    ]
    assert [one["title"] for part in parts for one in part.json()["items"]] == whole


def test_going_on_after_a_work_needs_a_single_place(wall: TestClient) -> None:
    """After a work that hangs twice could mean two places."""
    params = {"after": id_of(wall, "Dune"), "group": "artist"}
    items = wall.get("/api/art", params=params).json()["items"]
    assert [one["title"] for one in items] == ["Elm", "Beach", "Fog"]
    for group in ("tag", "collection"):
        refused = wall.get("/api/art", params={**params, "group": group})
        assert refused.status_code == 422


def test_a_random_work_tells_its_place(wall: TestClient) -> None:
    """The place belongs to the wall in the same groups."""
    for _ in range(10):
        chosen = wall.get("/api/art/random", params={"group": "collection"}).json()
        hung = wall.get(
            "/api/art",
            params={"group": "collection", "offset": chosen["position"], "limit": 1},
        ).json()["items"]
        assert hung[0]["id"] == chosen["artwork"]["id"]


def test_groups_follow_a_scan(wall: TestClient, art_root: Path) -> None:
    """New art joins its section in the next snapshot."""
    picture = art_root / "C" / "Gulf.png"
    make_image(picture, (200, 1, 1))
    picture.with_suffix(".json").write_text('{"tags": ["sea"]}', encoding="utf-8")
    page = rescan(wall)
    answer = wall.get("/api/art/sections", params={"group": "tag"}).json()
    assert answer["snapshot"] == page["snapshot"]
    assert ("sea", 4) in sections_of(wall, group="tag")


def test_an_unknown_group_is_refused(wall: TestClient) -> None:
    """Only what the wall can be grouped by is accepted."""
    for address in ("/api/art", "/api/art/sections", "/api/art/random"):
        assert wall.get(address, params={"group": "color"}).status_code == 422


def test_groups_follow_the_language(wall: TestClient) -> None:
    """With the same counts, and in the order of the names that show."""
    for title, tags, style in (
        ("Beach", ["harbour", "winter", "trees"], "Baroque"),
        ("Cliff", ["harbour", "autumn"], "Ancient Art"),
        ("Fog", ["trees"], "Cubism"),
    ):
        address = f"/api/art/{id_of(wall, title)}"
        details = {"tags": tags, "style": style}
        assert wall.patch(address, json=details).status_code == 200
    english = {by: sections_of(wall, group=by) for by in ("tag", "style")}
    assert english == {
        "tag": [
            ("autumn", 1),
            ("harbour", 2),
            ("sea", 1),
            ("trees", 3),
            ("winter", 1),
        ],
        "style": [("Ancient Art", 1), ("Baroque", 1), ("Cubism", 1), (NONE, 2)],
    }

    speak(wall, "nl")

    assert sections_of(wall, group="tag") == [
        ("haven", 2),
        ("herfst", 1),
        ("sea", 1),
        ("trees", 3),
        ("winter", 1),
    ]
    assert sections_of(wall, group="style") == [
        ("Barok", 1),
        ("Kubisme", 1),
        ("Kunst uit de oudheid", 1),
        (NONE, 2),
    ]
    # The names of before the switch pick the same groups.
    picked = {"group": "tag", "tag": ["harbour", "winter"]}
    assert sections_of(wall, **picked) == [("haven", 2), ("winter", 1)]

    speak(wall, "en")
    assert {by: sections_of(wall, group=by) for by in ("tag", "style")} == english
