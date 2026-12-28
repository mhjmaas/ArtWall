"""Renaming, describing, combining, and removing an entry that has a name in each language,
through the API."""

from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path

from fastapi.testclient import TestClient

from artwall.core.config import Settings
from support.client import ClientFactory, rescan
from support.edit_requests import detail, save
from support.files import describe_sunset, make_image
from support.language_requests import speak
from support.list_requests import (
    add,
    change,
    entry,
    lists,
    names,
    remove,
    rename,
    search,
    total,
)

SUNSET, DAWN = "Albums/Sunset_One.jpg", "Albums/Dawn.jpg"
BLUE_RAY = "Albums/Nested/Blue-Ray.png"


def stored(settings: Settings, name: str) -> dict[str, tuple[str, str | None, bool]]:
    """Return the names of the entry that shows this one: each with the language that it
    was made from, and whether it is outdated, which no page shows yet."""
    path = settings.data_dir / "catalog.sqlite3"
    with closing(sqlite3.connect(path)) as connection:
        rows = connection.execute(
            "SELECT part, language, text, made_from, outdated FROM entry_texts"
            " WHERE entry_id = (SELECT id FROM list_entries WHERE name = ?)",
            (name,),
        )
        return {
            f"{part} {language}": (text, made_from, bool(outdated))
            for part, language, text, made_from, outdated in rows
        }


def test_renaming_changes_the_name_in_the_chosen_language_only(
    client: TestClient, settings: Settings, art_root: Path
) -> None:
    """New files with the name from before follow it."""
    save(client, {"tags": ["harbour"]})
    speak(client, "nl")

    found = rename(client, "tags", "haven", "Havens")

    assert entry(found, "tags", "Havens")["count"] == 1
    assert detail(client)["tags"] == ["Havens"]
    speak(client, "en")
    assert detail(client)["tags"] == ["harbour"]
    assert "Havens" not in names(lists(client), "tags")
    later = art_root / "Albums" / "Later.jpg"
    make_image(later, (10, 200, 30))
    later.with_suffix(".json").write_text('{"tags": ["haven"]}', encoding="utf-8")
    rescan(client)
    assert detail(client, "Albums/Later.jpg")["tags"] == ["harbour"]


def test_a_new_name_goes_before_one_that_showed_for_want_of_it(
    client: TestClient,
) -> None:
    """The other name stays, and shows where it is the one to show."""
    add(client, "tags", "Guests")
    speak(client, "nl")
    assert "Guests" in names(lists(client), "tags")

    rename(client, "tags", "Guests", "Gasten")

    assert "Guests" not in names(lists(client), "tags")
    speak(client, "en")
    assert "Guests" in names(lists(client), "tags")


def test_a_name_in_a_language_that_nobody_told_is_the_last_to_show(
    client_factory: ClientFactory, art_root: Path
) -> None:
    describe_sunset(art_root, tags=["Guest picks"])
    with client_factory() as client:
        speak(client, "nl")
        rename(client, "tags", "Guest picks", "Keuze van gasten")
        speak(client, "en")
        assert detail(client)["tags"] == ["Keuze van gasten"]
        assert total(client, tag="guest picks") == 1

        # Nothing shows it any more, so another entry can have it, as an earlier name
        # always could go to another one.
        found = add(client, "tags", "Guest picks")
        assert entry(found, "tags", "Guest picks")["count"] == 0
        save(client, {"tags": ["Guest picks"]}, DAWN)
        assert detail(client)["tags"] == ["Keuze van gasten"]


def test_what_belongs_there_is_said_and_emptied_in_one_language(
    client: TestClient,
) -> None:
    english = entry(lists(client), "tags", "harbour")["description"]
    speak(client, "nl")

    found = change(client, "tags", name="haven", description="Boten aan de kade.")
    assert entry(found, "tags", "haven")["description"] == "Boten aan de kade."
    found = change(client, "tags", name="haven", description="")
    assert entry(found, "tags", "haven")["description"] == ""
    speak(client, "en")
    assert entry(lists(client), "tags", "harbour")["description"] == english

    # One that was emptied in English is not empty in Dutch, and one that was only said
    # in English shows there too.
    change(client, "tags", name="evening", description="")
    add(client, "tags", "Kites")
    change(client, "tags", name="Kites", description="In the air.")
    speak(client, "nl")
    found = lists(client)
    assert entry(found, "tags", "avond")["description"].startswith("Schemering")
    assert entry(found, "tags", "Kites")["description"] == "In the air."


def test_a_translation_is_outdated_once_its_original_changes(
    client: TestClient, settings: Settings
) -> None:
    """But never what a user typed, and not when the translation changes."""
    speak(client, "nl")
    rename(client, "tags", "avond", "Avonden")
    speak(client, "en")
    assert not stored(settings, "evening")["name en"][2]

    rename(client, "tags", "evening", "Dusk")
    rename(client, "tags", "harbour", "Ports")
    change(client, "tags", name="Ports", description="Ships.")

    assert stored(settings, "Dusk")["name nl"] == ("Avonden", None, False)
    ports = stored(settings, "Ports")
    assert ports["name nl"] == ("haven", "en", True)
    assert ports["sentence nl"][1:] == ("en", True)
    assert ports["name en"] == ("Ports", None, False)
    # It still shows.
    speak(client, "nl")
    assert {"haven", "Avonden"} <= set(names(lists(client), "tags"))


def test_combining_takes_over_only_what_is_lacking(client: TestClient) -> None:
    """Every name of the one that goes still leads to the one that stays."""
    save(client, {"tags": ["harbour"]})
    save(client, {"tags": ["Quays"]}, BLUE_RAY)
    change(client, "tags", name="Quays", description="Stone.")
    search(client, "Water", tags=["harbour"])

    found = rename(client, "tags", "harbour", "Quays", combine=True)

    assert entry(found, "tags", "Quays")["description"] == "Stone."
    speak(client, "nl")
    found = lists(client)
    haven = entry(found, "tags", "haven")
    assert (haven["count"], haven["searches"]) == (2, 1)
    assert haven["description"].startswith("Schepen")
    assert detail(client)["tags"] == ["haven"]
    assert total(client, tag="Quays") == total(client, tag="haven") == 2


def test_removing_takes_it_away_in_every_language(
    client: TestClient, art_root: Path
) -> None:
    save(client, {"tags": ["harbour", "winter"]})
    speak(client, "nl")

    # By a name that does not show, as an open page of before a switch has it.
    found = remove(client, "tags", "harbour")

    assert "haven" not in names(found, "tags")
    later = art_root / "Albums" / "Later.jpg"
    make_image(later, (10, 200, 30))
    later.with_suffix(".json").write_text(
        '{"tags": ["haven", "harbour", "sneeuw"]}', encoding="utf-8"
    )
    rescan(client)
    assert detail(client, "Albums/Later.jpg")["tags"] == ["sneeuw"]
    speak(client, "en")
    assert detail(client)["tags"] == ["winter"]
    assert "harbour" not in names(lists(client), "tags")


def test_bringing_back_adds_only_what_the_list_has_no_name_of(
    client: TestClient,
) -> None:
    remove(client, "tags", "harbour")
    remove(client, "tags", "evening")
    add(client, "tags", "haven")

    found = client.post("/api/lists/starter").json()

    assert "harbour" not in names(found, "tags")
    assert "evening" in names(found, "tags")
    speak(client, "nl")
    found = lists(client)
    assert names(found, "tags").count("haven") == 1
    assert entry(found, "tags", "avond")["description"].startswith("Schemering")
