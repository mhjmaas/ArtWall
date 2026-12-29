"""Reading many items of Wikidata in as few requests as it takes."""

from __future__ import annotations

import asyncio
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from artwall.lookup.asking import client as asking
from artwall.lookup.asking.client import SourceClient
from artwall.lookup.asking.courtesy import Courtesy
from artwall.lookup.linked.items import (
    artists_by_item,
    items_by_id,
    known_artists,
    read_work,
)
from artwall.lookup.results.result import SourceResult
from artwall.lookup.sources.source import WIKIDATA, WikidataSites
from support.fake_wikidata import (
    Wikidata,
    item_id,
    name,
    open_wikidata,
    wikipedia_at,
    work,
)


@pytest.fixture
def wikidata() -> Iterator[Wikidata]:
    with open_wikidata() as wikidata:
        wikidata.items["Q5"] = name("Rembrandt", nl="Rembrandt van Rijn")
        for number in range(10, 14):
            labels = {"en": f"Work {number}", "nl": f"Werk {number}"}
            wikidata.items[f"Q{number}"] = work(labels, P170=[item_id("Q5")])
        yield wikidata


def read(wikidata: Wikidata, data_dir: Path, *items: str) -> dict[str, SourceResult]:
    sites = WikidataSites(wikidata.base, wikidata.base, wikipedia_at(wikidata.base))

    async def reading() -> dict[str, SourceResult]:
        async with SourceClient(WIKIDATA, Courtesy(data_dir, sites)) as client:
            found = await items_by_id(client, sites, items)
            by = {one for item in found.values() for one in item["artists"]}
            artists = await known_artists(client, sites, by)
            if left := by - artists.keys():
                artists |= await artists_by_item(client, sites, list(left))
            return {one: read_work(WIKIDATA, found[one], artists) for one in found}

    return asyncio.run(reading())


def test_works_and_their_artist_take_two_requests_once(
    wikidata: Wikidata, tmp_path: Path
) -> None:
    """The artist is kept by himself, for works that are asked for later."""
    found = read(wikidata, tmp_path, "Q10", "Q11")

    assert {item: one.titles["nl"] for item, one in found.items()} == {
        "Q10": "Werk 10",
        "Q11": "Werk 11",
    }
    assert found["Q10"].artist_names["nl"] == "Rembrandt van Rijn"
    assert (found["Q10"].artist_id, len(wikidata.requests)) == ("Q5", 2)

    assert read(wikidata, tmp_path, "Q10", "Q11") == found
    assert len(wikidata.requests) == 2
    read(wikidata, tmp_path, "Q12")
    assert len(wikidata.requests) == 3


def test_an_answer_that_is_too_long_is_asked_for_in_halves(
    wikidata: Wikidata, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(asking, "MAX_ANSWER_BYTES", 800)

    found = read(wikidata, tmp_path, *(f"Q{number}" for number in range(10, 14)))

    assert len(found) == 4
    # All four, two times two, and their artist.
    assert len(wikidata.requests) == 4


def test_an_item_that_became_one_with_another_is_that_one(
    wikidata: Wikidata, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    answer = Wikidata.answer

    def redirected(self: Wikidata, query: dict[str, list[str]]) -> dict[str, Any]:
        if query.get("ids") != ["Q9"]:
            return answer(self, query)
        found = answer(self, {**query, "ids": ["Q10"]})
        moved = {**found["entities"]["Q10"], "redirects": {"from": "Q9", "to": "Q10"}}
        return {"entities": {"Q10": moved}}

    monkeypatch.setattr(Wikidata, "answer", redirected)

    assert read(wikidata, tmp_path, "Q9")["Q9"].titles["nl"] == "Werk 10"
