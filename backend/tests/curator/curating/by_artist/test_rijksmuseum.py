"""The Curator's tools with the Rijksmuseum among the sources."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from support.by_artist import (
    ARTIST,
    RIGHT,
    listing,
    looking,
    saving_listed,
    searching_like,
)
from support.curating import curated, details, looking_at, saving, searching
from support.fake_rijksmuseum import Rijksmuseum, Work
from support.paintings import as_file, brushwork
from support.scripted_model import Script
from support.tool_answers import answers

TITLE = "Snow at Louveciennes"
LINK = f"https://www.rijksmuseum.nl/en/collection/object/{RIGHT}"


@pytest.fixture(autouse=True)
def only_the_rijksmuseum(client: TestClient, rijksmuseum: Rijksmuseum) -> None:
    """The only source that is on, with the work that the file holds and another."""
    rijksmuseum.works = {
        3: Work("Fog", ARTIST),
        RIGHT: Work(TITLE, ARTIST, more={"created": {"en": "c. 1878"}}),
    }
    rijksmuseum.pictures = {
        number: as_file(brushwork(number)) for number in rijksmuseum.works
    }
    client.put("/api/sources/wikidata/enabled", json={"enabled": False})
    client.put("/api/sources/rijksmuseum/enabled", json={"enabled": True})
    limits = {"per_minute": 6_000, "at_once": 3}
    changed = client.put("/api/sources/rijksmuseum", json=limits)
    assert changed.status_code == 200, changed.text


def test_the_curator_searches_it_and_lists_its_works_by_artist(
    client: TestClient,
) -> None:
    """In a task that is about no work, so that it gets the whole list."""
    searched, listed = answers(
        client.app.state.curator,  # type: ignore[attr-defined]
        searching(f"Snow {ARTIST}"),
        listing(),
    )
    [answer] = searched["sources"]
    assert answer["source"] == "Rijksmuseum"
    [result] = answer["results"]
    assert (result["title"], result["artist"]) == (TITLE, ARTIST)
    assert listed["sources"] == [{"source": "Rijksmuseum", "works": 2}]
    assert [one["title"] for one in listed["works"]] == ["Fog", TITLE]


def test_it_recognizes_the_picture_of_a_result(
    client: TestClient, scripts: list[Script], winter: str
) -> None:
    script = Script(
        [
            searching_like(winter, f"Snow {ARTIST}"),
            looking_at(winter),
            saving(verdict="the same work", result=0),
        ]
    )
    scripts.append(script)

    assert curated(client, winter)["result"] == "curated"
    work = details(client, winter)

    [answer] = script.answers[0]["sources"]
    assert answer["results"][0]["same_picture"] is True
    assert (work["title"], work["artist"], work["year"]) == (TITLE, ARTIST, 1878)


def test_a_wrong_title_is_corrected_from_the_works_of_the_artist(
    client: TestClient, scripts: list[Script], winter: str
) -> None:
    turns = [listing(like=winter), looking(winter), saving_listed()]
    scripts.append(Script(turns))

    assert curated(client, winter)["result"] == "curated"
    work = details(client, winter)

    assert (work["title"], work["artist"], work["year"]) == (TITLE, ARTIST, 1878)
    origin = work["origins"]["title"]
    assert (origin["name"], origin["link"]) == ("Rijksmuseum", LINK)
