"""Each way in which a work gets a title in the chosen language, and who it is from."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from support.curating import details
from support.curator_runs import artwork_id
from support.edit_requests import detail, save
from support.evidence import evidence_of
from support.fake_source import Museum
from support.fake_wikidata import Wikidata
from support.language_requests import speak
from support.naming import (
    ELSEWHERE,
    FARM,
    NIGHT_WATCH,
    SEEROSEN,
    SOURCE,
    UNNAMED,
    a_work,
    add_source,
    allow_wikidata,
    has,
    lacks_title,
    matching,
    no_match,
    run,
    show_work,
    titles,
)
from support.scripted_model import Script
from support.work_texts import stored_texts


@pytest.mark.usefixtures("night_watch")
def test_the_item_of_the_match_in_wikidata_goes_first(
    client: TestClient, scripts: list[Script]
) -> None:
    """Without asking the model for anything."""
    speak(client, "nl")
    script, result = run(client, scripts, NIGHT_WATCH, matching("Chicago"))

    assert result == "curated"
    assert list(script.answers[0]) == ["saved"]
    assert titles(client, NIGHT_WATCH)["nl"] == ("De Nachtwacht", "Wikidata")
    assert detail(client, NIGHT_WATCH)["title"] == "De Nachtwacht"
    assert not lacks_title(client, NIGHT_WATCH)
    assert detail(client, NIGHT_WATCH)["artist"] == "Rembrandt van Rijn"


@pytest.mark.usefixtures("source")
def test_a_source_that_does_not_tell_its_language_costs_no_request(
    client: TestClient, scripts: list[Script], museum: Museum
) -> None:
    """The Curator is to tell it with the first save, for whichever result it is."""
    has(museum, "Boerderij in de sneeuw")
    script, _ = run(client, scripts, FARM, matching(SOURCE, title_language="en"))

    assert list(script.answers[0]) == ["saved"]
    goal = str(script.instructions[0])
    assert "Always tell as title_language" in goal
    assert "Without a match, also give artist_name" in goal


@pytest.mark.usefixtures("night_watch")
def test_another_result_that_shows_the_work_gives_its_title(
    client: TestClient, scripts: list[Script], museum: Museum
) -> None:
    allow_wikidata(client, on=False)
    link = "https://nl.wikipedia.org/wiki/{id}"
    add_source(client, museum, "Boijmans", link, path="dutch")
    museum.answers["/dutch"] = {"data": [a_work("Het korporaalschap", "Rembrandt", 2)]}
    show_work(museum, NIGHT_WATCH, number=2)
    speak(client, "nl")

    script, _ = run(client, scripts, NIGHT_WATCH, matching("Chicago"))

    assert len(evidence_of(script)["recognized"]) == 2
    assert "name_missing" not in script.answers[0]
    assert titles(client, NIGHT_WATCH)["nl"] == ("Het korporaalschap", "Boijmans")


@pytest.mark.usefixtures("night_watch")
def test_the_title_of_the_file_can_be_the_dutch_one(
    client: TestClient, scripts: list[Script]
) -> None:
    allow_wikidata(client, on=False)
    speak(client, "nl")
    script, _ = run(
        client,
        scripts,
        NIGHT_WATCH,
        matching("Chicago"),
        matching("Chicago", title="de nachtwacht", artist_name="Rembrandt"),
    )

    first, second = script.answers
    assert "This work has no title in Dutch yet." in first["name_missing"]
    assert {"title": "De Nachtwacht", "from": "the user's file"} in first[
        "titles_to_choose_from"
    ]
    assert list(second) == ["saved"]
    assert titles(client, NIGHT_WATCH) == {
        "en": ("The Night Watch", "Chicago"),
        "nl": ("De Nachtwacht", "file"),
    }
    assert not lacks_title(client, NIGHT_WATCH)


@pytest.mark.parametrize(
    ("title", "by"),
    [
        ("De nachtelijke wacht", "translated from en"),
        ("“De nachtelijke wacht”", "translated from en"),
        ("The Night Watch", "kept from en"),
    ],
)
@pytest.mark.usefixtures("night_watch")
def test_the_curator_translates_a_title_or_keeps_it(
    client: TestClient, scripts: list[Script], title: str, by: str
) -> None:
    """Its first save can have it already, and then nothing is asked."""
    allow_wikidata(client, on=False)
    speak(client, "nl")
    given = {"title": title, "artist_name": "Rembrandt"}
    script, _ = run(client, scripts, NIGHT_WATCH, matching("Chicago", **given))

    assert list(script.answers[0]) == ["saved"]
    assert titles(client, NIGHT_WATCH)["nl"] == (title.strip("“”"), by)
    stored = stored_texts(client, "title", NIGHT_WATCH)["nl"]
    assert stored.origin.name == "Chicago"
    assert not lacks_title(client, NIGHT_WATCH)


def test_a_title_in_a_third_language_is_that_of_the_source(
    client: TestClient, scripts: list[Script], museum: Museum, wikidata: Wikidata
) -> None:
    """Wikidata has no Dutch one, and the Curator chooses the German one."""
    del wikidata.items["Q219831"]["sitelinks"]
    museum.answers["/search"] = {"data": [a_work("The Night Watch", "Rembrandt")]}
    show_work(museum, NIGHT_WATCH)
    speak(client, "nl")
    given = {"title": "Die Nachtwache"}
    run(client, scripts, NIGHT_WATCH, matching("Chicago", **given))

    assert titles(client, NIGHT_WATCH)["nl"] == ("Die Nachtwache", "Wikidata")


@pytest.mark.usefixtures("night_watch")
def test_a_title_of_a_source_replaces_what_the_curator_made(
    client: TestClient, scripts: list[Script]
) -> None:
    allow_wikidata(client, on=False)
    speak(client, "nl")
    given = {"title": "De nachtelijke wacht", "artist_name": "Rembrandt"}
    run(client, scripts, NIGHT_WATCH, matching("Chicago", **given))
    allow_wikidata(client)

    run(client, scripts, NIGHT_WATCH, matching("Chicago"))

    assert titles(client, NIGHT_WATCH)["nl"] == ("De Nachtwacht", "Wikidata")


@pytest.mark.usefixtures("night_watch")
def test_curating_again_makes_a_translation_again(
    client: TestClient, scripts: list[Script]
) -> None:
    """The old one stays when the Curator gives no other."""
    allow_wikidata(client, on=False)
    speak(client, "nl")
    given = {"title": "De nachtelijke wacht", "artist_name": "Rembrandt"}
    run(client, scripts, NIGHT_WATCH, matching("Chicago", **given))

    script, _ = run(client, scripts, NIGHT_WATCH, matching("Chicago"))
    assert "name_missing" in script.answers[0]
    assert titles(client, NIGHT_WATCH)["nl"][0] == "De nachtelijke wacht"

    run(client, scripts, NIGHT_WATCH, matching("Chicago", title="De wacht in de nacht"))
    assert titles(client, NIGHT_WATCH)["nl"][0] == "De wacht in de nacht"


@pytest.mark.parametrize(
    ("typed", "expected"),
    [
        ("the night watch", ("De Nachtwacht", "Wikidata")),
        ("My favourite Rembrandt", ("Mijn favoriete Rembrandt", "translated from en")),
    ],
)
@pytest.mark.usefixtures("night_watch")
def test_beside_the_title_of_a_user(
    client: TestClient, scripts: list[Script], typed: str, expected: tuple[str, str]
) -> None:
    """The source's own is about the same words only when it has those of the user."""
    save(client, {"title": typed}, NIGHT_WATCH)
    speak(client, "nl")

    given = {"title": "Mijn favoriete Rembrandt"}
    run(client, scripts, NIGHT_WATCH, matching("Chicago", **given))

    assert titles(client, NIGHT_WATCH)["en"] == (typed, "user")
    assert titles(client, NIGHT_WATCH)["nl"] == expected


@pytest.mark.usefixtures("night_watch")
def test_a_title_that_a_user_cleared_in_dutch_stays_away(
    client: TestClient, scripts: list[Script]
) -> None:
    save(client, {"title": "The Night Watch", "language": "en"}, NIGHT_WATCH)
    save(client, {"title": "Wacht", "language": "nl"}, NIGHT_WATCH)
    save(client, {"title": "", "language": "nl"}, NIGHT_WATCH)
    speak(client, "nl")

    script, _ = run(client, scripts, NIGHT_WATCH, matching("Chicago", title="De wacht"))

    assert "name_missing" not in script.answers[0]
    assert titles(client, NIGHT_WATCH)["nl"] == ("", "user")


def test_a_foreign_title_of_a_file_is_translated_in_english_too(
    client: TestClient, scripts: list[Script]
) -> None:
    given = {"title": "Water Lilies", "title_language": "German"}
    script, result = run(
        client, scripts, SEEROSEN, no_match(**given, artist_name="Claude Monet")
    )

    assert result == "unable-to-match"
    assert list(script.answers[0]) == ["saved"]
    assert detail(client, SEEROSEN)["title"] == "Water Lilies"
    assert titles(client, SEEROSEN) == {
        "de": ("Seerosen", "file"),
        "en": ("Water Lilies", "translated from de"),
    }
    assert not lacks_title(client, SEEROSEN)


def test_a_title_of_a_file_in_the_language_only_gets_that_language(
    client: TestClient, scripts: list[Script]
) -> None:
    """Whoever keeps English and calls files in English sees nothing of it."""
    before = detail(client, SEEROSEN)
    given = {"title_language": "en", "artist_name": "Claude Monet"}
    run(client, scripts, SEEROSEN, no_match(**given))

    after = detail(client, SEEROSEN)
    assert (after["title"], after["artist"]) == (before["title"], before["artist"])
    assert after["origins"]["title"] == {"type": "file"}
    assert titles(client, SEEROSEN) == {"en": ("Seerosen", "file")}


def test_the_curator_is_asked_once_when_it_tells_nothing(
    client: TestClient, scripts: list[Script]
) -> None:
    """The work is saved all the same, and only the names of the next save count."""
    script, result = run(
        client,
        scripts,
        SEEROSEN,
        no_match(),
        no_match(title="Water Lilies", notes="Something else.", style=None),
        no_match(),
    )

    assert result == "unable-to-match"
    first, second, third = script.answers
    assert "which language the title “Seerosen” is in" in first["name_missing"]
    assert "how people write “Claude Monet” in English" in first["name_missing"]
    assert list(second) == list(third) == ["saved"]
    work = details(client, artwork_id(client, "Claude Monet - Seerosen.jpg"))
    assert (work["title"], work["curators_notes"]) == (
        "Water Lilies",
        "Niets gevonden.",
    )


def test_a_title_that_is_only_the_name_of_a_file_stays(
    client: TestClient, scripts: list[Script]
) -> None:
    speak(client, "nl")
    given = {"title": "Foto 2041", "title_language": "en"}
    script, _ = run(client, scripts, UNNAMED, no_match(**given))

    assert list(script.answers[0]) == ["saved"]
    assert titles(client, UNNAMED) == {"und": ("IMG 2041", "file")}


def test_a_source_that_does_not_tell_its_language_keeps_showing_in_english(
    client: TestClient, scripts: list[Script], museum: Museum
) -> None:
    """Beside a Dutch one it would give way to that in English too."""
    add_source(client, museum, "My museum", ELSEWHERE, path="mine")
    museum.answers["/mine"] = {"data": [a_work("Farm in the Snow", "Paul Signac")]}
    show_work(museum, FARM)
    speak(client, "nl")
    given = {"title": "Boerderij in de sneeuw", "artist_name": "Paul Signac"}
    run(client, scripts, FARM, matching("My museum", **given), matching("My museum"))

    assert titles(client, FARM) == {
        "en": ("Farm in the Snow", "My museum"),
        "nl": ("Boerderij in de sneeuw", "file"),
    }
    speak(client, "en")
    assert detail(client, FARM)["title"] == "Farm in the Snow"
