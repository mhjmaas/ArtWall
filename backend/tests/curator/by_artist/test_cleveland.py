"""The Curator's tools with the Cleveland Museum of Art among the sources."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import asdict

import pytest
from fastapi.testclient import TestClient

from support.by_artist import ARTIST, listing
from support.curating import curated, saving, searching
from support.fake_museums import CLEVELAND, CLEVELAND_SEARCH, Museums, open_museums
from support.scripted_model import Script


@pytest.fixture
def cleveland(client: TestClient) -> Iterator[Museums]:
    """The museum on this computer, as the only source that is on."""
    with open_museums() as museums:
        museums.works = {1: ("Snow at Louveciennes", ARTIST), 2: ("Fog", ARTIST)}
        here = museums.moved_here(CLEVELAND)
        source = f"/api/sources/{CLEVELAND.id}"
        settings = {
            "name": here.name,
            "search_address": here.search_address,
            "results_path": here.results_path,
            "fields": asdict(here.fields),
        }
        assert client.put(source, json=settings).status_code == 200
        client.put("/api/sources/wikidata/enabled", json={"enabled": False})
        client.put(f"{source}/enabled", json={"enabled": True})
        yield museums


def test_the_curator_searches_it_and_lists_its_works_by_artist(
    client: TestClient, scripts: list[Script], winter: str, cleveland: Museums
) -> None:
    script = Script([searching("snow"), listing(), saving(winter)])
    scripts.append(script)

    curated(client, winter)

    searched, listed, _ = script.answers
    [answer] = searched["sources"]
    assert answer["source"] == "Cleveland Museum of Art"
    [found] = answer["results"]
    assert (found["title"], found["artist"]) == ("Snow at Louveciennes", ARTIST)
    assert listed["sources"] == [{"source": "Cleveland Museum of Art", "works": 2}]
    assert [one["title"] for one in listed["works"]] == ["Snow at Louveciennes", "Fog"]
    assert {one["artist"] for one in listed["works"]} == {ARTIST}
    asked = [one["query"] for one in cleveland.asked_for(CLEVELAND_SEARCH)]
    assert [("q" in one, "artists" in one) for one in asked] == [
        (True, False),
        (False, True),
        # The title of the work, before it is given up.
        (True, False),
    ]
