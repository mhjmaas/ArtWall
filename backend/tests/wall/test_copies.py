"""Where artwork hangs that is in more than one folder, and how it is counted."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from support.client import ClientFactory, rescan
from support.copies import copy_to
from support.files import make_image

Sections = list[tuple[str, list[str]]]

# The folders of each picture. The first place on the wall comes first.
PICTURES = {
    "Boat": ("By Artist/Monet", "By Century/1800s", "By Movement/Impressionism"),
    "Dune": ("By Century/1900s", "By Movement/Cubism"),
    "Elm": ("By Artist/Monet",),
    # Twice in one folder, by names that differ.
    "Fog": ("By Movement/Impressionism",),
}


@pytest.fixture
def wall(art_root: Path, client_factory: ClientFactory) -> Iterator[TestClient]:
    """The same art sorted by artist, by century, and by movement."""
    for old in list((art_root / "Albums").rglob("*.*")):
        old.unlink()
    for index, (name, folders) in enumerate(PICTURES.items()):
        first, *others = (f"{folder}/{name}.png" for folder in folders)
        make_image(art_root / first, (index * 20, 40, 60))
        copy_to(art_root, first, *others)
    copy_to(
        art_root,
        "By Movement/Impressionism/Fog.png",
        "By Movement/Impressionism/Mist.png",
    )
    with client_factory() as client:
        yield client


def hung(client: TestClient, **params: Any) -> Sections:
    """Return every section of the wall with the titles that hang in it."""
    items = client.get("/api/art", params={"limit": 100, **params}).json()["items"]
    titles = iter([one["title"] for one in items])
    sections = client.get("/api/art/sections", params=params).json()["sections"]
    found = [
        (one["name"], [next(titles) for _ in range(one["count"])]) for one in sections
    ]
    assert list(titles) == []
    return found


def test_a_work_hangs_in_the_first_of_its_folders(wall: TestClient) -> None:
    assert hung(wall) == [
        ("By Artist/Monet", ["Boat", "Elm"]),
        ("By Century/1900s", ["Dune"]),
        ("By Movement/Impressionism", ["Fog"]),
    ]


@pytest.mark.parametrize(
    ("folders", "expected"),
    [
        (["By Movement"], [("By Movement", ["Dune", "Boat", "Fog"])]),
        (
            ["By Movement/Impressionism", "By Century"],
            [
                ("By Century", ["Boat", "Dune"]),
                ("By Movement/Impressionism", ["Fog"]),
            ],
        ),
        (
            ["By Century", "By Century/1800s"],
            [("By Century", ["Dune"]), ("By Century/1800s", ["Boat"])],
        ),
    ],
)
def test_with_a_folder_filter_it_hangs_inside_the_chosen_folders(
    wall: TestClient, folders: list[str], expected: Sections
) -> None:
    """In the first of its places there, in the order of those places."""
    assert hung(wall, folder=folders) == expected


def save_search(client: TestClient, name: str, **predicate: Any) -> None:
    saved = client.post("/api/saved-searches", json={"name": name, **predicate})
    assert saved.status_code == 201, saved.text


@pytest.mark.parametrize("group", ["folder", "collection"])
def test_one_saved_search_hangs_in_its_folders(wall: TestClient, group: str) -> None:
    """The answer tells that the sections are folders, whatever was asked for."""
    save_search(wall, "Movements", folders=["By Movement/Cubism", "By Movement"])
    params = {"collection": "saved-search:Movements", "group": group}

    assert hung(wall, **params) == [
        ("By Movement", ["Boat", "Fog"]),
        ("By Movement/Cubism", ["Dune"]),
    ]
    assert wall.get("/api/art/sections", params=params).json()["group"] == "folder"
    narrowed = {**params, "folder": "By Century"}
    assert hung(wall, **narrowed) == [("By Century", ["Boat", "Dune"])]


def test_several_collections_hang_in_the_normal_places(wall: TestClient) -> None:
    save_search(wall, "Movements", folders=["By Movement"])
    save_search(wall, "Dunes", query="dune")

    several = ["saved-search:Movements", "saved-search:Dunes"]
    assert hung(wall, collection=several) == [
        ("By Artist/Monet", ["Boat"]),
        ("By Century/1900s", ["Dune"]),
        ("By Movement/Impressionism", ["Fog"]),
    ]
    assert hung(wall, collection=several, group="collection") == [
        ("Dunes", ["Dune"]),
        ("Movements", ["Boat", "Dune", "Fog"]),
    ]
    alone = {"collection": "saved-search:Dunes", "group": "collection"}
    assert hung(wall, **alone) == [("Dunes", ["Dune"])]


def test_other_groups_follow_the_chosen_folders_too(wall: TestClient) -> None:
    """In the order of the places there, with which position and random work agree."""
    params = {"folder": "By Movement", "group": "artist"}
    assert hung(wall, **params) == [("Artist unknown", ["Dune", "Boat", "Fog"])]


@pytest.mark.parametrize(
    "params",
    [
        {},
        {"folder": "By Movement"},
        {"collection": "saved-search:Movements", "group": "collection"},
    ],
)
def test_every_place_is_found_again(wall: TestClient, params: dict[str, str]) -> None:
    """By position, by random work, and by the batches after a work."""
    save_search(wall, "Movements", folders=["By Movement"])
    page = wall.get("/api/art", params={"limit": 100, **params}).json()
    ids = [one["id"] for one in page["items"]]
    assert page["total"] == page["works"] == len(ids) == len(set(ids))

    for place, artwork_id in enumerate(ids):
        answer = wall.get("/api/art/position", params={**params, "id": artwork_id})
        assert answer.json()["position"] == place
        batch = {**params, "limit": 1, "offset": place}
        [item] = wall.get("/api/art", params=batch).json()["items"]
        assert item["id"] == artwork_id
    for _ in range(10):
        chosen = wall.get("/api/art/random", params=params).json()
        assert chosen["artwork"]["id"] == ids[chosen["position"]]


def test_every_total_counts_a_work_once(wall: TestClient) -> None:
    """But each of its folders counts it, so those can add up to more."""
    options = wall.get("/api/art/options").json()

    assert {one["folder"]: one["count"] for one in options["folders"]} == {
        "By Artist": 2,
        "By Artist/Monet": 2,
        "By Century": 2,
        "By Century/1800s": 1,
        "By Century/1900s": 1,
        "By Movement": 3,
        "By Movement/Cubism": 1,
        "By Movement/Impressionism": 2,
    }
    for one in options["folders"]:
        found = wall.get("/api/art", params={"folder": one["folder"]}).json()
        assert found["total"] == one["count"]
    assert options["artists"] == [{"name": "Artist unknown", "count": 4}]
    assert sum(kind["count"] for kind in options["kinds"]) == 4
    folders = wall.get("/api/folders").json()["folders"]
    counts = {one["path"]: one["count"] for one in folders}
    assert counts["By Movement"] == 3


@pytest.mark.parametrize(
    ("words", "titles"),
    [
        ("mist", ["Fog"]),
        ("cubism", ["Dune"]),
        ("monet 1800s impressionism", ["Boat"]),
        ("impressionism", ["Boat", "Fog"]),
        ("cubism monet", []),
    ],
)
def test_search_finds_a_work_by_all_its_files(
    wall: TestClient, words: str, titles: list[str]
) -> None:
    """By their names and folders, also with each word in another copy."""
    items = wall.get("/api/art", params={"q": words}).json()["items"]
    assert [one["title"] for one in items] == titles


def test_a_missing_copy_is_in_no_filter_count_or_search(
    wall: TestClient, art_root: Path
) -> None:
    (art_root / "By Movement/Cubism/Dune.png").unlink()
    rescan(wall)

    options = wall.get("/api/art/options").json()
    assert "By Movement/Cubism" not in {one["folder"] for one in options["folders"]}
    for params in ({"folder": "By Movement/Cubism"}, {"q": "cubism"}):
        assert wall.get("/api/art", params=params).json()["total"] == 0


def test_the_wall_follows_its_first_folder(wall: TestClient, art_root: Path) -> None:
    """A drive that is away moves works to their next folder, and restores the wall
    when it returns. A copy in an earlier folder moves the work there."""
    before = hung(wall)
    away = art_root.with_name("away")
    (art_root / "By Artist").rename(away)
    rescan(wall)
    assert hung(wall) == [
        ("By Century/1800s", ["Boat"]),
        ("By Century/1900s", ["Dune"]),
        ("By Movement/Impressionism", ["Fog"]),
    ]

    away.rename(art_root / "By Artist")
    rescan(wall)
    assert hung(wall) == before

    copy_to(art_root, "By Century/1900s/Dune.png", "A/Dune.png")
    rescan(wall)
    assert hung(wall)[0] == ("A", ["Dune"])
