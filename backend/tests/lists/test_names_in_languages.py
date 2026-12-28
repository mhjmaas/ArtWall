"""The names and sentences that an entry of the lists has in each language, through the
API: what shows, what a name means, and what changes one of them."""

from __future__ import annotations

import shutil
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.artworks.origins import Origin
from artwall.catalog.curation import Curation, Suggested
from artwall.core.codes import told
from artwall.core.config import Settings
from support.client import ClientFactory, rescan
from support.edit_requests import USER, detail, save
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
    saved_search,
    search,
)

SUNSET, DAWN = "Albums/Sunset_One.jpg", "Albums/Dawn.jpg"
BLUE_RAY = "Albums/Nested/Blue-Ray.png"


def total(client: TestClient, **filters: str) -> int:
    count: int = client.get("/api/art", params=filters).json()["total"]
    return count


def curate(client: TestClient, path: str, **found: Any) -> dict[str, Any]:
    """Let the Curator save something for a work, and return the work."""
    mark = {"folder": "Albums", "kind": "art"}
    assert client.put("/api/folders/mark", json=mark).status_code == 200
    curation = Curation("curated", "Found it.", **found)
    catalog = client.app.state.catalog  # type: ignore[attr-defined]
    catalog.save_curation(detail(client, path)["id"], curation)
    return detail(client, path)


def by_curator(*tags: str) -> dict[str, Origin]:
    return {name: Origin("curator") for name in tags}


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


def test_the_lists_follow_the_language_and_back(client: TestClient) -> None:
    """With the same counts, switches, and works, and sorted by what they show."""
    save(client, {"tags": ["harbour", "Picnics"], "style": "Baroque"})
    change(client, "tags", name="harbour", curator_may_use=False)
    english = lists(client)

    speak(client, "nl")

    found = lists(client)
    haven = entry(found, "tags", "haven")
    assert haven["description"] == "Schepen aan een kade, een haven of een havenstad."
    assert (haven["count"], haven["curator_may_use"]) == (1, False)
    assert entry(found, "styles", "Barok")["count"] == 1
    for list_name in ("styles", "tags"):
        assert names(found, list_name) == sorted(
            names(found, list_name), key=lambda name: name.lower()
        )
        assert len(found[list_name]) == len(english[list_name])
    work = detail(client)
    assert (work["tags"], work["style"]) == (["haven", "Picnics"], "Barok")
    assert work["origins"]["tags"] == {"haven": USER, "Picnics": USER}

    speak(client, "en")
    assert lists(client) == english


def test_a_name_in_a_form_is_understood_in_any_language(client: TestClient) -> None:
    """As in a draft from before a switch. It is no other tag then."""
    speak(client, "nl")

    save(client, {"tags": ["Harbour", "landschap"], "style": "baroque"})

    work = detail(client)
    assert (work["tags"], work["style"]) == (["haven", "landschap"], "Barok")
    save(client, {"tags": ["landscape", "harbour", "haven"]})
    assert detail(client)["tags"] == ["landschap", "haven"]
    response = client.post("/api/lists/tags", json={"name": "harbour"})
    assert response.json()["detail"] == told("tag-exists", name="haven")


def test_a_keyword_of_a_new_file_is_understood_in_any_language(
    client_factory: ClientFactory, art_root: Path
) -> None:
    """A new name is in a language that nobody told, so it shows in each."""
    describe_sunset(art_root, tags=["harbour", "Guest picks"])
    with client_factory() as client:
        speak(client, "nl")
        assert detail(client)["tags"] == ["haven", "Guest picks"]

        picture = art_root / "Albums" / "Later.jpg"
        make_image(picture, (10, 200, 30))
        picture.with_suffix(".json").write_text(
            '{"tags": ["Harbour", "winter", "Haven", "guest picks"]}', encoding="utf-8"
        )
        rescan(client)

        later = detail(client, "Albums/Later.jpg")
        assert later["tags"] == ["haven", "winter", "Guest picks"]
        assert entry(lists(client), "tags", "haven")["count"] == 2


def test_a_tag_that_was_taken_off_stays_off_under_all_of_its_names(
    client: TestClient, art_root: Path
) -> None:
    save(client, {"tags": ["harbour", "winter"]})
    save(client, {"tags": ["winter"]})

    speak(client, "nl")
    assert detail(client)["removed_tags"] == ["haven"]
    # The Curator read the lists before the switch.
    assert curate(client, SUNSET, tags=by_curator("harbour"))["tags"] == ["winter"]
    assert curate(client, SUNSET, tags=by_curator("haven", "snow"))["tags"] == [
        "winter",
        "sneeuw",
    ]
    rename(client, "tags", "haven", "Havens")
    make_image(art_root / "Albums" / "Sunset_One.jpg", (1, 2, 3))
    rescan(client)
    speak(client, "en")
    assert curate(client, SUNSET, tags=by_curator("harbour"))["removed_tags"] == [
        "harbour"
    ]

    # Also when it leaves the list, and comes back.
    remove(client, "tags", "harbour")
    client.post("/api/lists/starter").raise_for_status()
    speak(client, "nl")
    after = curate(client, SUNSET, tags=by_curator("haven"))
    assert "haven" not in after["tags"]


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


def test_what_the_curator_suggests_is_understood_and_kept_in_the_language(
    client: TestClient,
) -> None:
    speak(client, "nl")
    for name in ("harbour", "vuurtoren"):
        curate(
            client, DAWN, suggestions=(Suggested("tag", name, "Een baken aan zee."),)
        )
    waiting = client.get("/api/lists/proposal").json()["suggestions"]["tags"]
    assert [one["name"] for one in waiting] == ["vuurtoren"]

    client.post(
        "/api/lists/suggestions/tags", json={"name": "vuurtoren"}
    ).raise_for_status()

    assert detail(client, DAWN)["tags"] == ["vuurtoren"]
    found = rename(client, "tags", "vuurtoren", "Vuurtorens")
    assert "vuurtoren" not in names(found, "tags")


def test_filters_and_saved_searches_find_the_same_in_every_language(
    client: TestClient,
) -> None:
    save(client, {"tags": ["harbour"], "style": "Baroque"})
    search(client, "Water", tags=["harbour"], styles=["Baroque"])
    speak(client, "nl")

    assert total(client, tag="harbour") == total(client, tag="haven") == 1
    assert total(client, style="Baroque") == total(client, style="Barok") == 1
    assert total(client, collection="saved-search:Water") == 1
    water = saved_search(client, "Water")
    assert (water["tags"], water["styles"]) == (["haven"], ["Barok"])
    speak(client, "en")
    assert total(client, tag="haven", style="Barok") == 1


@pytest.fixture
def twins(client: TestClient) -> TestClient:
    """Two tags that are both "haven" in Dutch: a user's own was called so before, and
    the starter entry got that name later."""
    rename(client, "tags", "harbour", "dock")
    speak(client, "nl")
    rename(client, "tags", "haven", "kade")
    add(client, "tags", "haven")
    speak(client, "en")
    rename(client, "tags", "haven", "Our harbour")
    save(client, {"tags": ["dock"]})
    save(client, {"tags": ["Our harbour"]}, DAWN)
    save(client, {"tags": ["dock", "Our harbour"]}, BLUE_RAY)
    search(client, "Docks", tags=["dock"])
    search(client, "Ours", tags=["Our harbour"])
    path = client.app.state.settings.data_dir / "catalog.sqlite3"  # type: ignore
    with closing(sqlite3.connect(path)) as connection:
        # What only a translation can do.
        connection.execute(
            "UPDATE entry_texts SET text = 'haven', name_key = 'haven'"
            " WHERE text = 'kade'"
        )
        connection.commit()
    return client


def test_two_entries_of_one_name_never_change_places(
    twins: TestClient, art_root: Path
) -> None:
    """Whatever happens to a work, or to a saved search, while both have one name."""
    client = twins
    speak(client, "nl")
    assert names(lists(client), "tags").count("haven") == 2
    assert [detail(client, path)["tags"] for path in (SUNSET, DAWN, BLUE_RAY)] == [
        ["haven"]
    ] * 3
    for path in (SUNSET, DAWN, BLUE_RAY):
        save(client, {"title": "Aan het water", "tags": ["haven", "winter"]}, path)
    curate(client, DAWN, tags=by_curator("snow"))
    # Away and back, and a file that changes.
    away = art_root / DAWN
    shutil.move(away, art_root.parent / "Dawn.jpg")
    rescan(client)
    shutil.move(art_root.parent / "Dawn.jpg", away)
    make_image(art_root / SUNSET, (4, 5, 6))
    rescan(client)
    for name in ("Docks", "Ours"):
        kept = {**saved_search(client, name), "query": "water"}
        response = client.put(f"/api/saved-searches/{name}", json=kept)
        assert response.status_code == 200, response.text
    finds = {
        name: total(client, collection=f"saved-search:{name}")
        for name in ("Docks", "Ours")
    }
    assert finds == {"Docks": 2, "Ours": 2}

    speak(client, "en")

    assert detail(client)["tags"] == ["dock", "winter"]
    assert detail(client, DAWN)["tags"] == ["Our harbour", "winter", "snow"]
    assert detail(client, BLUE_RAY)["tags"] == ["dock", "Our harbour", "winter"]
    assert saved_search(client, "Ours")["tags"] == ["Our harbour"]
    assert saved_search(client, "Docks")["tags"] == ["dock"]


def test_a_work_can_lose_two_entries_of_one_name_and_get_its_own_back(
    twins: TestClient,
) -> None:
    client = twins
    speak(client, "nl")
    save(client, {"tags": ["winter"]}, BLUE_RAY)
    save(client, {"tags": []}, DAWN)
    save(client, {"tags": ["haven"]}, DAWN)

    speak(client, "en")

    assert detail(client, BLUE_RAY)["tags"] == ["winter"]
    assert sorted(detail(client, BLUE_RAY)["removed_tags"]) == ["Our harbour", "dock"]
    assert detail(client, DAWN)["tags"] == ["Our harbour"]


def test_two_entries_of_one_name_are_two_groups(twins: TestClient) -> None:
    speak(twins, "nl")
    groups = twins.get("/api/art/sections", params={"group": "tag"}).json()["sections"]
    both = [one for one in groups if one["name"] == "haven"]
    assert [one["count"] for one in both] == [2, 2]
    assert len({one["key"] for one in both}) == 2
    options = twins.get("/api/art/options").json()["tags"]
    assert [one["count"] for one in options if one["name"] == "haven"] == [2, 2]
