"""An order as it runs: its progress, stopping it, a restart, and switching
meanwhile."""

from __future__ import annotations

import threading
from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.artworks.texts import Text
from support.edit_requests import detail, save
from support.fake_wikidata import Wikidata
from support.language_requests import speak
from support.pictures_to_add import mark
from support.translating import (
    BRIDGE,
    CHICAGO,
    CLEVELAND,
    HARVEST,
    MILL,
    THE_MET,
    Opened,
    at_wikidata,
    fetched,
    finished,
    held,
    know,
    match,
    order,
    orders_in,
    shown,
    stop,
    titles,
    translations,
    until,
)
from support.work_texts import give_texts


@pytest.fixture
def three(client: TestClient, wikidata: Wikidata) -> None:
    """Three matched works, of which the first two are asked for in two turns, and
    nothing can be asked for the third."""
    know(wikidata, "Q10", "The Harvest", "De oogst")
    know(wikidata, "Q11", "The Mill", "De molen", P4610="1")
    match(client, HARVEST, "The Harvest", at_wikidata(wikidata, "Q10"))
    match(client, MILL, "The Mill", CHICAGO)
    match(client, BRIDGE, "The Bridge", CLEVELAND)
    speak(client, "nl")


@pytest.fixture
def gate(wikidata: Wikidata) -> Iterator[threading.Event]:
    """Holds what is asked by the number at a museum until it is set."""
    opened = threading.Event()

    def wait(request: dict[str, Any]) -> None:
        if "P4610" in str(request["query"]):
            opened.wait(10)

    wikidata.before_answering = wait
    yield opened
    opened.set()


def asked(wikidata: Wikidata, words: str) -> int:
    """Return how many requests have these words."""
    return sum(words in str(one["query"]) for one in wikidata.requests)


def halfway(client: TestClient, wikidata: Wikidata) -> None:
    """Order in Dutch, and wait until the harvest is done and the mill is asked for."""
    order(client)
    until(lambda: asked(wikidata, "P4610"))


@pytest.mark.usefixtures("three")
def test_it_tells_how_far_it_is(
    client: TestClient, wikidata: Wikidata, gate: threading.Event
) -> None:
    """Of all works that lacked something. What is found shows meanwhile."""
    halfway(client, wikidata)

    told = translations(client)
    assert orders_in(told) == [
        {"language": "nl", "works": 3, "done": 2, "waits_for": []}
    ]
    assert (told["is_offered"], told["works_lacking"]) == (False, None)
    assert shown(client, HARVEST)[0] == "De oogst"
    assert shown(client, MILL)[0] == "The Mill"

    gate.set()
    told = finished(client)
    assert shown(client, MILL)[0] == "De molen"
    assert (told["is_offered"], told["can_fetch"]) == (True, False)
    statuses = [detail(client, one)["curation_status"] for one in (HARVEST, MILL)]
    assert statuses == ["curated", "curated"]


@pytest.mark.usefixtures("three")
def test_stopping_keeps_what_was_found(
    client: TestClient, wikidata: Wikidata, gate: threading.Event
) -> None:
    halfway(client, wikidata)

    told = stop(client)

    assert told["orders"] == []
    assert (told["works_lacking"], told["can_fetch"]) == (3, True)
    gate.set()
    assert shown(client, HARVEST)[0] == "De oogst"
    assert shown(client, MILL)[0] == "The Mill"
    # The rest can be ordered again, and what was found is not asked for again.
    before = asked(wikidata, "Q10")
    fetched(client)
    assert shown(client, MILL)[0] == "De molen"
    assert asked(wikidata, "Q10") == before


def test_a_restart_goes_on_and_asks_nothing_twice(
    opened: Opened, wikidata: Wikidata, gate: threading.Event
) -> None:
    know(wikidata, "Q10", "The Harvest", "De oogst")
    know(wikidata, "Q11", "The Mill", "De molen", P4610="1")
    with opened() as client:
        mark(client, "Art", "art")
        match(client, HARVEST, "The Harvest", at_wikidata(wikidata, "Q10"))
        match(client, MILL, "The Mill", CHICAGO)
        speak(client, "nl")
        halfway(client, wikidata)
    gate.set()

    with opened() as client:
        finished(client)

        assert shown(client, HARVEST)[0] == "De oogst"
        assert shown(client, MILL)[0] == "De molen"
        # The two items, and once the names of their painter.
        assert (asked(wikidata, "'Q10'"), asked(wikidata, "'Q5582'")) == (1, 1)


@pytest.mark.usefixtures("three")
def test_it_keeps_its_language_after_a_switch(
    client: TestClient, wikidata: Wikidata, gate: threading.Event
) -> None:
    halfway(client, wikidata)

    speak(client, "en")

    told = translations(client)
    assert orders_in(told) == [
        {"language": "nl", "works": 3, "done": 2, "waits_for": []}
    ]
    assert (told["language"], told["is_offered"]) == ("en", False)
    gate.set()
    finished(client)
    assert shown(client, MILL)[0] == "The Mill"
    speak(client, "nl")
    assert shown(client, MILL)[0] == "De molen"


@pytest.mark.usefixtures("three")
def test_an_order_in_another_language_waits_for_the_first(
    client: TestClient, wikidata: Wikidata, gate: threading.Event
) -> None:
    """Both go on, and stopping stops both."""
    know(wikidata, "Q12", "The Bridge", "De brug", P3634="2")
    match(client, BRIDGE, "De brug", THE_MET)
    give_texts(client, "title", BRIDGE, nl=Text("De brug", THE_MET))
    halfway(client, wikidata)
    speak(client, "en")
    assert translations(client)["is_offered"]

    told = order(client, "en")

    assert orders_in(told) == [
        {"language": "nl", "works": 3, "done": 2, "waits_for": []},
        {"language": "en", "works": 1, "done": 0, "waits_for": []},
    ]
    gate.set()
    finished(client)
    assert shown(client, BRIDGE)[0] == "The Bridge"
    speak(client, "nl")
    assert (shown(client, BRIDGE)[0], shown(client, MILL)[0]) == ("De brug", "De molen")
    speak(client, "en")
    assert stop(client)["orders"] == []


@pytest.mark.usefixtures("three")
def test_ordering_twice_is_one_order(
    client: TestClient, wikidata: Wikidata, gate: threading.Event
) -> None:
    halfway(client, wikidata)

    told = order(client)

    assert orders_in(told) == [
        {"language": "nl", "works": 3, "done": 2, "waits_for": []}
    ]
    gate.set()
    finished(client)


def test_what_a_user_does_meanwhile_stays(
    client: TestClient, wikidata: Wikidata
) -> None:
    """Typed, emptied, and with a match of its own, while the request is on its way."""
    know(wikidata, "Q10", "The Harvest", "De oogst")
    know(wikidata, "Q11", "The Mill", "De molen")
    know(wikidata, "Q12", "The Bridge", "De brug")
    know(wikidata, "Q13", "The Ferry", "Het veer")
    for path, item in ((HARVEST, "Q10"), (MILL, "Q11"), (BRIDGE, "Q12")):
        title = wikidata.items[item]["labels"]["en"]["value"]
        match(client, path, title, at_wikidata(wikidata, item))
    speak(client, "nl")

    def meanwhile() -> None:
        save(client, {"title": "Mijn oogst"}, HARVEST)
        # Emptied after it was filled in, so that it shows the English one.
        save(client, {"title": "Molen", "artist": "Mijn Vincent"}, MILL)
        save(client, {"title": None}, MILL)
        match(client, BRIDGE, "The Ferry", at_wikidata(wikidata, "Q13"))

    with held(wikidata, meanwhile):
        fetched(client)

    assert shown(client, HARVEST)[0] == "Mijn oogst"
    assert shown(client, MILL) == ("The Mill", "Mijn Vincent")
    # It is asked for by its new match, and gets nothing of the earlier one.
    assert shown(client, BRIDGE)[0] == "Het veer"


@pytest.mark.parametrize("how", ["work", "folder"])
def test_nothing_is_asked_or_saved_of_what_is_hidden(
    client: TestClient, wikidata: Wikidata, how: str
) -> None:
    """Before its turn, and while its turn waits for the answer."""
    know(wikidata, "Q10", "The Harvest", "De oogst")
    know(wikidata, "Q11", "The Mill", "De molen", P4610="1")
    match(client, HARVEST, "The Harvest", at_wikidata(wikidata, "Q10"))
    match(client, MILL, "The Mill", CHICAGO)
    speak(client, "nl")

    def hide() -> None:
        if how == "folder":
            mark(client, "Art", "ai-image")
        else:
            for path in (HARVEST, MILL):
                save(client, {"kind": "ai-image"}, path)

    with held(wikidata, hide):
        fetched(client)

    assert asked(wikidata, "P4610") == 0
    # Nor for the painter of the work that was asked for.
    assert len(wikidata.requests) == 1
    assert set(titles(client, HARVEST)) == {"en", "und"}
