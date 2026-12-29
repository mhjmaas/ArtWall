"""What an order does when a source does not answer."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient

from support.fake_rijksmuseum import Rijksmuseum, Work
from support.fake_wikidata import Wikidata
from support.language_requests import speak
from support.translating import (
    BRIDGE,
    CHICAGO,
    HARVEST,
    MILL,
    QUAY,
    RIJKSMUSEUM,
    at_wikidata,
    fetched,
    know,
    match,
    order,
    shown,
    stop,
    translations,
    until,
    without_match,
)


@pytest.fixture(autouse=True)
def four(client: TestClient, wikidata: Wikidata, rijksmuseum: Rijksmuseum) -> None:
    """A work for each way to ask Wikidata, and one of the Rijksmuseum."""
    know(wikidata, "Q10", "The Harvest", "De oogst")
    know(wikidata, "Q11", "The Mill", "De molen", P4610="1")
    more: dict[str, Any] = {"title": {"en": "The Bridge", "nl": "De brug"}}
    rijksmuseum.works[4] = Work("The Bridge", "Vincent van Gogh", more=more)
    match(client, HARVEST, "The Harvest", at_wikidata(wikidata, "Q10"))
    match(client, MILL, "The Mill", CHICAGO)
    match(client, BRIDGE, "The Bridge", RIJKSMUSEUM)
    without_match(client, QUAY)
    speak(client, "nl")


def breaks(wikidata: Wikidata, times: int) -> None:
    """Have Wikidata answer so many requests with an error, and then well again."""
    left = [times]

    def before(_: object) -> None:
        wikidata.broken = left[0] > 0
        left[0] -= 1

    wikidata.before_answering = before


def test_it_is_asked_again_later_in_the_order(
    client: TestClient, wikidata: Wikidata
) -> None:
    breaks(wikidata, times=1)

    told = fetched(client)

    assert shown(client, HARVEST)[0] == "De oogst"
    assert (told["unanswered"], told["can_fetch"]) == ([], False)
    # First for the works that it was not asked for yet.
    queries = [str(one["query"]) for one in wikidata.requests]
    assert "'Q10'" in queries[0]
    assert "P4610" in queries[1]


def test_what_stays_without_an_answer_counts_and_can_be_fetched_again(
    client: TestClient, wikidata: Wikidata
) -> None:
    """Another source is asked all the same, and Wikidata only a few times."""
    wikidata.broken = True

    told = fetched(client)

    assert shown(client, BRIDGE)[0] == "De brug"
    assert told["unanswered"] == [{"source": "Wikidata", "works": 3}]
    assert (told["works_lacking"], told["can_fetch"]) == (4, True)
    assert len(wikidata.requests) <= 18

    wikidata.broken = False
    told = fetched(client)
    assert shown(client, HARVEST)[0] == "De oogst"
    assert (told["unanswered"], told["can_fetch"]) == ([], False)


def test_after_a_few_times_it_is_not_asked_for_the_rest(
    client: TestClient, wikidata: Wikidata, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Whether four works wait for it or thousands. Each batch has one here."""
    from artwall.curator.translating import fetching

    monkeypatch.setattr(fetching, "AT_ONCE", 1)
    for number, path in enumerate((HARVEST, MILL, BRIDGE), start=20):
        know(wikidata, f"Q{number}", f"Work {number}", f"Werk {number}")
        match(client, path, f"Work {number}", at_wikidata(wikidata, f"Q{number}"))
    wikidata.broken = True

    told = fetched(client)

    assert told["unanswered"] == [{"source": "Wikidata", "works": 4}]


def test_a_museum_without_an_answer_is_named(
    client: TestClient, rijksmuseum: Rijksmuseum
) -> None:
    rijksmuseum.answers_oddly = True

    told = fetched(client)

    assert told["unanswered"] == [{"source": "Rijksmuseum", "works": 1}]
    assert told["can_fetch"]


def test_stopping_does_not_wait_for_the_source(
    client: TestClient,
    wikidata: Wikidata,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "artwall.curator.translating.runner.RETRY_SECONDS", (3_600.0, 3_600.0)
    )
    wikidata.broken = True
    order(client)
    until(lambda: wikidata.requests)

    assert stop(client)["orders"] == []


def test_somebody_who_fills_in_the_name_ends_what_counts(
    client: TestClient, wikidata: Wikidata, give: Callable[..., None]
) -> None:
    wikidata.broken = True
    fetched(client)

    give(MILL)

    assert translations(client)["unanswered"] == [{"source": "Wikidata", "works": 2}]


@pytest.fixture
def give(client: TestClient) -> Callable[..., None]:
    """Gives a work all that it can have in Dutch."""
    from artwall.artworks.origins import USER
    from artwall.artworks.texts import Text
    from support.edit_requests import save
    from support.work_texts import give_texts

    def all_of(path: str) -> None:
        save(client, {"title": "Molen", "artist": "Vincent"}, path)
        give_texts(client, "notes", path, nl=Text("Gevonden.", USER))

    return all_of
