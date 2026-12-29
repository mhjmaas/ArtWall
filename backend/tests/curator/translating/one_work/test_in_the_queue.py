"""How a translation shares the Curator's queue: its place, its pause, and with the
curating of the same work."""

from __future__ import annotations

import time
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic_ai.models import Model

from support.curating import saving as curating
from support.curating import start, statuses
from support.edit_requests import detail
from support.language_requests import speak
from support.queue_requests import ask as tell_queue
from support.scripted_model import Script
from support.translating import HARVEST, MILL, Opened, match, until
from support.translating_works import (
    ALL,
    MUSEUM,
    NOTITIES,
    ask,
    in_english,
    saving,
    state,
    told,
    words,
)

NO_MATCH: dict[str, Any] = {
    "title": None,
    "title_language": None,
    "style": None,
    "tags": None,
    "notes": "Niets gevonden bij deze akker, ook niet op een andere naam.",
}


@pytest.fixture
def mill(harvest: TestClient) -> TestClient:
    """A mill that lacks its texts as well."""
    match(harvest, MILL, "The Mill", MUSEUM, artist=None)
    in_english(harvest, MILL)
    return harvest


def ended(client: TestClient, path: str) -> bool:
    status = statuses(client).get(detail(client, path)["id"], {})
    return bool(status.get("ended")) and not status["running"]


def test_it_waits_while_the_queue_is_paused(
    harvest: TestClient, scripts: list[Script | Model]
) -> None:
    tell_queue(harvest, "pause")
    ask(harvest)
    # Only to see that nothing happens.
    time.sleep(0.3)
    assert state(harvest) == (True, True)
    assert words(harvest)["title"] is None

    scripts.append(Script([saving(**ALL)]))
    tell_queue(harvest, "continue")
    until(lambda: not state(harvest)[1])

    assert words(harvest) == ALL


def test_it_waits_across_a_restart_also_in_the_middle_of_it(
    harvest: TestClient, scripts: list[Script | Model], opened: Opened
) -> None:
    script = Script([saving(**ALL)], hold_before=0)
    scripts.append(script)
    ask(harvest)
    assert script.held.wait(10)
    again = Script([saving(**ALL)])
    scripts.append(again)

    with opened() as client:
        until(lambda: not state(client)[1])

        assert words(client) == ALL


def test_those_that_were_asked_for_on_their_page_go_in_that_order(
    mill: TestClient, scripts: list[Script | Model]
) -> None:
    """Whether to curate or to translate, and before what a user chose."""
    tell_queue(mill, "pause")
    quay = detail(mill, "Art/Quay.jpg")["id"]
    mill.app.state.catalog.queue.add([quay], "chosen")  # type: ignore[attr-defined]
    ask(mill, HARVEST)
    start(mill, detail(mill, "Art/Bridge.jpg")["id"])
    ask(mill, MILL)

    taken = mill.app.state.catalog.queue.take(4)  # type: ignore[attr-defined]

    paths = {one["id"]: one["filename"] for one in mill.get("/api/art").json()["items"]}
    assert [paths[one.artwork_id] for one in taken] == [
        "Harvest.jpg",
        "Bridge.jpg",
        "Mill.jpg",
        "Quay.jpg",
    ]


def test_it_shares_how_many_works_go_at_once(
    mill: TestClient, scripts: list[Script | Model]
) -> None:
    model = mill.get("/api/curator/model").json()
    assert model["at_once"] == 2
    held = [Script([saving(**ALL)], hold_before=0) for _ in range(2)]
    scripts += held
    ask(mill, HARVEST)
    ask(mill, MILL)
    assert all(one.held.wait(10) for one in held)
    start(mill, detail(mill, "Art/Quay.jpg")["id"])
    time.sleep(0.3)  # Only to see that the third does not start.
    quay = statuses(mill)[detail(mill, "Art/Quay.jpg")["id"]]
    assert (quay["running"], quay["waiting"]) == (False, True)
    tell_queue(mill, "pause")
    for one in held:
        one.gate.set()
    until(lambda: not state(mill)[1] and not state(mill, MILL)[1])


def test_a_work_that_waits_for_both_is_curated_first(
    harvest: TestClient, scripts: list[Script | Model]
) -> None:
    """Then only what is still missing is translated."""
    tell_queue(harvest, "pause")
    ask(harvest)
    start(harvest, detail(harvest, HARVEST)["id"])
    assert state(harvest) == (False, True)
    curate = Script([curating(**NO_MATCH), curating(**NO_MATCH)])
    translate = Script([saving(title="De oogst")])
    scripts += [curate, translate]
    tell_queue(harvest, "continue")
    until(lambda: ended(harvest, HARVEST) and not state(harvest)[1])

    assert "notes" not in told(translate)
    assert words(harvest)["notes"] == NO_MATCH["notes"]
    assert words(harvest)["title"] == "De oogst"


def test_a_work_that_is_being_translated_is_curated_after_it(
    harvest: TestClient, scripts: list[Script | Model]
) -> None:
    script = Script([saving(**ALL)], hold_before=0)
    curate = Script([curating(**NO_MATCH), curating(**NO_MATCH)])
    scripts += [script, curate]
    ask(harvest)
    assert script.held.wait(10)
    work = detail(harvest, HARVEST)["id"]

    start(harvest, work)
    time.sleep(0.3)  # Only to see that it does not start.
    assert curate.requests == []
    script.gate.set()
    until(lambda: ended(harvest, HARVEST))

    assert words(harvest)["description"] == ALL["description"]
    assert words(harvest)["notes"] == NO_MATCH["notes"]


def test_asking_twice_translates_once(
    harvest: TestClient, scripts: list[Script | Model]
) -> None:
    script = Script([saving(**ALL)], hold_before=0)
    scripts.append(script)
    ask(harvest)
    assert script.held.wait(10)
    ask(harvest)
    script.gate.set()
    until(lambda: not state(harvest)[1])

    assert len(script.requests) == 1
    assert words(harvest)["notes"] == NOTITIES


def test_after_a_switch_it_goes_on_in_its_own_language(
    harvest: TestClient, scripts: list[Script | Model]
) -> None:
    tell_queue(harvest, "pause")
    ask(harvest)
    speak(harvest, "en")
    assert state(harvest) == (False, False)
    scripts.append(Script([saving(**ALL)]))
    tell_queue(harvest, "continue")
    until(lambda: words(harvest) == ALL)
    speak(harvest, "nl")
    until(lambda: not state(harvest)[1])


def test_stop_takes_it_out(harvest: TestClient, scripts: list[Script | Model]) -> None:
    tell_queue(harvest, "pause")
    ask(harvest)

    harvest.delete("/api/translations").raise_for_status()

    assert state(harvest) == (True, False)


def test_an_order_for_all_works_and_one_for_a_work_go_beside_each_other(
    mill: TestClient, scripts: list[Script | Model]
) -> None:
    """The order for all works asks the sources, and has nothing to ask here."""
    tell_queue(mill, "pause")
    ask(mill)
    assert mill.get("/api/translations").json()["orders"] == []
    scripts.append(Script([saving(**ALL)]))
    tell_queue(mill, "continue")
    until(lambda: words(mill) == ALL)

    assert words(mill, path=MILL)["title"] is None
