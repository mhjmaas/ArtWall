"""The names of artists and lists, many in one task, before the works of an order."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from artwall.artworks.origins import USER
from artwall.artworks.texts import Text
from artwall.catalog.lists.texts import EntryTexts, add_texts, read_texts
from artwall.catalog.translating import names_queue
from support.artist_names import catalog_of
from support.edit_requests import detail, save
from support.language_requests import speak
from support.list_requests import id_of, lists, names
from support.many_translations import carried_out, tag
from support.translating import (
    BRIDGE,
    HARVEST,
    MILL,
    QUAY,
    done_without_minutes,
    order,
    translations,
    until,
)
from support.translator import Translator


@pytest.fixture
def many(before: TestClient) -> list[str]:
    """Thirty more tags of the user, in an Artwall that is in Dutch since."""
    found = [f"Wave {number}" for number in range(30)]
    for one in found:
        before.post("/api/lists/tags", json={"name": one}).raise_for_status()
    speak(before, "nl")
    return found


def test_they_are_divided_over_tasks_and_each_is_asked_for_once(
    client: TestClient, many: list[str], translator: Translator
) -> None:
    carried_out(client)

    shown = names(lists(client), "tags")
    assert {f"{one}je" for one in many} <= set(shown)
    asked = translator.names_asked()
    assert len(asked) == len(set(asked))
    assert max(len(one.names) for one in translator.asked) == 20
    # Artists have a task of their own.
    of_artists = [
        one.names for one in translator.asked if "Hieronymus Bosch" in one.names
    ]
    assert of_artists == [["Hieronymus Bosch"]]


def test_one_that_the_model_never_gives_costs_the_others_nothing(
    client: TestClient, many: list[str], translator: Translator
) -> None:
    """It is asked for three times, in ever smaller tasks, and not with its works
    again. The order ends, and it can be ordered again."""
    speak(client, "en")
    save(client, {"tags": [many[3]]}, MILL)
    save(client, {"tags": [many[3]]}, BRIDGE)
    speak(client, "nl")
    translator.refuses = {many[3]}

    told = carried_out(client)

    assert (told["works_lacking"], told["names_lacking"]) == (0, 1)
    assert told["is_offered"]
    tasks = [one for one in translator.asked if many[3] in one.names]
    # In each task the model hears once more what is refused.
    assert len({len(one.names) for one in tasks}) == 2
    assert len(tasks) == 6
    assert {f"{one}je" for one in many if one != many[3]} <= set(
        names(lists(client), "tags")
    )
    translator.refuses = set()
    assert carried_out(client)["names_lacking"] == 0


def test_a_task_that_breaks_on_one_costs_the_others_nothing(
    client: TestClient, many: list[str], translator: Translator
) -> None:
    translator.breaks_on = {many[3]}

    order(client)
    told = done_without_minutes(client)

    # At most those that are asked for together with it for the last time.
    assert told["names_lacking"] == 1
    assert told["orders"] == []


def test_artists_and_entries_that_get_the_same_name_stay_two(
    before: TestClient, translator: Translator
) -> None:
    """Nobody said that they are one."""
    before.post("/api/lists/tags", json={"name": "Surge"}).raise_for_status()
    save(before, {"artist": "Jan Bos"}, HARVEST)
    speak(before, "nl")
    before.post("/api/lists/tags", json={"name": "Deining"}).raise_for_status()
    translator.called = {
        "Swell": "Deining",
        "Surge": "Deining",
        "Jan Bos": "Jeroen Bosch",
        "Hieronymus Bosch": "Jeroen Bosch",
    }

    carried_out(before)

    assert names(lists(before), "tags").count("Deining") == 3
    ours = [one for one in lists(before)["tags"] if one["name"] == "Deining"]
    # It only suggests that.
    assert sum(one["combine_into"] is not None for one in ours) == 2
    works = [detail(before, one)["artist"] for one in (HARVEST, QUAY)]
    assert len(set(works)) == 2
    speak(before, "en")
    assert {"Swell", "Surge"} <= set(names(lists(before), "tags"))
    works = [detail(before, one)["artist"] for one in (HARVEST, QUAY)]
    assert works == ["Jan Bos", "Hieronymus Bosch"]


def test_a_sentence_that_a_user_typed_or_cleared_stays(
    dutch_wall: TestClient, translator: Translator
) -> None:
    """The name is still translated."""
    entry_id = id_of(dutch_wall, "tags", "Swell")
    mine = {"id": entry_id, "description": "Mijn woorden.", "language": "nl"}

    def edit(_: object) -> None:
        translator.before = lambda _: None
        dutch_wall.patch("/api/lists/tags", json=mine).raise_for_status()

    translator.before = edit
    carried_out(dutch_wall)
    assert tag(dutch_wall, "Swellje")["description"] == "Mijn woorden."

    cleared = {**mine, "description": ""}
    dutch_wall.patch("/api/lists/tags", json=cleared).raise_for_status()
    translator.asked.clear()

    carried_out(dutch_wall)

    assert translator.asked == []
    assert not translations(dutch_wall)["is_offered"]


def test_a_sentence_alone_is_asked_for_with_the_name_that_is_there(
    before: TestClient, translator: Translator
) -> None:
    speak(before, "nl")
    entry_id = id_of(before, "tags", "Swell")
    renamed = {"id": entry_id, "to": "Golven", "language": "nl"}
    before.post("/api/lists/tags/rename", json=renamed).raise_for_status()

    carried_out(before)

    asked = next(one for one in translator.asked if "Golven" in one.text)
    assert (asked.names, '"called": "Golven"' in asked.text) == ([], True)
    assert tag(before, "Golven")["description_language"] is None


def test_what_the_name_of_an_unknown_language_is_in_is_kept(
    before: TestClient,
) -> None:
    entry_id = id_of(before, "tags", "Swell")
    with catalog_of(before) as connection:
        texts = read_texts(connection, [entry_id])[entry_id]
        connection.execute("DELETE FROM entry_texts WHERE entry_id = ?", (entry_id,))
        names_now = {"und": Text("Swell", USER)}
        add_texts(connection, entry_id, EntryTexts(names_now, texts.sentences))
    speak(before, "nl")

    carried_out(before)

    with catalog_of(before) as connection:
        known = read_texts(connection, [entry_id])[entry_id].names
    assert {one: text.text for one, text in known.items()} == {
        "en": "Swell",
        "nl": "Swellje",
    }


def test_thousands_are_taken_in_parts_of_one_kind(
    client: TestClient, many: list[str], translator: Translator
) -> None:
    """With several tasks at once, no two have the same names."""
    client.put("/api/curator/model", json={"at_once": 3})
    translator.holds = lambda asked: asked.about == "names"
    order(client)
    until(lambda: translator.held.is_set())
    translator.gate.set()
    until(lambda: not translations(client)["orders"])

    asked = translator.names_asked()
    assert sorted(asked) == sorted(set(asked))
    assert names_queue.MOST_TRIES == 3
