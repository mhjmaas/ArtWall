"""What could not be translated: it is told until it is asked for again, the wall shows
exactly those works, and one that was translated since is not among them."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from support.client import rescan
from support.edit_requests import detail, save
from support.fake_wikidata import Wikidata
from support.following import (
    ended,
    failed,
    shown_as_failed,
    translating_until,
    try_again,
    works_failed,
)
from support.language_requests import speak
from support.many_translations import carried_out
from support.pictures_to_add import mark
from support.queue_requests import ask as tell_queue
from support.queue_requests import queue_status
from support.translating import (
    BRIDGE,
    HARVEST,
    MILL,
    Opened,
    done_without_minutes,
    finished,
    held,
    order,
    stop,
    until,
)
from support.translating_works import translated
from support.translator import WHOLE, Translator


def snapshot(client: TestClient) -> int:
    number: int = client.get("/api/art").json()["snapshot"]
    return number


@pytest.fixture
def two_fail(dutch_wall: TestClient, translator: Translator) -> TestClient:
    """An order in which the model breaks on the mill and on the bridge."""
    translator.breaks_on = {"The Mill", "The Bridge"}
    order(dutch_wall)
    done_without_minutes(dutch_wall)
    until(lambda: works_failed(dutch_wall) == 2)
    return dutch_wall


def test_the_number_the_wall_and_trying_again_are_about_the_same_works(
    two_fail: TestClient, translator: Translator
) -> None:
    assert shown_as_failed(two_fail) == {MILL, BRIDGE}
    assert shown_as_failed(two_fail, q="Mill") == {MILL}
    assert shown_as_failed(two_fail, "en") == set()

    translator.breaks_on = set()
    translator.asked.clear()
    before = snapshot(two_fail)
    assert try_again(two_fail) == 2
    assert works_failed(two_fail) == 0
    # Open walls with that filter follow it.
    assert snapshot(two_fail) > before
    finished(two_fail)

    assert {one.about for one in translator.asked if "Harvest" in one.text} == set()
    assert (failed(two_fail), shown_as_failed(two_fail)) == (None, set())


def test_it_is_told_after_a_restart_and_in_every_language(
    two_fail: TestClient, opened: Opened
) -> None:
    two_fail.__exit__(None, None, None)

    with opened() as client:
        speak(client, "en")
        assert works_failed(client) == 2
        assert shown_as_failed(client) == {MILL, BRIDGE}
        told = queue_status(client)["translated"]
        assert (told["language"], told["works"]) == ("nl", 1)
        assert told["seconds"] is not None


def test_a_work_that_a_user_translates_is_not_among_them(two_fail: TestClient) -> None:
    save(two_fail, {"title": "De molen"}, MILL)
    # The description is lacking still.
    assert works_failed(two_fail) == 2

    save(two_fail, {"description": "Een molen aan het water."}, MILL)

    assert works_failed(two_fail) == 1
    assert shown_as_failed(two_fail) == {BRIDGE}


def test_neither_is_one_that_the_curator_translates_on_its_own_page(
    two_fail: TestClient, translator: Translator
) -> None:
    translator.breaks_on = set()

    translated(two_fail, MILL)

    assert shown_as_failed(two_fail) == {BRIDGE}


def test_neither_is_one_that_is_hidden_or_gone(two_fail: TestClient) -> None:
    mark(two_fail, "Art", "other")
    assert (works_failed(two_fail), shown_as_failed(two_fail)) == (0, set())


def test_neither_is_one_that_is_missing_until_it_is_back(
    two_fail: TestClient, art_root: Path
) -> None:
    mill = art_root / MILL
    away = art_root.parent / "Mill.jpg"
    mill.rename(away)
    rescan(two_fail)
    assert shown_as_failed(two_fail) == {BRIDGE}
    assert works_failed(two_fail) == 1

    away.rename(mill)
    rescan(two_fail)

    assert shown_as_failed(two_fail) == {MILL, BRIDGE}


def test_stopping_keeps_what_failed(
    dutch_wall: TestClient, translator: Translator
) -> None:
    translator.breaks_on = {"The Mill"}
    translator.holds = lambda asked: asked.about == WHOLE and "The Bridge" in asked.text
    order(dutch_wall)

    def mill_failed() -> bool:
        tell_queue(dutch_wall, "try-again")
        return works_failed(dutch_wall) == 1

    until(mill_failed, timeout=20)
    stop(dutch_wall)
    translator.gate.set()

    status = ended(dutch_wall)
    assert works_failed(dutch_wall) == 1
    # Nothing was done, so nothing says so.
    assert (status["translated"], status["leads"]) == (None, "curating")


def test_a_name_that_failed_is_told_and_can_be_tried_again(
    dutch_wall: TestClient, translator: Translator
) -> None:
    translator.refuses = {"Swell"}
    carried_out(dutch_wall)
    told = failed(dutch_wall)
    # The work with that tag has all of its own texts.
    assert told is not None
    assert (told["names"], told["works"]) == (1, 0)

    translator.refuses = set()
    assert try_again(dutch_wall, "names") == 1
    finished(dutch_wall)

    assert failed(dutch_wall) is None


def test_titles_that_a_silent_source_did_not_tell_can_be_asked_for_again(
    dutch_wall: TestClient, wikidata: Wikidata
) -> None:
    wikidata.broken = True
    carried_out(dutch_wall)
    told = failed(dutch_wall)
    assert told is not None
    [silent] = told["unanswered"]
    assert silent["source"] == "Wikidata"
    assert silent["works"] == silent["titles"] == 3
    wikidata.broken = False

    assert try_again(dutch_wall, "unanswered", source="Another") == 0
    assert try_again(dutch_wall, "unanswered", source="Wikidata") == 3
    finished(dutch_wall)

    assert failed(dutch_wall) is None
    assert detail(dutch_wall, HARVEST)["title"] == "De oogst"


def test_the_next_order_tells_of_nothing_that_came_before(
    two_fail: TestClient, translator: Translator
) -> None:
    translator.holds = lambda asked: asked.about == WHOLE
    translator.breaks_on = set()
    order(two_fail)

    status = translating_until(two_fail, lambda now: now["is_order"])

    assert (status["untranslated"], status["translated"]) == ([], None)
    translator.gate.set()
    finished(two_fail)


def test_an_order_that_changes_nothing_on_the_wall_makes_no_snapshot(
    dutch_wall: TestClient, wikidata: Wikidata
) -> None:
    tell_queue(dutch_wall, "pause")
    before = snapshot(dutch_wall)
    seen: list[int] = []
    with held(wikidata, lambda: seen.append(snapshot(dutch_wall))):
        order(dutch_wall)
        until(lambda: seen)

    assert seen == [before]


def test_trying_again_needs_a_model(two_fail: TestClient) -> None:
    two_fail.delete("/api/curator/model").raise_for_status()
    asked = {"language": "nl", "what": "failed"}

    answer = two_fail.post("/api/translations/again", json=asked)

    assert answer.status_code == 409
    assert works_failed(two_fail) == 2
