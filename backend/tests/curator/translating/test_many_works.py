"""How much an order asks of a source, and how often open pages have to follow it."""

from __future__ import annotations

from fastapi.testclient import TestClient

from artwall.artworks.artists.told import ToldArtist
from artwall.artworks.origins import Origin
from artwall.catalog.saving.curation import Curation
from artwall.catalog.store import Catalog
from support.fake_wikidata import Wikidata, name
from support.language_requests import speak
from support.queue_runs import record
from support.translating import (
    HARVEST,
    MILL,
    at_wikidata,
    fetched,
    know,
    match,
    translations,
)

WORKS = 1_000
ARTISTS = 100


def hang(client: TestClient, wikidata: Wikidata) -> None:
    """Hang works of many artists, which all have an item in Wikidata."""
    catalog: Catalog = client.app.state.catalog  # type: ignore[attr-defined]
    records = [record(f"Art/{number:04}.png") for number in range(WORKS)]
    catalog.replace_all(records)
    for number in range(ARTISTS):
        wikidata.items[f"Q9{number:03}"] = name(
            f"Artist {number}", nl=f"Schilder {number}"
        )
    for number, work in enumerate(records):
        artist = number % ARTISTS
        item = f"Q1{number:04}"
        know(wikidata, item, f"Work {number}", f"Werk {number}", f"Q9{artist:03}")
        origin: Origin = at_wikidata(wikidata, item)
        found = Curation(
            "curated",
            "Found it.",
            fields={
                "title": (f"Work {number}", origin),
                "artist": (f"Artist {artist}", origin),
            },
            artist=ToldArtist({"en": f"Artist {artist}"}, origin, f"Q9{artist:03}"),
        )
        catalog.save_curation(work.id, found, publish=False)
    catalog.publish()


def test_1000_works_take_20_requests_for_their_items(
    client: TestClient, wikidata: Wikidata
) -> None:
    """And two more for the names of their hundred artists, which are kept."""
    hang(client, wikidata)
    speak(client, "nl")
    assert translations(client)["works_lacking"] == WORKS
    before = client.get("/api/scan/status").json()["snapshot"]

    fetched(client)

    works = [one for one in wikidata.requests if "claims" in str(one["query"])]
    assert len(works) == 20
    assert len(wikidata.requests) == 22
    page = client.get("/api/art", params={"limit": 100}).json()["items"]
    assert {one["title"] for one in page} == {f"Werk {n}" for n in range(100)}
    assert {one["artist"] for one in page} == {f"Schilder {n}" for n in range(100)}
    # The first of them at once, and the rest together.
    assert client.get("/api/scan/status").json()["snapshot"] <= before + 3


def test_it_keeps_the_pace_of_the_source(
    client: TestClient, wikidata: Wikidata
) -> None:
    pace = {"per_minute": 200, "at_once": 1}
    assert client.put("/api/sources/wikidata", json=pace).status_code == 200
    know(wikidata, "Q10", "The Harvest", "De oogst")
    match(client, HARVEST, "The Harvest", at_wikidata(wikidata, "Q10"))
    match(client, MILL, "The Mill", at_wikidata(wikidata, "Q11"))
    speak(client, "nl")

    fetched(client)

    first, second = (one["at"] for one in wikidata.requests)
    assert second - first >= 0.25
