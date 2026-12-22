"""A source that is busy can ask for minutes, or an hour. It does not get so long when
Artwall asks it by itself, because the Curator needs what is left of its task."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from artwall.curator.tools import title_search
from support.by_artist import SEARCHED_TITLE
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
