"""External API tests for the artist, year, and tag filters, and for matching words."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from support.client import ClientFactory
from support.files import make_image

ARTWORKS: dict[str, dict[str, Any]] = {
    "Cliffs": {
        "title": "The Cliffs at Étretat",
        "artist": "Claude Monet",
        "year": 1885,
        "tags": ["Sea", "cliffs"],
        "collections": ["Coast"],
    },
    "Garden": {
        "title": "Garden",
        "artist": " claude  MONET ",
        "year": 1872,
        "tags": ["garden"],
    },
    "Boats": {
        "title": "Boats",
        "artist": "Vincent van Gogh",
        "year": 1888,
        "tags": ["  sea ", "Sea", "boats"],
        "collections": ["Coast"],
    },
    "Bedroom": {"title": "Bedroom", "artist": "Vincent van Gogh", "year": 1889},
    "Night": {"title": "Night", "artist": "Claude Monet", "tags": ["sea"]},
    "Found": {"title": "Found on the beach"},
}


@pytest.fixture
def gallery(tmp_path: Path, client_factory: ClientFactory) -> Any:
    """Serve a small catalog where every artwork has another description."""
    root = tmp_path / "art"
    for path in (root / "Albums").rglob("*.*"):
        path.unlink()
    for index, (name, fields) in enumerate(ARTWORKS.items()):
        make_image(root / "Works" / f"{name}.png", (index, 2, 3))
        sidecar = root / "Works" / f"{name}.json"
        sidecar.write_text(json.dumps(fields), encoding="utf-8")
    with client_factory() as client:
        yield client


def found(client: TestClient, **params: object) -> set[str]:
    """Return the file names that match, without their extension."""
    page = client.get("/api/art", params=params).json()
    names = {item["filename"].removesuffix(".png") for item in page["items"]}
    assert page["total"] == len(names)
    return names


def named_counts(client: TestClient, kind: str) -> dict[str | None, int]:
    """Return the options of a kind with their counts, in the order they came."""
    options = client.get("/api/art/options").json()[kind]
    return {option["name"]: option["count"] for option in options}


def test_artists_differ_by_more_than_case_and_spaces(gallery: TestClient) -> None:
    """One artist has one option, in the spelling that most artworks use."""
    assert named_counts(gallery, "artists") == {
        "Claude Monet": 3,
        "Vincent van Gogh": 2,
        None: 1,
    }
    monet = {"Cliffs", "Garden", "Night"}
    for spelling in ("Claude Monet", "CLAUDE monet", "  claude   monet"):
        assert found(gallery, artist=spelling) == monet
    assert found(gallery, artist="~none") == {"Found"}
    assert found(gallery, artist=["~none", "Claude Monet"]) == monet | {"Found"}
    assert found(gallery, artist="Monet") == set()
    assert len(found(gallery, artist="")) == len(ARTWORKS)


def test_tags_differ_by_more_than_case_and_spaces(gallery: TestClient) -> None:
    """A tag counts once for an artwork, however often its sidecar repeats it, by
    the first of its spellings there."""
    assert named_counts(gallery, "tags") == {
        "boats": 1,
        "cliffs": 1,
        "garden": 1,
        "sea": 3,
    }
    assert found(gallery, tag="SEA ") == {"Cliffs", "Boats", "Night"}
    assert found(gallery, tag=["garden", "boats"]) == {"Garden", "Boats"}
    assert found(gallery, tag="se") == set()


def test_years_are_grouped_into_periods(client: TestClient, art_root: Path) -> None:
    """Early periods are long, and only those with artworks are options."""
    years = {
        -50: "before-1600",
        1599: "before-1600",
        1600: "1600-1699",
        1699: "1600-1699",
        1700: "1700-1799",
        1799: "1700-1799",
        1800: "1800-1849",
        1849: "1800-1849",
        1850: "1850-1859",
        1889: "1880-1889",
        1890: "1890-1899",
        1949: "1940-1949",
        1950: "from-1950",
        2024: "from-1950",
        0: "no-year",
    }
    for index, year in enumerate(years):
        make_image(art_root / "Years" / f"{index}.png", (index, 8, 8))
        (art_root / "Years" / f"{index}.json").write_text(json.dumps({"year": year}))
    assert client.post("/api/rescan").status_code == 200

    # The three artworks of the fixture have no year.
    assert list(named_counts(client, "years").items()) == [
        ("before-1600", 2),
        ("1600-1699", 2),
        ("1700-1799", 2),
        ("1800-1849", 2),
        ("1850-1859", 1),
        ("1880-1889", 1),
        ("1890-1899", 1),
        ("1940-1949", 1),
        ("from-1950", 2),
        ("no-year", 4),
    ]
    for index, period in enumerate(years.values()):
        assert str(index) in found(client, year=period)
    assert len(found(client, year=["1850-1859", "1600-1699"])) == 3
    assert found(client, year="1620s") == set()


def test_each_kind_of_filter_narrows_the_others(gallery: TestClient) -> None:
    """Values of one kind are alternatives, and every kind has to match."""
    assert found(gallery, artist="Claude Monet", tag="sea") == {"Cliffs", "Night"}
    assert found(gallery, artist="Claude Monet", tag="sea", year="1880-1889") == {
        "Cliffs"
    }
    assert found(
        gallery,
        artist=["Claude Monet", "Vincent van Gogh"],
        year=["1880-1889", "no-year"],
        tag=["sea", "garden"],
        collection="sidecar:Coast",
        folder="Works",
        q="cliff",
    ) == {"Cliffs"}
    artwork = gallery.get("/api/art", params={"q": "bedroom"}).json()["items"][0]
    place = gallery.get(
        "/api/art/position", params={"id": artwork["id"], "artist": "Claude Monet"}
    ).json()
    assert place["position"] is None
    assert found(gallery, year="no-year", favorite="true") == set()


def test_words_match_without_case_or_accents(gallery: TestClient) -> None:
    """Parts of words match in titles, artists, and paths, however they are typed."""
    for words in (
        "etretat",
        "ÉTRETAT",
        "E\u0301tretat",
        "tret monet",
        "étretat works/",
    ):
        assert found(gallery, q=words) == {"Cliffs"}
    assert found(gallery, q="gogh") == {"Boats", "Bedroom"}
    # The end of a title and the start of the artist's name are not one word.
    assert found(gallery, q="bedroomvincent") == set()


def test_title_words_only_look_at_titles(gallery: TestClient) -> None:
    """Titles are found within the other filters, with how many there are."""
    assert found(gallery, title="etretat") == {"Cliffs"}
    assert found(gallery, title="monet") == set()
    assert found(gallery, title="the", tag="sea") == {"Cliffs"}
    page = gallery.get("/api/art", params={"title": "ED", "limit": 1}).json()
    assert (len(page["items"]), page["total"]) == (1, 1)


def test_saved_searches_keep_the_new_filters(gallery: TestClient) -> None:
    """A saved search stores every kind and finds what those filters find."""
    predicate = {
        "name": "Coast of the eighties",
        "query": "",
        "folders": [],
        "collections": [],
        "artists": ["claude monet", "Vincent van Gogh"],
        "years": ["1880-1889"],
        "tags": ["Sea"],
        "styles": [],
        "kinds": [],
        "statuses": [],
    }
    created = gallery.post("/api/saved-searches", json=predicate)
    assert created.status_code == 201
    # Names are spelled as their entries are.
    kept = {
        **predicate,
        "artists": ["Claude Monet", "Vincent van Gogh"],
        "tags": ["sea"],
    }
    assert gallery.get("/api/saved-searches").json() == {"items": [kept]}
    saved = "saved-search:Coast of the eighties"
    assert found(gallery, collection=saved) == {"Cliffs", "Boats"}
    assert found(gallery, collection=saved, artist="Claude Monet") == {"Cliffs"}
    [option] = [
        option
        for option in gallery.get("/api/art/options").json()["collections"]
        if option["source"] == "saved-search"
    ]
    assert option["count"] == 2

    gallery.put(
        "/api/saved-searches/Coast of the eighties",
        json={**predicate, "artists": ["~none"], "years": [], "tags": []},
    )
    assert found(gallery, collection=saved) == {"Found"}
    gallery.post("/api/saved-searches", json={"name": "Words", "query": "ETRETAT"})
    assert found(gallery, collection="saved-search:Words") == {"Cliffs"}
