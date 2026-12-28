"""The names and sentences that an entry of the lists has in each language, through the
API: what shows, and what a name means."""

from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from artwall.artworks.origins import USER as FROM_USER
from artwall.artworks.texts import Text
from artwall.catalog.lists.ids import find_entries, insert_entry
from artwall.catalog.lists.shown import by_any_name
from artwall.catalog.lists.texts import EntryTexts
from artwall.catalog.saving.curation import Suggested
from artwall.core.codes import told
from support.artist_names import catalog_of
from support.client import ClientFactory, rescan
from support.edit_requests import USER, detail, save
from support.files import describe_sunset, make_image
from support.language_requests import speak
from support.list_requests import (
    add,
    alphabetical,
    by_curator,
    change,
    curate,
    entry,
    id_of,
    lists,
    names,
    remove,
    rename,
    saved_search,
    search,
    total,
)

SUNSET, DAWN = "Albums/Sunset_One.jpg", "Albums/Dawn.jpg"
BLUE_RAY = "Albums/Nested/Blue-Ray.png"


def test_the_lists_follow_the_language_and_back(client: TestClient) -> None:
    """With the same counts, switches, and works, and sorted by what they show."""
    save(client, {"tags": ["harbour", "Picnics"], "style": "Baroque"})
    change(client, "tags", "harbour", curator_may_use=False)
    english = lists(client)

    speak(client, "nl")

    found = lists(client)
    haven = entry(found, "tags", "haven")
    assert haven["description"] == "Schepen aan een kade, een haven of een havenstad."
    assert (haven["count"], haven["curator_may_use"]) == (1, False)
    assert entry(found, "styles", "Barok")["count"] == 1
    for list_name in ("styles", "tags"):
        assert names(found, list_name) == alphabetical(names(found, list_name))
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
    response = client.post("/api/lists/tags", json={"name": "HAVEN"})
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


def test_suggestions_of_the_curator_have_the_order_of_the_lists(
    client: TestClient,
) -> None:
    for name in ("zebras", "étude 10", "etude 9"):
        curate(client, DAWN, suggestions=(Suggested("tag", name, "A word."),))
    waiting = client.get("/api/lists/proposal").json()["suggestions"]["tags"]
    assert [one["name"] for one in waiting] == ["etude 9", "étude 10", "zebras"]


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


def test_a_name_that_nobody_sees_never_stands_in_the_way(client: TestClient) -> None:
    """Whoever adds or renames in Settings sees the list. The new entry goes first then,
    because it shows the name."""
    save(client, {"tags": ["flowers"]})
    found = add(client, "tags", "bloemen")
    assert {"flowers", "bloemen"} <= set(names(found, "tags"))
    rename(client, "tags", "winter", "haven")

    save(client, {"tags": ["bloemen", "haven"]}, DAWN)

    assert detail(client, DAWN)["tags"] == ["bloemen", "haven"]
    assert total(client, tag="flowers") == total(client, tag="bloemen") == 1
    assert entry(lists(client), "tags", "harbour")["count"] == 0


def test_the_curator_is_checked_against_the_entry_that_is_saved(
    client: TestClient,
) -> None:
    """Of two that a name can mean, the one that has it in the chosen language."""
    add(client, "tags", "beer")
    add(client, "tags", "bear")
    drink, bear = (id_of(client, "tags", name) for name in ("beer", "bear"))
    speak(client, "nl")
    rename(client, "tags", "bear", "een beer")
    settings = client.app.state.settings  # type: ignore[attr-defined]
    with closing(sqlite3.connect(settings.data_dir / "catalog.sqlite3")) as connection:
        # What only a translation can do while the other one shows its name.
        connection.execute(
            "UPDATE entry_texts SET text = 'beer', name_key = 'beer'"
            " WHERE text = 'een beer'"
        )
        connection.execute(
            "UPDATE list_entries SET name = 'beer', name_key = 'beer'"
            " WHERE name = 'een beer'"
        )
        connection.commit()
    catalog = client.app.state.catalog  # type: ignore[attr-defined]
    listed = by_any_name(catalog.lists.lists()["tag"])

    curate(client, DAWN, tags=by_curator("beer"))

    counts = {one["id"]: one["count"] for one in lists(client)["tags"]}
    assert counts[listed["beer"].id] == counts[bear] == 1
    assert counts[drink] == 0


@pytest.mark.parametrize(
    "called",
    [
        ({"en": "quay", "nl": "kade"}, {"de": "quay", "fr": "quai"}),
        ({"fr": "quay", "de": "Kai"}, {"und": "quay"}),
        ({"de": "Kai", "und": "quay"}, {"fr": "quay", "it": "molo"}),
        ({"fr": "quai", "nl": "quay"}, {"en": "quay"}),
    ],
)
def test_a_name_means_in_a_language_what_it_means_after_a_switch_to_it(
    client: TestClient, called: tuple[dict[str, str], ...]
) -> None:
    """Without switching, SQL works out what shows in that language, by the rule of
    language_to_show."""
    with catalog_of(client) as connection:
        for names_of_one in called:
            texts = {one: Text(name, FROM_USER) for one, name in names_of_one.items()}
            insert_entry(connection, "tag", EntryTexts(texts), listed=True)

    def meant(language: str | None) -> int:
        with catalog_of(client) as connection:
            found = find_entries(
                connection, "tag", ["quay"], with_earlier=True, language=language
            )
        return found["quay"].id

    foretold = {language: meant(language) for language in ("en", "nl")}
    for language, entry_id in foretold.items():
        speak(client, language)
        assert meant(None) == entry_id
