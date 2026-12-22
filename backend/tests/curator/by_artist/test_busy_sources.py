"""A source that is busy can ask for minutes, or an hour. It does not get so long when
Artwall asks it by itself, because the Curator needs what is left of its task."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from artwall.curator.tools import asking_again, title_search
from support.asking_again import DOWN, SNOW, STILL_SILENT, told_again
from support.by_artist import SEARCHED_TITLE, searching_like
from support.curating import curated, details, saving
from support.fake_source import NOTHING, Answer, InTurns, Museum, busy_for
from support.fake_wikidata import Wikidata
from support.lookup_requests import add_museum
from support.scripted_model import Script
from support.title_search import answers_to, hang


def test_a_busy_source_does_not_use_up_the_task(
    client: TestClient,
    scripts: list[Script],
    winter: str,
    museum: Museum,
    wikidata: Wikidata,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The Curator still hears what it searched for itself."""
    monkeypatch.setattr(title_search, "SECONDS_FOR_ONE", 0.3)
    museum.answers["/search"] = InTurns([Answer(NOTHING), busy_for(1), Answer(NOTHING)])
    add_museum(client, museum, per_minute=6_000)
    hang(wikidata, 1, SEARCHED_TITLE, 30)

    [answer] = answers_to(client, scripts, winter, "Sisley Winter")

    assert [one["source"] for one in answer["sources"]] == ["Wikidata", "Museum"]
    found, silent = answer["title_search"]["sources"]
    assert found["results"][0]["title"] == SEARCHED_TITLE
    assert silent["problem"] == "Museum took too long to answer."


def test_all_sources_together_get_a_limited_time_for_the_title(
    client: TestClient,
    scripts: list[Script],
    winter: str,
    museum: Museum,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(title_search, "SECONDS_FOR_ALL", 0.3)
    client.put("/api/sources/wikidata/enabled", json={"enabled": False})
    museum.answers["/search"] = InTurns(
        [Answer(NOTHING), Answer(NOTHING), busy_for(1), Answer(NOTHING)]
    )
    for number in (1, 2):
        # Each at an address of its own, because answers are kept by address.
        address = f"{museum.base}/search?q={{query}}&at={number}"
        called = f"Museum {number}"
        add_museum(
            client, museum, name=called, search_address=address, per_minute=6_000
        )

    [answer] = answers_to(client, scripts, winter, "Sisley Winter")

    first, second = answer["title_search"]["sources"]
    assert first["problem"] == "Museum 1 took too long to answer."
    assert second["problem"] == "There was no time left to ask Museum 2."


def test_a_search_for_the_title_that_took_too_long_is_asked_again(
    client: TestClient,
    scripts: list[Script],
    winter: str,
    museum_only: Museum,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(title_search, "SECONDS_FOR_ONE", 0.3)
    museum_only.answers["/search"] = InTurns(
        [Answer(NOTHING), busy_for(1), Answer({"data": [SNOW]})]
    )
    script = Script([searching_like(winter, "Sisley cold"), saving(winter)])
    scripts.append(script)

    curated(client, winter)

    [silent] = script.answers[0]["title_search"]["sources"]
    assert silent["problem"] == "Museum took too long to answer."
    [found] = told_again(script)["found"]
    assert found["searched_for"] == "Winter Landscape"
    assert found["sources"][0]["results"][0]["same_picture"] is True


def test_a_source_that_keeps_artwall_waiting_leaves_time_to_save(
    client: TestClient,
    scripts: list[Script],
    winter: str,
    museum_only: Museum,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A busy source can ask for minutes, which the Curator otherwise waits for."""
    monkeypatch.setattr(asking_again, "SECONDS_TO_DECIDE", 599.0)
    museum_only.answers["/search"] = InTurns([DOWN, busy_for(300)])
    scripts.append(Script([searching_like(winter), saving(winter)]))

    curated(client, winter)

    assert details(client, winter)["curators_notes"].endswith(STILL_SILENT)


@pytest.mark.parametrize(
    ("limit", "seconds"), [("SECONDS_FOR_ONE", 0.3), ("SECONDS_TO_DECIDE", 594.0)]
)
def test_a_busy_source_leaves_time_to_ask_the_next(
    client: TestClient,
    scripts: list[Script],
    winter: str,
    museum_only: Museum,
    monkeypatch: pytest.MonkeyPatch,
    limit: str,
    seconds: float,
) -> None:
    """It gets no more than its share of the time that is left, or two minutes."""
    monkeypatch.setattr(asking_again, limit, seconds)
    add_museum(client, museum_only, name="Other museum", per_minute=6_000)
    museum_only.answers["/search"] = InTurns(
        [DOWN, DOWN, busy_for(300), Answer(NOTHING)]
    )
    script = Script([searching_like(winter), saving(winter)])
    scripts.append(script)

    curated(client, winter)

    assert script.answers[1]["nothing_new"]["sources"] == ["Other museum"]
    assert details(client, winter)["curators_notes"] == f"Nothing clear. {STILL_SILENT}"
