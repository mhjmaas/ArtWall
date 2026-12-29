"""An order for many through all that can happen meanwhile: a restart, a pause, no model
or a silent one, and a busy catalog. Nothing is lost, and nothing is asked twice."""

from __future__ import annotations

import sqlite3
import threading

import pytest
from fastapi.testclient import TestClient

from artwall.catalog.store import Catalog
from artwall.catalog.translating.names.store import NamesInOrders
from artwall.core.config import Settings
from support.busy_catalog import busy_for
from support.curator_runs import stored
from support.edit_requests import detail
from support.fake_wikidata import Wikidata
from support.many_translations import carried_out, tag
from support.naming import switch_source
from support.pictures_to_add import mark
from support.queue_requests import ask as tell_queue
from support.queue_requests import queue_until
from support.translating import (
    BRIDGE,
    HARVEST,
    MILL,
    Opened,
    finished,
    order,
    shown,
    stop,
    translations,
    until,
)
from support.translating_works import state
from support.translator import WHOLE, Translator
from support.work_texts import described


def waits_for(client: TestClient) -> str | None:
    [now] = translations(client)["orders"]
    found: str | None = now["curator_waits_for"]
    return found


def in_dutch(client: TestClient) -> None:
    titles = [shown(client, one)[0] for one in (HARVEST, MILL, BRIDGE)]
    assert titles == ["De oogst", "The Millje", "The Bridgeje"]
    assert tag(client, "Swellje")


@pytest.mark.parametrize("step", ["names", WHOLE])
def test_a_restart_asks_again_only_for_what_was_not_kept(
    dutch_wall: TestClient, opened: Opened, translator: Translator, step: str
) -> None:
    translator.holds = lambda asked: (
        asked.names == ["Swell"] if step == "names" else asked.about == WHOLE
    )
    order(dutch_wall)
    assert translator.held.wait(10)
    until(lambda: translations(dutch_wall)["orders"][0]["names_done"] >= 2)
    before = translator.names_asked()
    dutch_wall.__exit__(None, None, None)
    translator.holds = lambda _: False
    translator.asked.clear()

    with opened() as client:
        finished(client)

        in_dutch(client)
        again = set(before) & set(translator.names_asked())
        assert again <= ({"Swell"} if step == "names" else set())


def test_it_goes_on_where_it_was_after_a_pause(
    dutch_wall: TestClient, translator: Translator
) -> None:
    """The sources are asked meanwhile, because they need no Curator."""
    tell_queue(dutch_wall, "pause")
    order(dutch_wall)
    until(lambda: shown(dutch_wall, HARVEST)[0] == "De oogst")
    until(lambda: translations(dutch_wall)["orders"][0]["step"] == "names")
    assert (waits_for(dutch_wall), translator.asked) == ("paused", [])
    translator.holds = lambda asked: asked.about == WHOLE

    tell_queue(dutch_wall, "continue")
    assert translator.held.wait(10)
    tell_queue(dutch_wall, "pause")
    translator.gate.set()
    until(lambda: waits_for(dutch_wall) == "paused")
    tell_queue(dutch_wall, "continue")

    finished(dutch_wall)
    in_dutch(dutch_wall)
    asked = translator.names_asked()
    assert len(asked) == len(set(asked))


def test_without_a_model_it_waits_and_says_so(
    dutch_wall: TestClient, here: Settings, translator: Translator
) -> None:
    """Such as when somebody connects another one. Only stopping ends it, while a work
    for which somebody asked on its page waits for nothing."""
    tell_queue(dutch_wall, "pause")
    order(dutch_wall)
    until(lambda: translations(dutch_wall)["orders"][0]["step"] == "names")
    dutch_wall.delete("/api/curator/model").raise_for_status()
    tell_queue(dutch_wall, "continue")

    until(lambda: waits_for(dutch_wall) == "no-model")

    told = translations(dutch_wall)
    assert (told["orders"][0]["works"], told["has_model"]) == (3, False)
    stored(here.data_dir)
    finished(dutch_wall)
    in_dutch(dutch_wall)


def test_pages_hear_nothing_again_and_again_while_there_is_no_model(
    dutch_wall: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    tell_queue(dutch_wall, "pause")
    order(dutch_wall)
    until(lambda: translations(dutch_wall)["orders"][0]["step"] == "names")
    dutch_wall.delete("/api/curator/model").raise_for_status()
    until(lambda: waits_for(dutch_wall) == "no-model")
    published: list[int] = []
    publish = Catalog.publish

    def counted(self: Catalog) -> None:
        published.append(1)
        publish(self)

    monkeypatch.setattr(Catalog, "publish", counted)
    # Only to see that nothing happens in many looks of the queue.
    threading.Event().wait(0.5)

    assert published == []


def test_a_source_that_is_silent_ends_the_order_all_the_same(
    dutch_wall: TestClient, wikidata: Wikidata
) -> None:
    """The Curator makes up no title and no name then, and the texts are translated."""
    wikidata.broken = True

    told = carried_out(dutch_wall)

    assert told["orders"] == []
    assert told["unanswered"] == [{"source": "Wikidata", "works": 3}]
    assert shown(dutch_wall, MILL)[0] == "The Mill"
    assert "nl" in described(dutch_wall, MILL)
    wikidata.broken = False
    carried_out(dutch_wall)
    in_dutch(dutch_wall)


def test_a_source_that_is_off_holds_up_nothing(dutch_wall: TestClient) -> None:
    switch_source(dutch_wall, "Wikidata", on=False)

    carried_out(dutch_wall)

    assert shown(dutch_wall, HARVEST)[0] == "The Harvestje"


@pytest.mark.parametrize("code", [sqlite3.SQLITE_BUSY, sqlite3.SQLITE_FULL])
def test_a_catalog_that_cannot_be_used_for_a_while_loses_nothing(
    dutch_wall: TestClient,
    translator: Translator,
    monkeypatch: pytest.MonkeyPatch,
    code: int,
) -> None:
    left = busy_for(monkeypatch, NamesInOrders, "keep", 3, code)

    carried_out(dutch_wall)

    assert left == []
    in_dutch(dutch_wall)
    asked = translator.names_asked()
    assert len(asked) == len(set(asked))


def test_a_fault_in_keeping_names_ends_as_failed_tries(
    dutch_wall: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """And neither spins nor holds up the works."""
    keep = NamesInOrders.keep

    def broken(
        self: NamesInOrders, names: object, given: object, left: object, **_: object
    ) -> bool:
        if given:
            raise ValueError("Damaged")
        return keep(self, names, (), left)  # type: ignore[arg-type]

    monkeypatch.setattr(NamesInOrders, "keep", broken)

    told = carried_out(dutch_wall)

    assert told["names_lacking"] == 1
    assert shown(dutch_wall, MILL)[0] == "The Millje"


def test_one_bad_work_costs_no_other(
    dutch_wall: TestClient, translator: Translator
) -> None:
    translator.breaks_on = {"The painting shows The Mill"}

    told = carried_out(dutch_wall)

    assert (told["works_lacking"], told["orders"]) == (1, [])
    assert shown(dutch_wall, BRIDGE)[0] == "The Bridgeje"
    assert shown(dutch_wall, MILL)[0] == "The Mill"
    assert sum("shows The Mill" in one.text for one in translator.asked) == 3


def test_a_work_asked_for_on_its_page_goes_before_the_order(
    dutch_wall: TestClient, translator: Translator
) -> None:
    """Also before the names, and it stays a part of the order."""
    translator.holds = lambda asked: asked.about == "names"
    tell_queue(dutch_wall, "pause")
    order(dutch_wall)
    until(lambda: translations(dutch_wall)["orders"][0]["step"] == "names")
    bridge = detail(dutch_wall, BRIDGE)["id"]
    asked_for = {"id": bridge, "language": "nl"}
    dutch_wall.post("/api/translations/work", json=asked_for).raise_for_status()
    until(lambda: translations(dutch_wall)["orders"][0]["step"] == "names")
    translator.holds = lambda asked: asked.names == ["Hieronymus Bosch"]

    tell_queue(dutch_wall, "continue")
    until(lambda: not state(dutch_wall, BRIDGE)[1])

    assert shown(dutch_wall, BRIDGE)[0] == "The Bridgeje"
    [now] = translations(dutch_wall)["orders"]
    assert (now["works"], now["done"]) == (3, 1)
    translator.gate.set()
    finished(dutch_wall)
    in_dutch(dutch_wall)


def test_a_work_that_waits_to_be_curated_holds_up_no_other(
    dutch_wall: TestClient, translator: Translator
) -> None:
    """Such as one that is curated again meanwhile."""
    tell_queue(dutch_wall, "pause")
    mark(dutch_wall, "Art", "art")
    order(dutch_wall)
    mill = detail(dutch_wall, MILL)["id"]
    again = dutch_wall.post("/api/curator/curating", json={"id": mill})
    assert again.status_code == 202, again.text
    until(lambda: shown(dutch_wall, HARVEST)[0] == "De oogst")

    until(lambda: translations(dutch_wall)["orders"][0]["step"] == "names")


@pytest.mark.parametrize("then", ["ordered", "curated"])
def test_a_work_that_was_stopped_begins_again_only_after_its_end(
    dutch_wall: TestClient, translator: Translator, then: str
) -> None:
    change = {"address": "http://model.example/v1", "model": "fake", "at_once": 4}
    dutch_wall.put("/api/curator/model", json=change).raise_for_status()
    translator.holds = lambda asked: "The Bridge" in asked.text
    order(dutch_wall)
    assert translator.held.wait(10)
    until(lambda: translations(dutch_wall)["orders"][0]["done"] == 2)
    stop(dutch_wall)
    translator.asked.clear()

    if then == "ordered":
        order(dutch_wall)
    else:
        asked = {"parts": ["style"], "again": True, "checked": True}
        address = "/api/curator/queue/selection"
        answer = dutch_wall.post(address, params={"q": "Bridge"}, json=asked)
        assert answer.json()["added"] == 1, answer.text

    # Only to see that nothing happens.
    threading.Event().wait(0.3)
    assert [one for one in translator.asked if "The Bridge" in one.text] == []
    translator.gate.set()
    queue_until(dutch_wall, lambda now: not now["busy"] and now["translating"] is None)
    if then == "ordered":
        assert shown(dutch_wall, BRIDGE)[0] == "The Bridgeje"
