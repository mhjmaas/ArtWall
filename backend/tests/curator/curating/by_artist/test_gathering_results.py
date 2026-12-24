"""What the Curator gets when Artwall did not recognize the work in a result by its
artist: all that the sources have, the closest first."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.curator.curating.advice import ADVICE
from artwall.curator.tools import artist_works
from artwall.lookup.by_artist.comparing import Compared, compare
from support.by_artist import (
    ARTIST,
    IBIS,
    LONG_TITLE,
    RIGHT,
    SEARCHED_TITLE,
)
from support.client import rescan
from support.copies import copy_to
from support.curating import details, edit
from support.curator_runs import artwork_id
from support.evidence import curate, evidence_of, shown_with
from support.fake_source import Answer, Museum
from support.fake_wikiart import SEARCH, WikiArt
from support.fake_wikidata import Wikidata
from support.files import make_image
from support.lookup_requests import add_museum
from support.paintings import as_file, brushwork
from support.scripted_model import Script
from support.title_search import find_by_name, hang, searches
from support.wikiart_requests import give_keys

BOTH = f"{ARTIST} {SEARCHED_TITLE}"
PICTURE = "The picture of the user's work"


def test_a_work_under_another_name_is_found_by_its_title_and_can_be_a_copy(
    client: TestClient, scripts: list[Script], winter: str, wikidata: Wikidata
) -> None:
    """Only the Curator can tell, so it gets everything, the recognized one first."""
    hang(wikidata, 1, SEARCHED_TITLE, RIGHT)
    del wikidata.items[f"Q{9_000 + RIGHT}"]

    script = curate(client, scripts, winter)

    evidence = evidence_of(script)
    first, *others = evidence["results"]
    assert (first["title"], first["artist"]) == (SEARCHED_TITLE, "Robert Havell")
    assert first["same_picture"] is True
    assert {one["artist"] for one in others} == {ARTIST}
    closeness = [one["closeness"] for one in others]
    assert closeness == sorted(closeness, reverse=True)
    assert shown_with(script) == [PICTURE]


def test_a_title_is_searched_without_an_ending_too(
    client: TestClient, scripts: list[Script], ibis: str, wikidata: Wikidata
) -> None:
    hang(wikidata, 1, IBIS, RIGHT)

    script = curate(client, scripts, ibis)

    words = [f"John James Audubon {LONG_TITLE}", LONG_TITLE, IBIS]
    assert searches(wikidata) == words
    evidence = evidence_of(script)
    assert [one["words"] for one in evidence["searched"]] == words
    [found] = evidence["results"]
    assert (found["title"], found["same_picture"]) == (IBIS, True)


def test_each_result_is_told_once_however_often_it_was_found(
    client: TestClient, scripts: list[Script], winter: str, wikidata: Wikidata
) -> None:
    """Both of the searches and the list have it."""
    find_by_name(wikidata)
    edit(client, winter, {"title": "Snow", "artist": ARTIST})
    del wikidata.items[f"Q{9_000 + RIGHT}"]

    script = curate(client, scripts, winter)

    evidence = evidence_of(script)
    titles = [one["title"] for one in evidence["results"]]
    assert len(titles) == len(set(titles))
    assert [one["sources"][0]["results"] > 0 for one in evidence["searched"]] == [
        True,
        True,
    ]
    works = evidence["works_by_artist"]
    assert works["sources"] == [{"source": "Wikidata", "works": 19}]
    assert works["pictures"]["compared"] == 19


def test_without_room_for_everything_the_closest_are_told(
    client: TestClient,
    scripts: list[Script],
    winter: str,
    museum_only: Museum,
) -> None:
    works = [
        {
            "id": number,
            "title": f"Winter {number} {'and more snow ' * 30}",
            "short_description": "a " * 750,
        }
        for number in range(60)
    ]
    works[-1]["image_id"] = "other"
    museum_only.answers["/pictures/other.jpg"] = Answer(as_file(brushwork(3)))
    museum_only.answers["/search"] = Answer({"data": works})
    for number in range(4):
        add_museum(client, museum_only, name=f"Museum {number}", per_minute=6_000)

    script = curate(client, scripts, winter)

    evidence = evidence_of(script)
    told = evidence["results"]
    found = sum(one["results"] for one in evidence["searched"][0]["sources"])
    assert len(json.dumps(told)) < 41_000
    assert len(told) + evidence["results_without_room"] == found
    assert "saved" in script.answers[0]


def test_a_work_of_which_nothing_is_known_is_left_to_the_curator(
    client: TestClient, scripts: list[Script], wikidata: Wikidata
) -> None:
    plain = artwork_id(client, "Plain.jpg")
    edit(client, plain, {"title": "Untitled"})

    script = curate(client, scripts, plain)

    assert wikidata.requests == []
    evidence = evidence_of(script)
    assert (evidence["searched"], evidence["results"]) == ([], [])
    assert shown_with(script) == [PICTURE]


def test_only_what_the_curator_may_know_is_searched_for(
    client: TestClient, scripts: list[Script], art_root: Path, wikidata: Wikidata
) -> None:
    """The title of a new work comes from its first file, here outside the art."""
    make_image(art_root / "Downloads" / "Secret Garden.jpg", (7, 77, 7))
    copy_to(art_root, "Downloads/Secret Garden.jpg", "Seascapes/Quiet River.jpg")
    rescan(client)
    hidden = artwork_id(client, "Secret Garden.jpg")
    assert details(client, hidden)["title"] == "Secret Garden"

    script = curate(client, scripts, hidden)

    assert searches(wikidata) == ["Quiet River"]
    assert "Secret" not in str(wikidata.requests)
    assert "Secret" not in str(script.requests)


def test_wikiart_and_wikipedia_are_left_to_the_curator(
    client: TestClient,
    scripts: list[Script],
    winter: str,
    wikidata: Wikidata,
    wikiart: WikiArt,
) -> None:
    give_keys(client)
    client.put("/api/sources/wikipedia/enabled", json={"enabled": True})
    del wikidata.items[f"Q{9_000 + RIGHT}"]

    script = curate(client, scripts, winter)

    evidence = evidence_of(script)
    assert evidence["not_searched"] == ["wikiart", "wikipedia"]
    assert "not_searched" in evidence["next"]
    assert wikiart.asked_for(SEARCH) == []
    assert not [one for one in wikidata.requests if "wikipedia" in one["path"]]


def test_works_and_sources_that_are_left_are_told_in_one_sentence(
    client: TestClient,
    scripts: list[Script],
    winter: str,
    wikidata: Wikidata,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    del wikidata.items[f"Q{9_000 + RIGHT}"]
    client.put("/api/sources/wikipedia/enabled", json={"enabled": True})
    monkeypatch.setattr(artist_works, "COMPARE_SECONDS", 0.0)

    evidence = evidence_of(curate(client, scripts, winter))

    assert evidence["works_by_artist"]["pictures"]["left"] > 0
    assert evidence["not_searched"] == ["wikipedia"]
    assert evidence["next"] == ADVICE["works and sources left"]


def test_without_time_for_more_it_hears_only_to_decide(
    client: TestClient,
    scripts: list[Script],
    winter: str,
    wikidata: Wikidata,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def stopped(*given: Any, **more: Any) -> Compared:
        return await compare(*given, **{**more, "seconds": 0.0})

    del wikidata.items[f"Q{9_000 + RIGHT}"]
    client.put("/api/sources/wikipedia/enabled", json={"enabled": True})
    monkeypatch.setattr(artist_works, "compare", stopped)
    monkeypatch.setattr(artist_works, "COMPARE_SECONDS", 100_000.0)

    evidence = evidence_of(curate(client, scripts, winter))

    assert evidence["next"] == ADVICE["no time left"]
