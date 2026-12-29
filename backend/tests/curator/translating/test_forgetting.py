"""What an order remembers goes with the works that it is about."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from support.artist_names import catalog_of
from support.client import rescan, wait_for_art
from support.fake_wikidata import Wikidata
from support.language_requests import speak
from support.pictures_to_add import mark
from support.translating import (
    HARVEST,
    MILL,
    QUAY,
    at_wikidata,
    fetched,
    know,
    match,
    order,
    shown,
    translations,
    until,
    without_match,
)

REMEMBERED = (
    "translation_orders",
    "translation_queue",
    "names_asked",
    "artists_asked",
    "names_unanswered",
)


def remembered(client: TestClient) -> dict[str, int]:
    """Return how many rows the catalog has of each kind, without those of none."""
    with catalog_of(client) as connection:
        counts = {
            table: connection.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
            for table in REMEMBERED
        }
    return {table: count for table, count in counts.items() if count}


def ready(client: TestClient, wikidata: Wikidata) -> None:
    know(wikidata, "Q10", "The Harvest", "De oogst")
    match(client, HARVEST, "The Harvest", at_wikidata(wikidata, "Q10"))
    without_match(client, QUAY)
    speak(client, "nl")


def test_starting_over_forgets_all_and_stops_the_order(
    client: TestClient, wikidata: Wikidata
) -> None:
    ready(client, wikidata)
    fetched(client)
    assert set(remembered(client)) == {"names_asked", "artists_asked"}
    match(client, MILL, "The Mill", at_wikidata(wikidata, "Q11"))
    wikidata.broken = True
    order(client)

    answer = client.post("/api/start-over", json={"settings_too": False})

    assert answer.status_code == 204
    wait_for_art(client, lambda page: page["total"] == 5)
    assert remembered(client) == {}
    # It is in Dutch still, and no work is left from before a switch.
    assert translations(client)["language"] == "nl"
    mark(client, "Art", "art")
    match(client, HARVEST, "The Harvest", at_wikidata(wikidata, "Q10"))
    assert not translations(client)["is_offered"]


def test_removing_missing_works_forgets_what_was_asked_for_them(
    client: TestClient, wikidata: Wikidata, art_root: Path
) -> None:
    """Also while they wait in an order, and with the artists that nobody else has."""
    ready(client, wikidata)
    fetched(client)
    for path in (HARVEST, QUAY):
        (art_root / path).unlink()
    rescan(client)
    # They can still return, so all of it stays.
    assert set(remembered(client)) == {"names_asked", "artists_asked"}

    answer = client.delete("/api/scan/missing", params={"works": 2, "copies": 0})

    assert answer.status_code == 204
    assert remembered(client) == {}


def test_a_work_that_went_missing_leaves_the_order(
    client: TestClient, wikidata: Wikidata, art_root: Path
) -> None:
    ready(client, wikidata)
    away = art_root.parent / "away.jpg"
    (art_root / HARVEST).rename(away)
    rescan(client)
    fetched(client)
    assert "'Q10'" not in str(wikidata.requests)

    away.rename(art_root / HARVEST)
    rescan(client)
    until(lambda: translations(client)["can_fetch"])
    fetched(client)
    assert shown(client, HARVEST)[0] == "De oogst"
