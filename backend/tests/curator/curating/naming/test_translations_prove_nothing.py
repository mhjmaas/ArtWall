"""What only the Curator translated never tells that a result is the same work, however
it came to be a title of it. Two works by one artist can have titles that mean the same,
so the pictures have to tell."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.curator.curating.matching.titles import OTHER_TITLE
from support.curating import details, searching
from support.curator_runs import artwork_id
from support.edit_requests import detail, save
from support.evidence import evidence_of
from support.fake_source import NOTHING, Museum
from support.language_requests import speak
from support.naming import (
    ELSEWHERE,
    FARM,
    NIGHT_WATCH,
    UNNAMED,
    Opened,
    a_work,
    add_source,
    allow_wikidata,
    matching,
    no_match,
    run,
    set_up,
    show_work,
    switch_source,
    titles,
)
from support.paintings import as_file, brushwork
from support.pictures_to_add import saved, sent
from support.scripted_model import Script

DUTCH, ENGLISH = "Boerderij in de sneeuw", "Farm in the Snow"
SIGNAC = "Paul Signac"
IN_ENGLISH = {"title": ENGLISH, "title_language": "nl", "artist_name": SIGNAC}
SOURCE = "My museum"


@pytest.fixture
def source(client: TestClient, museum: Museum) -> None:
    """A museum with another farm in the snow by the same artist, which it calls so in
    either language."""
    add_source(client, museum, SOURCE, ELSEWHERE, path="mine")
    museum.answers["/mine"] = NOTHING


def has(museum: Museum, title: str) -> None:
    museum.answers["/mine"] = {"data": [a_work(title, SIGNAC)]}


def is_refused(script: Script) -> bool:
    return any(
        OTHER_TITLE in str(answer.get("problem", "")) for answer in script.answers
    )


def translate(client: TestClient, scripts: list[Script], path: str = FARM) -> None:
    """Have the Curator translate the title of a work, which nothing else has."""
    run(client, scripts, path, no_match(**IN_ENGLISH))
    assert titles(client, path)["en"] == (ENGLISH, "translated from nl")


def try_to_match(client: TestClient, scripts: list[Script], path: str = FARM) -> Script:
    """Have the Curator say that the farm of the museum is this work."""
    script, _ = run(client, scripts, path, matching(SOURCE), no_match())
    return script


@pytest.mark.usefixtures("source")
def test_a_source_with_the_title_that_the_curator_made(
    client: TestClient, scripts: list[Script], museum: Museum
) -> None:
    """Artwall searches with that title, and the source has the very same one."""
    translate(client, scripts)
    has(museum, ENGLISH)

    script = try_to_match(client, scripts)

    searched = [one["words"] for one in evidence_of(script)["searched"]]
    assert searched.index(f"{SIGNAC} {DUTCH}") < searched.index(f"{SIGNAC} {ENGLISH}")
    assert is_refused(script)
    assert detail(client, FARM)["curation_status"] == "unable-to-match"


@pytest.mark.usefixtures("source")
def test_the_same_when_the_original_is_english(
    client: TestClient, scripts: list[Script], museum: Museum
) -> None:
    save(client, {"title": ENGLISH, "artist": SIGNAC}, UNNAMED)
    speak(client, "nl")
    run(client, scripts, UNNAMED, no_match(title=DUTCH, artist_name=SIGNAC))
    assert titles(client, UNNAMED)["nl"] == (DUTCH, "translated from en")
    has(museum, DUTCH)

    assert is_refused(try_to_match(client, scripts, UNNAMED))


@pytest.mark.usefixtures("source")
def test_a_search_of_the_curator_with_its_own_translation(
    client: TestClient, scripts: list[Script], museum: Museum
) -> None:
    has(museum, ENGLISH)
    script, result = run(
        client,
        scripts,
        FARM,
        searching(f"{SIGNAC} {ENGLISH}"),
        matching(SOURCE, **IN_ENGLISH),
        no_match(**IN_ENGLISH),
    )

    assert is_refused(script)
    assert result == "unable-to-match"


@pytest.mark.usefixtures("source")
def test_the_picture_proves_it_all_the_same(
    client: TestClient, scripts: list[Script], museum: Museum
) -> None:
    translate(client, scripts)
    has(museum, ENGLISH)
    show_work(museum, FARM)

    script, result = run(client, scripts, FARM, matching(SOURCE, title_language="en"))

    assert not is_refused(script)
    assert result == "curated"
    assert titles(client, FARM) == {"nl": (DUTCH, "file"), "en": (ENGLISH, SOURCE)}


@pytest.mark.parametrize("who", ["file", "user"])
@pytest.mark.usefixtures("source")
def test_a_title_that_somebody_gave_proves_it(
    client: TestClient, scripts: list[Script], museum: Museum, who: str
) -> None:
    has(museum, DUTCH if who == "file" else ENGLISH)
    if who == "user":
        save(client, {"title": ENGLISH}, FARM)

    script, result = run(client, scripts, FARM, matching(SOURCE, title_language="nl"))

    assert not is_refused(script)
    assert result == "curated"


def take_over(client: TestClient, **found: Any) -> dict[str, Any]:
    """Give another work the title that the farm shows, as a user does who takes over
    the details of a work that looks like it."""
    farm = artwork_id(client, FARM.rpartition("/")[2])
    changes = {
        "title": details(client, farm)["title"],
        "artist": SIGNAC,
        "found": {"title": farm, "artist": farm},
    }
    return save(client, {**changes, **found}, UNNAMED)


@pytest.mark.usefixtures("source")
def test_a_title_that_a_user_took_over_from_the_curator(
    client: TestClient, scripts: list[Script], museum: Museum
) -> None:
    """It stays the Curator's on that work too."""
    translate(client, scripts)
    take_over(client)
    assert detail(client, UNNAMED)["title"] == ENGLISH
    assert titles(client, UNNAMED)["en"][1] == "translated from nl"
    has(museum, ENGLISH)

    assert is_refused(try_to_match(client, scripts, UNNAMED))


def test_the_same_after_a_restart(
    opened: Opened, scripts: list[Script], museum: Museum
) -> None:
    with opened() as client:
        set_up(client, museum)
        add_source(client, museum, SOURCE, ELSEWHERE, path="mine")
        museum.answers["/mine"] = NOTHING
        translate(client, scripts)
        take_over(client)
    has(museum, ENGLISH)

    with opened() as client:
        assert is_refused(try_to_match(client, scripts))
        assert is_refused(try_to_match(client, scripts, UNNAMED))


@pytest.mark.usefixtures("source")
def test_a_translation_of_a_match_does_not_prove_another_one(
    client: TestClient, scripts: list[Script], museum: Museum
) -> None:
    """Over several steps: a match by its picture, its title in the chosen language, and
    then a source that has those very words for another work."""
    allow_wikidata(client, on=False)
    museum.answers["/search"] = {"data": [a_work("The Night Watch", "Rembrandt")]}
    show_work(museum, NIGHT_WATCH)
    speak(client, "nl")
    given = {"title": "De schutters", "artist_name": "Rembrandt"}
    run(client, scripts, NIGHT_WATCH, matching("Chicago", **given))
    assert titles(client, NIGHT_WATCH)["nl"][0] == "De schutters"
    switch_source(client, "Chicago", on=False)
    museum.answers["/mine"] = {"data": [a_work("De schutters", "Rembrandt", 2)]}

    assert is_refused(try_to_match(client, scripts, NIGHT_WATCH))


@pytest.mark.parametrize("who", ["the Curator", "a user", "a user, later"])
@pytest.mark.usefixtures("source")
def test_the_name_of_a_file_that_artwall_gave_after_such_a_title(
    client: TestClient, scripts: list[Script], museum: Museum, who: str
) -> None:
    """A picture is added with the details of the farm, so its file is called after the
    title that the Curator made. It goes on to prove nothing once that title is gone."""
    translate(client, scripts)
    farm = artwork_id(client, FARM.rpartition("/")[2])
    details_of = {"title": ENGLISH, "artist": SIGNAC}
    found = {} if who == "a user" else {"found": {"title": farm, "artist": farm}}
    picture = as_file(brushwork(20))
    waiting = sent(client, picture)["id"]
    added = saved(client, waiting, "Seascapes", **details_of, **found)
    path = added["artwork"]["relative_path"]
    assert path == f"Seascapes/{SIGNAC} - {ENGLISH}.jpg"
    if who != "a user":
        save(client, {"title": "Winter"}, path)
        assert ENGLISH not in [title for title, _ in titles(client, path).values()]
    if who == "a user, later":
        save(client, {"title": ENGLISH}, path)
    has(museum, ENGLISH)

    script = try_to_match(client, scripts, path)

    assert is_refused(script) == (who == "the Curator")
