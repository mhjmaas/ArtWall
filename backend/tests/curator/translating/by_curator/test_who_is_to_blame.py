"""One text or name on which the model always breaks, beside a model that is away. The
first ends as failed, and the second is waited for."""

from __future__ import annotations

import threading

import pytest
from fastapi.testclient import TestClient

from artwall.core.config import Settings
from support.curator_runs import stored
from support.edit_requests import detail
from support.many_translations import carried_out, tag
from support.queue_requests import ask as tell_queue
from support.queue_requests import queue_until
from support.translating import (
    BRIDGE,
    HARVEST,
    MILL,
    QUAY,
    done_without_minutes,
    order,
    shown,
    translations,
    until,
)
from support.translator import WHOLE, Asked, Translator

BRIDGE_WORDS, MILL_WORDS = (
    "The painting shows The Bridge",
    "The painting shows The Mill",
)
"""The first and the last work of the order."""


@pytest.fixture(params=[1, 2], ids=["one at a time", "two at once"])
def at_once(
    dutch_wall: TestClient, here: Settings, request: pytest.FixtureRequest
) -> int:
    stored(here.data_dir, at_once=request.param)
    return int(request.param)


@pytest.fixture(params=["error", "timeout"])
def always_breaks(translator: Translator, request: pytest.FixtureRequest) -> Translator:
    if request.param == "timeout":
        translator.fails_by = TimeoutError("Too slow")
    return translator


def heard_of_an_absent_model(client: TestClient) -> bool:
    [now] = translations(client)["orders"] or [{"curator_waits_for": None}]
    queue = client.get("/api/curator/queue").json()
    return now["curator_waits_for"] is not None or queue["state"] == "lost"


@pytest.mark.usefixtures("at_once")
@pytest.mark.parametrize("words", [BRIDGE_WORDS, MILL_WORDS])
def test_a_work_that_always_breaks_it_ends_as_failed(
    dutch_wall: TestClient, always_breaks: Translator, words: str
) -> None:
    """Also the last one of all, and without a pause of the queue."""
    always_breaks.breaks_on = {words}
    order(dutch_wall)
    seen = [heard_of_an_absent_model(dutch_wall)]

    def done() -> bool:
        seen.append(heard_of_an_absent_model(dutch_wall))
        return not translations(dutch_wall)["orders"]

    until(done)

    assert not any(seen)
    assert translations(dutch_wall)["works_lacking"] == 1
    assert sum(words in one.text for one in always_breaks.asked) == 3
    assert always_breaks.asked_whether_there == 3
    assert shown(dutch_wall, HARVEST)[0] == "De oogst"
    assert tag(dutch_wall, "Swellje")


@pytest.mark.usefixtures("at_once")
def test_a_name_that_always_breaks_it_holds_up_no_work(
    dutch_wall: TestClient, always_breaks: Translator
) -> None:
    always_breaks.breaks_on = {"Swell"}

    told = carried_out(dutch_wall)

    assert (told["works_lacking"], told["names_lacking"]) == (0, 1)
    assert shown(dutch_wall, MILL)[0] == "The Millje"
    assert always_breaks.asked_whether_there == 3


@pytest.mark.usefixtures("at_once")
def test_new_art_is_curated_beside_a_work_that_always_breaks_it(
    dutch_wall: TestClient, always_breaks: Translator
) -> None:
    always_breaks.breaks_on = {BRIDGE_WORDS, MILL_WORDS}
    order(dutch_wall)

    dutch_wall.post("/api/curator/queue/start").raise_for_status()

    # The model gives up on it too, but it had its turn.
    until(lambda: detail(dutch_wall, QUAY)["curation_status"] != "waiting")
    until(lambda: not translations(dutch_wall)["orders"])


@pytest.mark.usefixtures("at_once")
@pytest.mark.parametrize("step", ["names", WHOLE])
def test_an_outage_of_any_length_costs_no_try(
    dutch_wall: TestClient, translator: Translator, step: str
) -> None:
    def leaves(asked: Asked) -> None:
        if asked.about == step:
            translator.is_silent = True
            translator.before = lambda _: None

    translator.before = leaves
    order(dutch_wall)
    queue_until(dutch_wall, lambda now: now["state"] == "lost")
    asked = len(translator.asked)
    for _ in range(6):
        times = translator.asked_whether_there
        until(
            lambda times=times: (
                tell_queue(dutch_wall, "try-again")
                and translator.asked_whether_there > times
            )
        )
    [now] = translations(dutch_wall)["orders"]
    assert now["curator_waits_for"] == "no-answer"
    # Nothing of the collection is sent while it is away.
    assert len(translator.asked) <= asked + 1
    translator.is_silent = False

    told = done_without_minutes(dutch_wall)

    assert (told["works_lacking"], told["names_lacking"]) == (0, 0)
    assert tries_of(dutch_wall) == set()


def tries_of(client: TestClient) -> set[int]:
    """Return the failed tries of all that waits."""
    catalog = client.app.state.catalog  # type: ignore[attr-defined]
    with catalog.connect() as connection:
        return {
            tries
            for table in ("translation_queue", "names_to_translate")
            for (tries,) in connection.execute(f"SELECT tries FROM {table}")
        }


@pytest.mark.usefixtures("at_once")
def test_an_outage_leaves_every_try(
    dutch_wall: TestClient, translator: Translator
) -> None:
    translator.is_silent = True
    order(dutch_wall)
    queue_until(dutch_wall, lambda now: now["state"] == "lost")
    for _ in range(4):
        tell_queue(dutch_wall, "try-again")

    assert tries_of(dutch_wall) == {0}


@pytest.mark.usefixtures("at_once")
def test_a_text_that_keeps_a_slow_model_busy_ends_as_failed_too(
    dutch_wall: TestClient, translator: Translator
) -> None:
    """The tiny question has no answer right after it, but has one after the wait."""
    translator.breaks_on = {MILL_WORDS}
    translator.fails_by = TimeoutError("Too slow")
    translator.stays_busy = True
    order(dutch_wall)

    told = done_without_minutes(dutch_wall)

    assert told["works_lacking"] == 1
    # Once before it is known to be to blame, and then for each try.
    assert sum(MILL_WORDS in one.text for one in translator.asked) == 4
    assert shown(dutch_wall, BRIDGE)[0] == "The Bridgeje"


def test_the_tiny_question_is_only_asked_when_something_fails(
    dutch_wall: TestClient, translator: Translator
) -> None:
    carried_out(dutch_wall)

    assert translator.asked_whether_there == 0


def test_a_work_that_ends_while_the_model_seems_away_has_it_asked(
    dutch_wall: TestClient, here: Settings, translator: Translator
) -> None:
    """The page then says no longer that it does not answer."""
    stored(here.data_dir, at_once=2)
    release = threading.Event()
    translator.breaks_on = {MILL_WORDS}
    translator.stays_busy = True

    def wait(asked: Asked) -> None:
        if BRIDGE_WORDS in asked.text:
            release.wait(10)

    translator.before = wait
    order(dutch_wall)
    queue_until(dutch_wall, lambda now: now["state"] == "lost")

    release.set()

    queue_until(dutch_wall, lambda now: now["state"] != "lost")
    done_without_minutes(dutch_wall)
