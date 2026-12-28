"""Wikidata, the built-in source: always there, and searched in three requests."""

from __future__ import annotations

import asyncio
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.app import create_app
from artwall.core.codes import told
from artwall.core.config import Settings
from artwall.lookup.asking.courtesy import Courtesy
from artwall.lookup.asking.pace import Priority
from artwall.lookup.search import search as search_source
from artwall.lookup.sources.source import WIKIDATA, WikidataSites
from support.client import ClientFactory, wait_for_initial_scan
from support.fake_wikidata import (
    HUMAN,
    PRINT,
    Wikidata,
    item_id,
    open_wikidata,
    text_value,
    time_value,
    work,
)
from support.lookup_requests import listed


@pytest.fixture
def wikidata() -> Iterator[Wikidata]:
    """Run Wikidata and Commons on this computer."""
    with open_wikidata() as wikidata:
        yield wikidata


@pytest.fixture
def asking(settings: Settings, wikidata: Wikidata) -> Iterator[TestClient]:
    """Run Artwall with the Wikidata on this computer."""
    at_fake = replace(
        settings, wikidata_address=wikidata.base, commons_address=wikidata.base
    )
    with TestClient(create_app(at_fake)) as test_client:
        wait_for_initial_scan(test_client)
        yield test_client


def search(client: TestClient, words: str) -> list[dict[str, Any]]:
    """Search Wikidata, and return its results."""
    response = client.post("/api/sources/wikidata/search", json={"words": words})
    assert response.status_code == 200, response.text
    results: list[dict[str, Any]] = response.json()["results"]
    return results


def sources(client: TestClient) -> list[dict[str, Any]]:
    """Return the sources as the API lists them."""
    response = client.get("/api/sources")
    assert response.status_code == 200
    return response.json()["sources"]


def test_wikidata_is_first_built_in_and_cannot_be_removed(
    client: TestClient,
) -> None:
    """It has no address or mapping to fill in, and stays when the others go."""
    wikidata, *others = sources(client)
    assert wikidata["id"] == "wikidata"
    assert wikidata["name"] == "Wikidata"
    assert wikidata["built_in"] is True
    assert wikidata["enabled"] is True
    built_in = ["rijksmuseum", "wikiart", "wikipedia"]
    assert [one["id"] for one in others if one["built_in"]] == built_in

    response = client.delete("/api/sources/wikidata")
    assert response.status_code == 409
    assert response.json()["detail"] == told("source-built-in", source="Wikidata")
    for one in others[:3]:
        assert client.delete(f"/api/sources/{one['id']}").status_code == 204
    assert list(listed(client)) == ["wikidata", *built_in]


def test_a_search_finds_works_with_their_details(
    asking: TestClient, wikidata: Wikidata
) -> None:
    """Title, artist, year, style, tags, picture and link, in three requests."""
    [found] = search(asking, "the bedroom van gogh")
    assert found["title"] == "The Bedroom"
    assert found["artist"] == "Vincent van Gogh"
    assert found["year"] == 1888
    assert found["style"] == "Post-Impressionism"
    assert found["description"] is None
    # From the genre and what it depicts, each tag once.
    assert found["tags"] == ["interior view", "bed"]
    assert found["link"] == f"{wikidata.base}/wiki/Q1"
    assert found["picture_url"] == f"/api/lookup/pictures/{found['reference']}"
    assert wikidata.actions == ["query", "wbgetentities", "wbgetentities"]


def test_titles_are_found_in_every_language_and_shown_in_english(
    asking: TestClient,
) -> None:
    """A title only in German is found and shown so. One in English is shown so."""
    [cow] = search(asking, "gelbe kuh franz marc")
    assert (cow["title"], cow["artist"], cow["year"]) == (
        "Die gelbe Kuh",
        "Franz Marc",
        1911,
    )
    [bedroom] = search(asking, "chambre à coucher")
    assert bedroom["title"] == "The Bedroom"


def test_only_works_of_art_are_found_and_the_kinds_are_asked_for(
    asking: TestClient, wikidata: Wikidata
) -> None:
    """Prints too, but not a person who has the same words."""
    wikidata.items["Q10"] = work({"en": "Gelbe Kuh print"}, kind=PRINT)
    wikidata.items["Q11"] = work({"en": "Gelbe Kuh the person"}, kind=HUMAN)
    titles = {one["title"] for one in search(asking, "gelbe kuh")}
    assert titles == {"Die gelbe Kuh", "Gelbe Kuh print"}
    words = wikidata.requests[0]["query"]["srsearch"][0]
    for kind in ("Q3305213", "Q11060274", "Q18761202", "Q93184", "Q838948"):
        assert f"P31={kind}" in words


def test_requests_hold_only_the_search_words(
    asking: TestClient, wikidata: Wikidata
) -> None:
    """No path of a file and no picture: the words, the kinds, and the IDs found."""
    search(asking, 'the "bedroom')
    asked = wikidata.requests[0]["query"]
    assert asked["srsearch"][0].startswith("the  bedroom haswbstatement:P31=")
    assert asked["srlimit"] == ["5"]
    details, names = (one["query"] for one in wikidata.requests[1:])
    assert details["ids"] == ["Q1"]
    assert names["ids"] == ["Q5582|Q166713|Q1047337|Q42177"]
    assert names["props"] == ["labels|sitelinks"]


def test_missing_values_stay_empty(asking: TestClient, wikidata: Wikidata) -> None:
    """Without statements nothing is asked for names, and a vague date is no year."""
    wikidata.items["Q20"] = work(
        {"ja": "富嶽三十六景"},
        description="woodblock print series",
        P571=[time_value("+1830-00-00T00:00:00Z", 8)],
        P170=[{"mainsnak": {"snaktype": "somevalue"}}],
    )
    [found] = search(asking, "woodblock print series")
    assert found == {
        **found,
        "title": "富嶽三十六景",
        "artist": None,
        "year": None,
        "style": None,
        "tags": [],
        "picture_url": None,
    }
    assert wikidata.actions == ["query", "wbgetentities"]


def test_several_results_take_three_requests_and_five_at_most(
    asking: TestClient, wikidata: Wikidata
) -> None:
    """In Wikidata's order, each with its own names, and nothing found asks once."""
    for number in range(7):
        wikidata.items[f"Q{100 + number}"] = work(
            {"en": f"La Rochelle {number}"},
            P170=[item_id("Q5582" if number % 2 else "Q44054")],
            P18=[text_value(f"La Rochelle {number}.jpg")],
        )
    found = search(asking, "la rochelle")
    assert [one["title"] for one in found] == [f"La Rochelle {n}" for n in range(5)]
    assert [one["artist"] for one in found[:2]] == ["Franz Marc", "Vincent van Gogh"]
    assert wikidata.actions == ["query", "wbgetentities", "wbgetentities"]

    assert search(asking, "nothing like it") == []
    assert len(wikidata.requests) == 4


def test_pictures_come_from_commons_as_small_copies(
    asking: TestClient, wikidata: Wikidata
) -> None:
    """At most 843 pixels wide, asked by an Artwall that says who it is."""
    [found] = search(asking, "the bedroom")
    response = asking.get(found["picture_url"])
    assert response.status_code == 200
    assert response.headers["content-type"] == "image/webp"
    asked = wikidata.requests[-1]
    assert asked["path"] == (
        "/wiki/Special:FilePath/"
        "Vincent van Gogh - De slaapkamer - Google Art Project.jpg"
    )
    assert int(asked["query"]["width"][0]) <= 843
    assert asked["headers"]["user-agent"].startswith("Artwall/")
    assert asked["headers"]["user-agent"].endswith(
        "(https://github.com/mhjmaas/ArtWall)"
    )


def test_wikidata_is_tested_switched_and_paced_like_the_others(
    asking: TestClient, wikidata: Wikidata
) -> None:
    """Only its limits can be set. A switched off Wikidata is not searched."""
    response = asking.post(
        "/api/sources/test", json={"id": "wikidata", "words": "the bedroom"}
    )
    assert response.json() == {
        "problem": None,
        "message": told(
            "source-works",
            title="The Bedroom",
            facts=["Vincent van Gogh", "1888"],
            lacks=[],
        ),
        "first": response.json()["first"],
    }

    saved = asking.put(
        "/api/sources/wikidata", json={"per_minute": "100", "at_once": 2}
    )
    assert saved.status_code == 200, saved.text
    assert (saved.json()["per_minute"], saved.json()["at_once"]) == (100, 2)
    assert listed(asking)["wikidata"]["per_minute"] == 100
    assert listed(asking)["wikidata"]["name"] == "Wikidata"
    refused = asking.put(
        "/api/sources/wikidata",
        json={"per_minute": 60, "search_address": "https://elsewhere.example/{query}"},
    )
    assert refused.status_code == 422

    switched = asking.put("/api/sources/wikidata/enabled", json={"enabled": False})
    assert switched.json()["enabled"] is False
    response = asking.post("/api/sources/wikidata/search", json={"words": "bedroom"})
    assert response.status_code == 409


def test_wikidata_comes_first_in_sources_stored_before_it(
    client_factory: ClientFactory, settings: Settings
) -> None:
    """Sources kept without it get it, and what was set of it outlives a restart."""
    stored = settings.data_dir / "sources.json"
    stored.parent.mkdir(parents=True, exist_ok=True)
    stored.write_text("[]", encoding="utf-8")
    with client_factory() as client:
        assert list(listed(client)) == [
            "wikidata",
            "rijksmuseum",
            "wikiart",
            "wikipedia",
        ]
        client.put("/api/sources/wikidata/enabled", json={"enabled": False})
    with client_factory() as client:
        assert listed(client)["wikidata"]["enabled"] is False


def test_an_answer_with_an_error_is_told(
    asking: TestClient, wikidata: Wikidata
) -> None:
    wikidata.broken = True
    response = asking.post("/api/sources/wikidata/search", json={"words": "bedroom"})
    assert response.status_code == 502
    assert response.json()["detail"] == told(
        "source-answer-unexpected", source="Wikidata"
    )
    # Not kept, so that the next search asks again.
    wikidata.broken = False
    assert [one["title"] for one in search(asking, "bedroom")] == ["The Bedroom"]


def test_the_curator_searches_with_its_own_priority(
    tmp_path: Path, wikidata: Wikidata
) -> None:
    """The same search as by hand, for its tools."""
    courtesy = Courtesy(
        tmp_path, WikidataSites(wikidata.base, wikidata.base, wikidata.base)
    )
    found = asyncio.run(
        search_source(WIKIDATA, "the bedroom", courtesy, priority=Priority.CURATOR)
    )
    assert [(one.title, one.year) for one in found] == [("The Bedroom", 1888)]
