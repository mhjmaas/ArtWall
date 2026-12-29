"""What the page is told to offer after a switch, with a model."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.catalog.saving.curation import Curation, Suggested
from artwall.core.config import Settings
from artwall.curator.queue.pace import Pace
from support.curator_runs import stored
from support.language_requests import speak
from support.list_requests import add, id_of
from support.many_translations import carried_out
from support.proposing import waiting
from support.translating import HARVEST, finished, order, save_found, stop, translations


def offer(client: TestClient) -> dict[str, Any]:
    told = translations(client)
    names = ("is_offered", "works_lacking", "names_lacking", "has_model", "seconds")
    return {name: told[name] for name in names}


def test_the_time_is_a_quarter_of_that_of_curating(
    dutch_wall: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Until works were translated. Without a measurement, nobody knows."""
    assert offer(dutch_wall) == {
        "is_offered": True,
        "works_lacking": 3,
        "names_lacking": 1,
        "has_model": True,
        "seconds": None,
    }
    paces: list[Pace] = []

    def seconds(self: Pace) -> float | None:
        if self not in paces:
            paces.append(self)
        return None if paces.index(self) == 0 else 40.0

    monkeypatch.setattr(Pace, "seconds_a_work", seconds)
    # First that of translating is asked for, which has none yet.
    assert offer(dutch_wall)["seconds"] == 30

    monkeypatch.setattr(Pace, "seconds_a_work", lambda _: 8.0)
    assert offer(dutch_wall)["seconds"] == 24


def test_translating_has_a_pace_of_its_own_after_works_were_translated(
    dutch_wall: TestClient,
) -> None:
    carried_out(dutch_wall)
    speak(dutch_wall, "en")
    add(dutch_wall, "tags", "Foam")
    speak(dutch_wall, "nl")

    # No works are lacking, so it takes no time.
    told = offer(dutch_wall)
    assert (told["works_lacking"], told["seconds"]) == (0, 0)


def test_a_model_that_comes_later_is_offered_the_rest(
    dutch_wall: TestClient, here: Settings
) -> None:
    dutch_wall.delete("/api/curator/model").raise_for_status()
    told = translations(dutch_wall)
    assert (told["has_model"], told["can_do_the_rest"]) == (False, False)
    order(dutch_wall)
    assert not translations(dutch_wall)["can_do_the_rest"]
    finished(dutch_wall)
    assert not translations(dutch_wall)["can_do_the_rest"]

    stored(here.data_dir)

    told = translations(dutch_wall)
    assert (told["can_do_the_rest"], told["is_offered"]) == (True, True)
    carried_out(dutch_wall)
    told = translations(dutch_wall)
    assert (told["can_do_the_rest"], told["is_offered"]) == (False, False)


def test_who_had_a_model_all_along_is_not_told_of_the_rest(
    dutch_wall: TestClient,
) -> None:
    order(dutch_wall)
    stop(dutch_wall)

    told = translations(dutch_wall)

    assert told["is_offered"]
    assert not told["can_do_the_rest"]


@pytest.fixture
def with_suggestions(before: TestClient) -> TestClient:
    """The Curator suggested clouds, and proposed waves for the lists."""
    clouds = Suggested("tag", "Clouds", "Any sky with many clouds in it.")
    found = Curation("curated", "Found it.", suggestions=(clouds,))
    save_found(before, HARVEST, found)
    waiting(before, tags=["Waves"])
    speak(before, "nl")
    return before


def test_the_names_are_counted_again_after_a_suggestion_is_dismissed(
    with_suggestions: TestClient,
) -> None:
    before = offer(with_suggestions)["names_lacking"]

    with_suggestions.delete(
        "/api/lists/suggestions/tags", params={"name": "Clouds"}
    ).raise_for_status()

    assert offer(with_suggestions)["names_lacking"] == before - 1


def test_the_names_are_counted_again_after_a_proposal(
    with_suggestions: TestClient,
) -> None:
    """Also when the Curator makes another one."""
    before = offer(with_suggestions)["names_lacking"]

    with_suggestions.delete("/api/lists/proposal").raise_for_status()
    assert offer(with_suggestions)["names_lacking"] == before - 1

    waiting(with_suggestions, tags=["Waves", "Surf"])
    assert offer(with_suggestions)["names_lacking"] == before + 1


def test_the_names_are_counted_again_after_a_sentence_changes(
    with_suggestions: TestClient,
) -> None:
    """Which open walls need not hear of."""
    entry_id = id_of(with_suggestions, "tags", "Swell")
    before = offer(with_suggestions)["names_lacking"]
    in_dutch = {"id": entry_id, "to": "Deining", "language": "nl"}
    with_suggestions.post("/api/lists/tags/rename", json=in_dutch).raise_for_status()
    assert offer(with_suggestions)["names_lacking"] == before

    told = {"id": entry_id, "description": "De zee.", "language": "nl"}
    with_suggestions.patch("/api/lists/tags", json=told).raise_for_status()

    assert offer(with_suggestions)["names_lacking"] == before - 1
