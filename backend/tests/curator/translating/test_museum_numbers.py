"""Finding the items of many works of museums by their numbers, a bundle at a time."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.artworks.origins import Origin
from artwall.catalog.saving.curation import Curation
from artwall.catalog.store import Catalog
from support.fake_wikidata import Wikidata
from support.language_requests import speak
from support.queue_runs import record
from support.translating import (
    BRIDGE,
    CHICAGO,
    HARVEST,
    MILL,
    THE_MET,
    WIKIART,
    fetched,
    know,
    match,
    shown,
)

Page = Callable[[int], tuple[str, str]]
"""Returns the page of a work, and its number there."""

MUSEUMS: dict[str, tuple[str, str, Page]] = {
    "Art Institute of Chicago": (
        "Art Institute of Chicago",
        "P4610",
        lambda number: (f"https://www.artic.edu/artworks/{number}", str(number)),
    ),
    "The Met": (
        "The Met",
        "P3634",
        lambda number: (
            f"https://www.metmuseum.org/art/collection/search/{number}",
            str(number),
        ),
    ),
    "WikiArt": (
        "WikiArt",
        "P6002",
        lambda number: (
            f"https://www.wikiart.org/en/vincent-van-gogh/a-work-of-art-1888-{number}",
            f"vincent-van-gogh/a-work-of-art-1888-{number}",
        ),
    ),
}


def hang(client: TestClient, wikidata: Wikidata, museum: str, works: int) -> None:
    """Hang works that all have a page at a museum, and an item with its number."""
    catalog: Catalog = client.app.state.catalog  # type: ignore[attr-defined]
    records = [record(f"Art/{number:04}.png") for number in range(works)]
    catalog.replace_all(records)
    name, prop, page = MUSEUMS[museum]
    for number, work in enumerate(records):
        link, there = page(100_000 + number)
        title = f"Work {number}"
        know(wikidata, f"Q1{number:04}", title, f"Werk {number}", **{prop: there})
        origin = Origin("source", name, link)
        fields: dict[Any, Any] = {
            "title": (title, origin),
            "artist": ("Vincent van Gogh", origin),
        }
        found = Curation("curated", "Found it.", fields=fields)
        catalog.save_curation(work.id, found, publish=False)
    catalog.publish()
    speak(client, "nl")


def in_dutch(client: TestClient) -> int:
    """Return how many works show their Dutch title.

    Counted by the language of the title that shows, because a search for the
    Dutch word also finds an English title that is spelled like it.
    """
    count = 0
    after: str | None = None
    while True:
        params: dict[str, Any] = {"limit": 100}
        if after is not None:
            params["after"] = after
        answer = client.get("/api/art", params=params).json()
        count += sum(one["title_language"] == "nl" for one in answer["items"])
        if len(answer["items"]) < 100:
            return count
        after = answer["items"][-1]["id"]


@pytest.mark.parametrize("museum", MUSEUMS)
def test_1000_works_of_a_museum_take_41_requests(
    client: TestClient, wikidata: Wikidata, museum: str
) -> None:
    """A search and one request for the items of each 50 works, and their painter."""
    hang(client, wikidata, museum, 1_000)

    told = fetched(client)

    assert told["can_fetch"] is False
    assert in_dutch(client) == 1_000
    asked = [str(one["query"]) for one in wikidata.requests]
    assert sum("haswbstatement" in one for one in asked) == 20
    assert len(asked) == 41
    lengths = [
        len(one["query"]["srsearch"][0])
        for one in wikidata.requests
        if "srsearch" in one["query"]
    ]
    assert max(lengths) <= 2_500


def test_requests_that_fail_now_and_then_cost_only_time(
    client: TestClient, wikidata: Wikidata, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Every 20th request fails, with every number in a request of its own."""
    monkeypatch.setattr("artwall.lookup.linked.numbers.MOST_IN_A_SEARCH", 1)
    hang(client, wikidata, "The Met", 100)

    def before(_: object) -> None:
        wikidata.broken = len(wikidata.requests) % 20 == 0

    wikidata.before_answering = before

    told = fetched(client)

    assert in_dutch(client) == 100
    assert told["unanswered"] == []


def test_a_number_without_an_answer_takes_no_other_work_along(
    client: TestClient, wikidata: Wikidata
) -> None:
    """In one search with them, which then fails too, until it is by itself."""
    hang(client, wikidata, "The Met", 30)

    def before(request: dict[str, Any]) -> None:
        wikidata.broken = "P3634=100007" in str(request["query"])

    wikidata.before_answering = before

    told = fetched(client)

    assert in_dutch(client) == 29
    assert told["unanswered"] == [{"source": "Wikidata", "works": 1}]
    assert len(wikidata.requests) < 40


def test_an_artist_without_an_answer_holds_up_only_their_works(
    client: TestClient, wikidata: Wikidata
) -> None:
    """The titles are there already, and the name comes once it is told."""
    know(wikidata, "Q10", "The Harvest", "De oogst", P4610="1")
    know(wikidata, "Q11", "The Mill", "De molen", artist=None, P3634="2")
    match(client, HARVEST, "The Harvest", CHICAGO)
    match(client, MILL, "The Mill", THE_MET)
    speak(client, "nl")

    def before(request: dict[str, Any]) -> None:
        wikidata.broken = request["query"].get("ids") == ["Q5582"]

    wikidata.before_answering = before

    told = fetched(client)

    assert shown(client, HARVEST) == ("De oogst", "Vincent van Gogh")
    assert shown(client, MILL)[0] == "De molen"
    assert told["unanswered"] == [{"source": "Wikidata", "works": 1}]
    wikidata.before_answering = lambda _: None
    wikidata.broken = False
    fetched(client)
    assert shown(client, HARVEST) == ("De oogst", "Vincent Willem van Gogh")


def test_a_number_that_two_items_have_leads_to_neither(
    client: TestClient, wikidata: Wikidata
) -> None:
    """Beside others in the same search, of any museum."""
    know(wikidata, "Q10", "The Harvest", "De oogst", P4610="1")
    know(wikidata, "Q11", "The Harvest", "Het oogsten", P4610="1")
    know(wikidata, "Q12", "The Mill", "De molen", P3634="1")
    path = "vincent-van-gogh/the-mill-1888"
    know(wikidata, "Q13", "The Bridge", "De brug", P6002=path)
    met = Origin("source", "The Met", THE_MET.link and THE_MET.link[:-1] + "1")
    match(client, HARVEST, "The Harvest", CHICAGO)
    match(client, MILL, "The Mill", met)
    match(client, BRIDGE, "The Bridge", WIKIART)
    speak(client, "nl")

    told = fetched(client)

    titles = [shown(client, one)[0] for one in (HARVEST, MILL, BRIDGE)]
    assert titles == ["The Harvest", "De molen", "De brug"]
    assert told["can_fetch"] is False
