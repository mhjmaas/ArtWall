"""Filters and groups for two entries that show the same name, and the addresses that
keep them apart."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from support.artist_names import call_artist
from support.edit_requests import BLUE_RAY, SUNSET, detail, save
from support.language_requests import speak
from support.list_requests import add, id_of, remove, rename, saved_search, search

DAWN = "Albums/Dawn.jpg"


@pytest.fixture
def client(client: TestClient) -> TestClient:
    """A user's own tag, style, collection, and artist, each beside one that has the same
    name in Dutch. The first work has the user's, and the others have the other one."""
    add(client, "tags", "haven")
    add(client, "styles", "Barok")
    add(client, "collections", "Boats")
    speak(client, "nl")
    rename(client, "collections", "Boats", "Boten")
    speak(client, "en")
    add(client, "collections", "Boten")
    save(
        client,
        {
            "tags": ["haven"],
            "style": "Barok",
            "collections": ["Boten"],
            "artist": "Jan Brueghel II",
        },
    )
    others = {
        "tags": ["harbour"],
        "style": "Baroque",
        "collections": ["Boats"],
        "artist": "Jan Brueghel the Elder",
    }
    for path in (BLUE_RAY, DAWN):
        save(client, others, path)
    speak(client, "nl")
    for artist in ("Jan Brueghel II", "Jan Brueghel the Elder"):
        call_artist(client, artist, nl="Jan Brueghel")
    return client


def options(client: TestClient, kind: str) -> list[dict[str, Any]]:
    """Return the options of a kind that two entries share the name of."""
    names = {
        "tags": "haven",
        "styles": "Barok",
        "collections": "Boten",
        "artists": "Jan Brueghel",
    }
    found: list[dict[str, Any]] = client.get("/api/art/options").json()[kind]
    return [one for one in found if one["name"] == names[kind]]


def paths(client: TestClient, **filters: str) -> set[str]:
    items = client.get("/api/art", params=filters).json()["items"]
    return {one["relative_path"] for one in items}


def sections(client: TestClient, **params: object) -> dict[str, Any]:
    response = client.get("/api/art/sections", params=params)
    assert response.status_code == 200, response.text
    found: dict[str, Any] = response.json()
    return found


KINDS = pytest.mark.parametrize("kind", ["tags", "styles", "collections", "artists"])
OWN, OTHERS = {SUNSET}, {BLUE_RAY, DAWN}


@KINDS
def test_each_of_two_filters_by_itself(client: TestClient, kind: str) -> None:
    both = options(client, kind)
    values = [one["value"] for one in both]
    assert len(set(values)) == 2
    found = [paths(client, **{kind[:-1]: value}) for value in values]
    assert sorted(found, key=len) == [OWN, OTHERS]
    assert [one["count"] for one in both] == [len(one) for one in found]


@KINDS
def test_an_address_stays_with_its_entry_through_every_switch(
    client: TestClient, kind: str
) -> None:
    """Under the name that it has in each language."""
    parameter = kind[:-1]
    for value in [one["value"] for one in options(client, kind)]:
        found = paths(client, **{parameter: value})
        now = value
        for language in ("en", "nl"):
            speak(client, language)
            assert paths(client, **{parameter: now}) == found
            renamed = sections(client, **{parameter: now})["renamed"]
            now = renamed.get(parameter, {}).get(now, now)
            assert paths(client, **{parameter: now}) == found
            assert sections(client, **{parameter: now})["renamed"] == {}
        assert now == value


@KINDS
def test_a_saved_search_keeps_the_one_that_it_was_made_with(
    client: TestClient, kind: str
) -> None:
    """Also when it is saved again with the other one."""
    for index, value in enumerate(one["value"] for one in options(client, kind)):
        search(client, f"Search {index}", **{kind: [value]})
    first, second = (saved_search(client, f"Search {index}") for index in range(2))
    assert [first[kind], second[kind]] == [
        [one["value"]] for one in options(client, kind)
    ]
    found = [paths(client, collection=f"saved-search:Search {n}") for n in range(2)]
    assert sorted(found, key=len) == [OWN, OTHERS]

    for one, other in ((first, second), (second, first)):
        changed = {**one, kind: other[kind]}
        address = f"/api/saved-searches/{one['name']}"
        client.put(address, json=changed).raise_for_status()

    now = [paths(client, collection=f"saved-search:Search {n}") for n in range(2)]
    assert now == found[::-1]


@KINDS
def test_a_work_tells_what_filters_by_what_it_has(
    client: TestClient, kind: str
) -> None:
    for path, others in ((SUNSET, OWN), (DAWN, OTHERS)):
        work = detail(client, path)
        [one] = {name for name in options_named(kind, work)}
        default = f"sidecar:{one}" if kind == "collections" else one
        value = work["filter_values"].get(kind[:-1], {}).get(one, default)
        assert paths(client, **{kind[:-1]: value}) == others


def test_the_name_on_a_work_with_both_is_the_older_one(client: TestClient) -> None:
    speak(client, "en")
    save(client, {"tags": ["harbour", "haven"]})
    speak(client, "nl")
    work = detail(client)
    assert work["tags"] == ["haven"]
    [older, _] = options(client, "tags")
    assert work["filter_values"]["tag"] == {"haven": older["value"]}


def options_named(kind: str, work: dict[str, Any]) -> list[str]:
    """Return the names of a kind that a work has."""
    return [work[kind[:-1]]] if kind in ("styles", "artists") else work[kind]


def test_the_wall_tells_the_names_behind_the_values(client: TestClient) -> None:
    marked = options(client, "tags")[0]["value"]
    assert sections(client, tag="winter")["called"] == {}
    assert sections(client, tag=marked)["called"] == {"tag": {marked: "haven"}}


@pytest.fixture
def numbered(client: TestClient) -> Iterator[TestClient]:
    """A user's tag that is called as the address of another tag would be."""
    own = f"haven~{id_of(client, 'tags', 'haven')}"
    add(client, "tags", own)
    save(client, {"tags": [own]}, DAWN)
    yield client


def test_a_name_that_ends_in_a_number_is_a_name_first(numbered: TestClient) -> None:
    client = numbered
    found = client.get("/api/art/options").json()["tags"]
    alike = [one for one in found if one["name"].startswith("haven")]
    assert len(alike) == 3
    reached = [paths(client, tag=one["value"]) for one in alike]
    assert sorted(map(sorted, reached)) == [[DAWN], [BLUE_RAY], [SUNSET]]
    [name] = [one["name"] for one in alike if one["name"] != "haven"]
    assert paths(client, tag=name) == {DAWN}
    assert sections(client, tag=name)["called"] == {"tag": {name: name}}
    search(client, "Numbered", tags=[name])
    assert saved_search(client, "Numbered")["tags"] == [name]


def test_the_name_counts_when_the_entry_is_gone(client: TestClient) -> None:
    marked, other = options(client, "tags")
    left = paths(client, tag=other["value"])
    entry_id = int(marked["value"].rpartition("~")[2])
    client.delete("/api/lists/tags", params={"id": entry_id}).raise_for_status()

    assert paths(client, tag=marked["value"]) == left
    now = sections(client, tag=marked["value"])
    assert now["renamed"] == {"tag": {marked["value"]: "haven"}}


@pytest.mark.parametrize("value", ["harbour~", "~5", "haven~999999", "x~" + "9" * 40])
def test_what_is_no_name_with_an_id_finds_nothing_else(
    client: TestClient, value: str
) -> None:
    """An unknown ID leaves the name, and other marks are a part of it."""
    expected = paths(client, tag="haven") if value == "haven~999999" else set()
    assert paths(client, tag=value) == expected


def test_an_id_of_another_kind_is_gone(client: TestClient) -> None:
    style = client.get("/api/lists").json()["styles"][0]["id"]
    assert paths(client, tag=f"haven~{style}") == paths(client, tag="haven")
    assert paths(client, tag=f"nothing~{style}") == set()


def test_two_with_one_name_tell_it_in_another_language(client: TestClient) -> None:
    """In the drawer and above the group. The user's own has no other name."""
    told = {one["count"]: one["other_name"] for one in options(client, "tags")}
    harbour = {"name": "harbour", "language": "en"}
    assert told == {2: harbour, 1: None}
    groups = sections(client, group="tag")["sections"]
    both = [one for one in groups if one["name"] == "haven"]
    assert {one["count"]: one["other_name"] for one in both} == told


def test_nothing_tells_two_apart_that_are_called_the_same_everywhere(
    client: TestClient,
) -> None:
    """Such as two artists called Jan Brueghel: then only the number differs."""
    for artist in ("Jan Steen", "Jan Havicksz. Steen"):
        save(client, {"artist": artist}, SUNSET if artist == "Jan Steen" else DAWN)
        call_artist(client, artist, en="Jan Steen", nl="Jan Steen")
    found = client.get("/api/art/options").json()["artists"]
    both = [one for one in found if one["name"] == "Jan Steen"]
    assert [one["other_name"] for one in both] == [None, None]
    assert len({one["value"] for one in both}) == 2


def test_who_has_no_two_entries_of_one_name_gets_nothing_of_it(
    client: TestClient,
) -> None:
    remove(client, "tags", "haven")
    found = client.get("/api/art/options").json()["tags"]
    assert {(one["value"], one["other_name"]) for one in found} == {
        (one["name"], None) for one in found
    }
