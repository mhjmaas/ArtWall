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
    translations,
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

    answer = two_fail.post("/api/translations/retry", json=asked)

    assert answer.status_code == 409
    assert works_failed(two_fail) == 2


@pytest.mark.parametrize("ends", ["stopped", "failed again", "translated"])
def test_what_waits_for_another_try_is_told_again_when_it_does_not_come(
    two_fail: TestClient, translator: Translator, ends: str
) -> None:
    tell_queue(two_fail, "pause")
    assert try_again(two_fail) == 2
    assert (failed(two_fail), shown_as_failed(two_fail)) == (None, set())
    before = snapshot(two_fail)

    if ends == "stopped":
        stop(two_fail)
        assert snapshot(two_fail) > before
    else:
        if ends == "translated":
            translator.breaks_on = set()
        tell_queue(two_fail, "continue")
        done_without_minutes(two_fail)
        ended(two_fail)

    left = set() if ends == "translated" else {MILL, BRIDGE}
    assert (works_failed(two_fail), shown_as_failed(two_fail)) == (len(left), left)


def test_a_source_that_is_not_asked_again_after_all_is_told_again(
    dutch_wall: TestClient, wikidata: Wikidata
) -> None:
    wikidata.broken = True
    carried_out(dutch_wall)
    before = failed(dutch_wall)
    assert before is not None
    wikidata.broken = False
    tell_queue(dutch_wall, "pause")
    told: list[object] = []

    def during() -> None:
        told.append(failed(dutch_wall))
        stop(dutch_wall)

    # It is stopped before the source answers the first request.
    with held(wikidata, during):
        assert try_again(dutch_wall, "unanswered") == 3
        until(lambda: told)

    until(lambda: not translations(dutch_wall)["orders"])
    assert told == [None]

    assert failed(dutch_wall) == before


def test_stopping_brings_back_a_name_that_waited(
    dutch_wall: TestClient, translator: Translator
) -> None:
    translator.refuses = {"Swell"}
    carried_out(dutch_wall)
    tell_queue(dutch_wall, "pause")
    assert try_again(dutch_wall, "names") == 1
    assert failed(dutch_wall) is None

    stop(dutch_wall)

    told = failed(dutch_wall)
    assert told is not None
    assert told["names"] == 1


def test_an_order_for_some_works_counts_only_its_own_failures(
    two_fail: TestClient,
) -> None:
    """What failed before is told once it is done, of the whole language."""
    tell_queue(two_fail, "pause")
    ordered = two_fail.post(
        "/api/translations/selection", params={"q": "Mill"}, json={"language": "nl"}
    )
    assert ordered.json() == {"works": 1}

    now = translating_until(two_fail, lambda one: one["works"] == 1)["translating"]

    assert (now["done"], now["to_do"], now["failed"]) == (0, 1, 0)
    assert now["without_title"] == 0
    assert shown_as_failed(two_fail) == {BRIDGE}
