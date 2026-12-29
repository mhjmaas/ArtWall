"""The settings of metadata sources: storing them, and keeping their keys."""

from __future__ import annotations

import json
import stat
from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.core.codes import ToldCode, told
from artwall.core.config import Settings
from support.client import ClientFactory, rescan
from support.fake_source import Museum, open_museum
from support.told_codes import refused_fields

SECRET = "s3cret-key-of-the-user"


def sources(client: TestClient) -> list[dict[str, Any]]:
    """Return the sources as the API lists them."""
    response = client.get("/api/sources")
    assert response.status_code == 200
    return response.json()["sources"]


def add(client: TestClient, settings: dict[str, Any]) -> dict[str, Any]:
    """Add a source."""
    response = client.post("/api/sources", json=settings)
    assert response.status_code == 201, response.text
    return response.json()


def test_a_new_library_starts_with_three_museums(client: TestClient) -> None:
    """Between Wikidata and WikiArt. They need no key, and all are on."""
    _, chicago, met, cleveland, *_ = sources(client)
    assert chicago["name"] == "Art Institute of Chicago"
    assert chicago["fields"]["artist"] == "artist_title"
    assert met["name"] == "The Met"
    assert met["details_address"].endswith("/objects/{id}")
    assert cleveland["name"] == "Cleveland Museum of Art"
    museums = (chicago, met, cleveland)
    assert all(one["enabled"] and not one["has_key"] for one in museums)


def test_a_source_tells_the_languages_that_it_has_titles_in(
    client: TestClient, museum: Museum
) -> None:
    """Null for one that has any, and for one of which Artwall does not know it. A
    museum is known by its address too, whatever the user calls it."""
    cleveland = "https://openaccess-api.clevelandart.org/api/artworks/?q={query}"
    add(client, museum.settings(name="Museum"))
    add(client, museum.settings(name="Ohio", search_address=cleveland))
    assert {one["name"]: one["languages"] for one in sources(client)} == {
        "Wikidata": None,
        "Art Institute of Chicago": ["en"],
        "The Met": ["en"],
        "Cleveland Museum of Art": ["en"],
        "Rijksmuseum": ["en", "nl"],
        "WikiArt": ["en"],
        "Wikipedia": ["en"],
        "Museum": None,
        "Ohio": ["en"],
    }


def test_sources_can_be_added_changed_switched_and_removed(
    client_factory: ClientFactory, museum: Museum
) -> None:
    """All of it outlives a restart, and removed ones do not come back."""
    with client_factory() as client:
        wikidata, chicago, met, cleveland, rijks, wikiart, wikipedia = sources(client)
        added = add(client, museum.settings(name="  My   museum "))
        assert added["name"] == "My museum"
        assert added["enabled"] is True
        names = [one["name"] for one in sources(client)]
        assert names == [
            "Wikidata",
            chicago["name"],
            met["name"],
            cleveland["name"],
            "Rijksmuseum",
            "WikiArt",
            "Wikipedia",
            "My museum",
        ]

        address = f"/api/sources/{chicago['id']}"
        changed = client.put(address, json=museum.settings(name="Chicago")).json()
        assert changed["id"] == chicago["id"]
        switched = client.put(f"{address}/enabled", json={"enabled": False}).json()
        assert switched == {**changed, "enabled": False}
        # Saving the settings does not turn it on again.
        saved = client.put(address, json=museum.settings(name="Chicago")).json()
        assert saved["enabled"] is False
        assert client.delete(f"/api/sources/{met['id']}").status_code == 204
        after = sources(client)
        assert [one["name"] for one in after] == [
            "Wikidata",
            "Chicago",
            cleveland["name"],
            "Rijksmuseum",
            "WikiArt",
            "Wikipedia",
            "My museum",
        ]
    with client_factory() as client:
        assert sources(client) == after
        for one in after[1:]:
            client.delete(f"/api/sources/{one['id']}")
    with client_factory() as client:
        assert sources(client) == [wikidata, rijks, wikiart, wikipedia]
        gone = client.put(f"/api/sources/{met['id']}", json=museum.settings())
        assert gone.status_code == 404
        assert client.delete(f"/api/sources/{met['id']}").status_code == 404


@pytest.mark.parametrize(
    ("field", "value", "problem"),
    [
        ("name", " ", told("name-missing")),
        ("name", "the  met", told("source-name-taken")),
        ("search_address", "", told("search-address-missing")),
        (
            "search_address",
            "https://museum.example/search",
            told("place-missing", place="{query}"),
        ),
        (
            "search_address",
            "ftp://museum.example/{query}",
            told("address-not-complete"),
        ),
        ("search_address", "file:///etc/passwd?{query}", told("address-not-complete")),
        ("search_address", "museum.example/{query}", told("address-not-complete")),
        ("search_address", "https://{query}.example/", told("server-not-in-address")),
        (
            "search_address",
            "https://me:pass@museum.example/{query}",
            told("address-has-password"),
        ),
        (
            "search_address",
            "https://museum.example/{query}/{page}",
            told("place-unknown", place="{query}"),
        ),
        (
            "search_address",
            "https://museum.example:port/{query}",
            told("address-not-complete"),
        ),
        (
            "search_address",
            "https://museum.example:99999/{query}",
            told("address-not-complete"),
        ),
        ("search_address", "https://xn--a/{query}", told("address-not-complete")),
        (
            "details_address",
            "https://museum.example/works",
            told("place-missing", place="{id}"),
        ),
        ("results_path", "data..items", told("results-path-not-accepted")),
        ("title", "", told("title-field-missing")),
        ("title", "{title", told("field-not-accepted")),
        ("key", "two words", told("key-not-accepted")),
        ("key", "k\u00e9y", told("key-not-accepted")),
    ],
)
def test_settings_are_checked(
    client: TestClient, museum: Museum, field: str, value: str, problem: ToldCode
) -> None:
    """Each problem belongs to a field, and nothing is stored or asked."""
    settings = museum.settings()
    if field == "title":
        settings["fields"]["title"] = value
    else:
        settings[field] = value
    before = sources(client)
    response = client.post("/api/sources", json=settings)
    assert refused_fields(response) == {field: problem}
    assert sources(client) == before
    assert museum.requests == []


def test_key_is_stored_for_the_server_alone(
    client: TestClient, museum: Museum, settings: Settings
) -> None:
    """No answer has it, and only this user of the computer can read its file."""
    added = add(client, museum.settings(key=f" {SECRET} "))
    assert added["has_key"] is True
    source = f"/api/sources/{added['id']}"
    answers = [
        client.get("/api/sources").text,
        json.dumps(added),
        client.put(source, json=museum.settings()).text,
        client.put(f"{source}/enabled", json={"enabled": False}).text,
        # Also when something about the input is wrong.
        client.put(source, json=museum.settings(key=SECRET, name="")).text,
        client.put(source, json={"key": SECRET}).text,
        client.put(source, json=[SECRET]).text,
        client.post("/api/sources/test", json={"key": SECRET}).text,
    ]
    assert not any(SECRET in answer for answer in answers)

    holders = [
        path
        for path in settings.data_dir.rglob("*")
        if path.is_file() and SECRET.encode() in path.read_bytes()
    ]
    assert [path.name for path in holders] == ["sources.json"]
    assert stat.S_IMODE(holders[0].stat().st_mode) == 0o600


def test_key_stays_until_it_is_replaced_or_removed(
    client: TestClient, museum: Museum
) -> None:
    """Leaving it out keeps it, and null removes it."""
    added = add(client, museum.settings(key=SECRET))
    source = f"/api/sources/{added['id']}"

    def sent_key() -> str | None:
        test = museum.settings(id=added["id"], words="bed")
        del test["name"]
        assert client.post("/api/sources/test", json=test).status_code == 200
        key: str | None = museum.requests[-1]["headers"].get("x-api-key")
        return key

    assert client.put(source, json=museum.settings()).json()["has_key"] is True
    assert sent_key() == SECRET
    client.put(source, json=museum.settings(key="another-key"))
    assert sent_key() == "another-key"
    removed = client.put(source, json=museum.settings(key=None)).json()
    assert removed["has_key"] is False
    assert sent_key() is None


@pytest.mark.parametrize("setting", ["search_address", "details_address"])
def test_key_does_not_follow_to_another_server(
    client: TestClient, museum: Museum, setting: str
) -> None:
    """The user has to enter it again, for a test as well as to save it."""
    added = add(client, museum.settings(key=SECRET))
    with open_museum() as other:
        place = "{query}" if setting == "search_address" else "{id}"
        moved = museum.settings(**{setting: f"{other.base}/search?q={place}"})
        source = f"/api/sources/{added['id']}"
        refused = refused_fields(client.put(source, json=moved))
        assert refused == {"key": told("key-for-other-server")}
        test = {**moved, "id": added["id"], "words": "bed"}
        del test["name"]
        refused = refused_fields(client.post("/api/sources/test", json=test))
        assert refused == {"key": told("key-for-other-server")}
        assert other.requests == []

        saved = client.put(source, json={**moved, "key": "for-the-other"})
        assert saved.status_code == 200


def test_damaged_file_is_left_alone(
    client_factory: ClientFactory, settings: Settings, museum: Museum
) -> None:
    """It may have keys, so Artwall says so and does not write over it."""
    settings.data_dir.mkdir(parents=True)
    file = settings.data_dir / "sources.json"
    file.write_text('[{"key": "' + SECRET, encoding="utf-8")
    with client_factory() as client:
        for response in (
            client.get("/api/sources"),
            client.post("/api/sources", json=museum.settings()),
        ):
            assert response.status_code == 500
            assert response.json()["detail"] == told(
                "sources-unreadable", file="sources.json"
            )
            assert SECRET not in response.text
        assert client.get("/api/art").status_code == 200
    assert SECRET in file.read_text(encoding="utf-8")


def test_no_source_is_asked_before_the_user_does(
    client: TestClient, museum: Museum
) -> None:
    """Neither storing a source nor scanning and browsing contacts one."""
    add(client, museum.settings())
    page = rescan(client)
    client.get(f"/api/art/{page['items'][0]['id']}")
    sources(client)
    assert museum.requests == []


@pytest.mark.parametrize("address", ["/sources", "/sources/wikidata"])
def test_every_level_has_an_address(client: TestClient, address: str) -> None:
    """A reload on the sources, or on one of them, gets the app."""
    response = client.get(address)
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
