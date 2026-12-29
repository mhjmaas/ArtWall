"""What the Curator's page is told while it translates: how far that is, which of
translating and curating goes first, and what the Curator did last."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.artworks.origins import CURATOR
from artwall.artworks.texts import Text
from artwall.catalog.queue.entries import Queued
from artwall.catalog.translating.queue import Translating
from artwall.core.config import Settings
from support.client import rescan
from support.curator_runs import stored
from support.edit_requests import detail, save
from support.fake_wikidata import Wikidata
from support.following import ended, translating_until
from support.language_requests import speak
from support.many_translations import carried_out
from support.naming import switch_source
from support.pictures_to_add import mark
from support.queue_requests import ask as tell_queue
from support.queue_requests import queue_status, queue_until
from support.translating import (
    BRIDGE,
    HARVEST,
    MILL,
    Opened,
    finished,
    held,
    order,
    stop,
    until,
)
from support.translating_works import ask as ask_for_work
from support.translator import WHOLE, Translator
from support.work_texts import give_texts


def curate_these(client: TestClient, words: str) -> None:
    """Have the Curator curate the works that a search finds, as from the wall."""
    answer = client.post(
        "/api/curator/queue/selection",
        params={"q": words},
        json={"parts": ["style"], "again": True, "checked": True},
    )
    assert answer.status_code == 200, answer.text


def curated(client: TestClient) -> dict[str, Any]:
    """Wait until nothing waits to be curated or translated, and return the status."""
    return queue_until(
        client,
        lambda now: (
            now["translating"] is None
            and not now["counts"]["waiting"] + len(now["busy"])
        ),
        timeout=30,
    )


def test_it_tells_each_step_of_an_order(
    dutch_wall: TestClient, wikidata: Wikidata, translator: Translator
) -> None:
    seen = {}

    def during() -> None:
        seen.update(queue_status(dutch_wall))

    # The first request goes out before the order was answered, and the page asks then.
    with held(wikidata, during):
        order(dutch_wall)
        until(lambda: seen)
    assert (seen["state"], seen["leads"]) == ("working", "translating")
    assert seen["translating"]["step"] == "sources"
    translator.holds = lambda asked: asked.about == WHOLE
    assert translator.held.wait(10)

    status = queue_status(dutch_wall)

    now = status["translating"]
    assert (now["language"], now["step"], now["is_order"]) == ("nl", "works", True)
    assert (now["works"], now["done"], now["to_do"], now["failed"]) == (3, 0, 3, 0)
    assert now["names"] == now["names_done"] > 0
    busy = {one["title"]: one.get("is_translation") for one in status["busy"]}
    assert busy["De oogst"]
    translator.gate.set()

    status = ended(dutch_wall)

    assert (status["state"], status["leads"]) == ("not-started", "translating")
    assert status["translated"]["works"] == 3
    assert status["translated"]["names"] == now["names"]
    assert {one["is_translated"] for one in status["finished"]} == {True}


def test_after_an_order_the_page_of_a_restarted_artwall_says_the_same(
    dutch_wall: TestClient, opened: Opened
) -> None:
    carried_out(dutch_wall)
    before = ended(dutch_wall)["translated"]
    assert before is not None
    dutch_wall.__exit__(None, None, None)

    with opened() as client:
        assert queue_status(client)["translated"] == before


def test_works_added_after_an_order_are_told_of_second(dutch_wall: TestClient) -> None:
    tell_queue(dutch_wall, "pause")
    order(dutch_wall)
    status = translating_until(dutch_wall, lambda now: now["step"] == "names")
    assert status["leads"] == "translating"

    tell_queue(dutch_wall, "start")

    status = queue_status(dutch_wall)
    assert (status["state"], status["leads"]) == ("paused", "translating")
    # Both are counted apart.
    assert status["counts"]["waiting"] == 1
    assert status["translating"]["works"] == 3


def test_works_chosen_before_an_order_are_told_of_first(dutch_wall: TestClient) -> None:
    tell_queue(dutch_wall, "pause")
    curate_these(dutch_wall, "Bridge")
    order(dutch_wall)

    status = translating_until(dutch_wall, lambda now: now["step"] == "names")

    assert status["leads"] == "curating"
    assert status["translating"]["works"] == 2


def test_while_the_sources_are_asked_it_curates_first(
    dutch_wall: TestClient, wikidata: Wikidata
) -> None:
    """As it does: nothing of the order is its turn yet."""
    tell_queue(dutch_wall, "pause")
    tell_queue(dutch_wall, "start")
    seen = {}
    with held(wikidata, lambda: seen.update(queue_status(dutch_wall))):
        order(dutch_wall)
        until(lambda: seen)

    assert (seen["leads"], seen["translating"]["step"]) == ("curating", "sources")
    assert (
        translating_until(dutch_wall, lambda now: now["step"] == "names")["leads"]
        == "translating"
    )


def test_one_work_that_is_asked_for_is_told_of_only_when_nothing_else_waits(
    dutch_wall: TestClient,
) -> None:
    tell_queue(dutch_wall, "pause")
    ask_for_work(dutch_wall, HARVEST)
    status = translating_until(dutch_wall, lambda now: now["to_do"] == 1)
    assert status["leads"] == "translating"
    now = status["translating"]
    assert (now["is_order"], now["works"], now["language"]) == (False, 0, "nl")

    curate_these(dutch_wall, "Bridge")

    assert queue_status(dutch_wall)["leads"] == "curating"


def test_works_that_are_curated_since_take_the_place_of_what_was_translated(
    dutch_wall: TestClient,
) -> None:
    carried_out(dutch_wall)
    before = ended(dutch_wall)["translated"]
    assert before is not None
    curate_these(dutch_wall, "Bridge")

    status = curated(dutch_wall)

    assert (status["leads"], status["translated"]) == ("curating", None)


def test_one_that_did_not_have_its_turn_takes_no_place(dutch_wall: TestClient) -> None:
    carried_out(dutch_wall)
    before = ended(dutch_wall)["translated"]
    tell_queue(dutch_wall, "pause")
    curate_these(dutch_wall, "Bridge")
    status = queue_status(dutch_wall)
    assert (status["leads"], status["translated"]) == ("curating", None)

    # Nobody is to look at it after all.
    save(dutch_wall, {"title": "De brug"}, BRIDGE)
    tell_queue(dutch_wall, "continue")

    status = queue_until(dutch_wall, lambda now: now["translated"] is not None)
    assert status["translated"] == before


def test_art_that_waited_as_an_order_ended_leaves_it_told(
    dutch_wall: TestClient, opened: Opened
) -> None:
    """Also when it came in while the order ran, and after a restart."""
    tell_queue(dutch_wall, "pause")
    order(dutch_wall)
    translating_until(dutch_wall, lambda now: now["step"] == "names")
    curate_these(dutch_wall, "Quay")
    tell_queue(dutch_wall, "continue")

    status = curated(dutch_wall)

    assert (status["leads"], status["translated"]["works"]) == ("translating", 3)
    dutch_wall.__exit__(None, None, None)
    with opened() as client:
        assert queue_status(client)["translated"] == status["translated"]


def test_only_works_that_got_something_count_as_translated(
    before: TestClient, translator: Translator
) -> None:
    """Of the three, one is hidden, and one is gone before its turn."""
    speak(before, "nl")
    switch_source(before, "Wikidata", on=False)
    tell_queue(before, "pause")
    order(before)
    translating_until(before, lambda now: now["step"] == "names")
    works = {one: detail(before, one)["id"] for one in (MILL, BRIDGE)}
    hidden = before.patch(f"/api/art/{works[MILL]}", json={"kind": "other"})
    assert hidden.status_code == 200, hidden.text
    (before.app.state.settings.art_root / BRIDGE).unlink()  # type: ignore[attr-defined]
    rescan(before)
    tell_queue(before, "continue")

    status = ended(before)

    assert status["translated"]["works"] == 1


def test_an_order_of_which_nothing_was_left_translated_nothing(
    before: TestClient, translator: Translator
) -> None:
    """The tag of the user is no secret, and the model does not give it a name."""
    translator.refuses = {"Swell"}
    speak(before, "nl")
    switch_source(before, "Wikidata", on=False)
    tell_queue(before, "pause")
    order(before)
    translating_until(before, lambda now: now["step"] == "names")
    mark(before, "Art", "other")
    tell_queue(before, "continue")

    status = ended(before)

    assert status["leads"] == "translating"
    assert (status["translated"]["works"], status["translated"]["names"]) == (0, 0)


def test_after_stopping_it_finishes_what_it_was_at(
    dutch_wall: TestClient, translator: Translator
) -> None:
    translator.holds = lambda asked: asked.about == WHOLE
    order(dutch_wall)
    assert translator.held.wait(10)

    stop(dutch_wall)

    status = tell_queue(dutch_wall, "try-again")
    assert (status["state"], status["leads"]) == ("working", "translating")
    now = status["translating"]
    assert (now["language"], now["is_order"], now["to_do"]) == ("nl", False, 0)
    assert all(one["is_translation"] for one in status["busy"])
    translator.gate.set()
    status = queue_until(dutch_wall, lambda now: not now["busy"])
    assert (status["leads"], status["translating"]) == ("curating", None)
    assert status["translated"] is None


@pytest.mark.parametrize("how", ["paused", "lost"])
def test_that_it_stands_still_matters_more_than_what_is_done(
    dutch_wall: TestClient, translator: Translator, how: str
) -> None:
    """Also when that began during the last work."""
    if how == "paused":
        translator.holds = lambda asked: asked.about == WHOLE
        order(dutch_wall)
        assert translator.held.wait(10)
        translating_until(dutch_wall, lambda now: now["step"] == "works")
        tell_queue(dutch_wall, "pause")
        translator.gate.set()
    else:
        translator.is_silent = True
        order(dutch_wall)
    status = queue_until(dutch_wall, lambda now: now["state"] == how)

    assert (status["leads"], status["translated"]) == ("translating", None)


def test_a_pause_after_an_order_is_told_as_any_other(dutch_wall: TestClient) -> None:
    carried_out(dutch_wall)
    told = ended(dutch_wall)["translated"]

    status = tell_queue(dutch_wall, "pause")

    assert (status["state"], status["leads"]) == ("paused", "curating")
    assert status["translated"] is None
    assert tell_queue(dutch_wall, "continue")["translated"] == told


@pytest.mark.parametrize("chosen", [None, "before", "after"])
@pytest.mark.parametrize("asked", [False, True])
@pytest.mark.parametrize("step", ["names", "works"])
def test_what_is_told_of_first_is_what_is_taken_next(
    dutch_wall: TestClient, chosen: str | None, asked: bool, step: str
) -> None:
    """But for one work for which a user asked, which is done soon."""
    tell_queue(dutch_wall, "pause")
    if chosen == "before":
        curate_these(dutch_wall, "Quay")
    order(dutch_wall)
    if chosen == "after":
        curate_these(dutch_wall, "Quay")
    if asked:
        ask_for_work(dutch_wall, MILL)
    translating_until(dutch_wall, lambda now: now["step"] == "names")
    catalog = dutch_wall.app.state.catalog  # type: ignore[attr-defined]
    if step == "works":
        with catalog.connect() as connection:
            connection.execute("UPDATE names_to_translate SET is_done = 1")
    leads = catalog.queue.progress().following.leads

    taken = catalog.queue.take(10)

    mill = detail(dutch_wall, MILL)["id"]
    first = next(
        one
        for one in taken
        if not (asked and isinstance(one, Translating) and one.artwork_id == mill)
    )
    assert leads == ("curating" if isinstance(first, Queued) else "translating")
    # What is busy leads as long as it is.
    assert catalog.queue.progress().following.leads == leads


def test_orders_for_two_languages_are_told_in_their_order(
    dutch_wall: TestClient,
) -> None:
    dutch = Text("Een brug over het water van de stad.", CURATOR)
    give_texts(dutch_wall, "description", BRIDGE, nl=dutch)
    tell_queue(dutch_wall, "pause")
    order(dutch_wall)
    speak(dutch_wall, "en")
    order(dutch_wall, "en")

    status = translating_until(dutch_wall, lambda now: now["step"] == "names")

    now = status["translating"]
    assert (now["language"], now["after_that"]) == ("nl", ["en"])


def test_without_a_model_the_order_that_waits_is_told(
    dutch_wall: TestClient, here: Settings
) -> None:
    tell_queue(dutch_wall, "pause")
    order(dutch_wall)
    translating_until(dutch_wall, lambda now: now["step"] == "names")
    dutch_wall.delete("/api/curator/model").raise_for_status()

    status = queue_until(dutch_wall, lambda now: now["state"] == "no-model")

    assert (status["leads"], status["translating"]["works"]) == ("translating", 3)
    stored(here.data_dir)
    tell_queue(dutch_wall, "continue")
    finished(dutch_wall)


def test_a_model_that_does_not_answer_is_told_and_nothing_is_lost(
    dutch_wall: TestClient, translator: Translator
) -> None:
    translator.is_silent = True
    order(dutch_wall)

    status = queue_until(dutch_wall, lambda now: now["state"] == "lost")

    assert (status["leads"], status["translating"]["failed"]) == ("translating", 0)
    translator.is_silent = False
    tell_queue(dutch_wall, "try-again")
    finished(dutch_wall)
    assert ended(dutch_wall)["untranslated"] == []


def test_stopping_ends_what_is_told(dutch_wall: TestClient) -> None:
    tell_queue(dutch_wall, "pause")
    order(dutch_wall)
    translating_until(dutch_wall, lambda now: now["works"] == 3)

    stop(dutch_wall)

    status = ended(dutch_wall)
    assert (status["leads"], status["translated"]) == ("curating", None)


@pytest.mark.parametrize("breaks", [set(), {"The Bridge"}])
def test_the_share_that_is_done_never_goes_back(
    dutch_wall: TestClient, translator: Translator, breaks: set[str]
) -> None:
    """Also when a work fails, and until the page says that all is done."""
    translator.breaks_on = breaks
    shares = []
    order(dutch_wall)

    def is_over() -> bool:
        status = tell_queue(dutch_wall, "try-again")
        now = status["translating"]
        if now is None:
            return True
        assert status["leads"] == "translating"
        assert now["done"] + now["to_do"] == now["works"] == 3
        shares.append(now["done"])
        return False

    until(is_over, timeout=30)

    assert shares == sorted(shares)
    assert ended(dutch_wall)["translated"]["works"] == 3 - len(breaks)


def test_who_never_ordered_a_translation_is_told_of_none(
    before: TestClient,
) -> None:
    status = queue_status(before)

    assert (status["leads"], status["translating"]) == ("curating", None)
    assert (status["translated"], status["untranslated"]) == (None, [])


def test_the_time_left_is_that_of_translating_alone(
    dutch_wall: TestClient, translator: Translator
) -> None:
    translator.holds = lambda asked: asked.about == WHOLE and "The Bridge" in asked.text
    order(dutch_wall)

    status = translating_until(dutch_wall, lambda now: now["done"] == 2)

    now = status["translating"]
    assert now["seconds_left"] is not None
    assert 0 <= now["seconds_left"] < 60
    # Nothing was curated, so nobody knows how long that takes.
    assert (status["seconds_a_work"], status["seconds_left"]) == (None, None)
    translator.gate.set()
    finished(dutch_wall)


def test_works_that_wait_for_wikiart_let_translating_go_first(
    dutch_wall: TestClient,
) -> None:
    """The Curator goes on with the order meanwhile."""
    tell_queue(dutch_wall, "pause")
    curate_these(dutch_wall, "Bridge")
    order(dutch_wall)
    translating_until(dutch_wall, lambda now: now["step"] == "names")
    catalog = dutch_wall.app.state.catalog  # type: ignore[attr-defined]
    waiting = {detail(dutch_wall, BRIDGE)["id"]}

    assert catalog.queue.progress().following.leads == "curating"
    assert catalog.queue.progress(waiting).following.leads == "translating"
