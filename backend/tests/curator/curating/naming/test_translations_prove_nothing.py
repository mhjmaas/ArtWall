"""What only the Curator translated never tells that a result is the same work, however
it came to be a title of it. Two works by one artist can have titles that mean the same,
so the pictures have to tell."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from support.curating import details, searching
from support.curator_runs import artwork_id
from support.edit_requests import detail, save
from support.evidence import evidence_of
from support.fake_source import NOTHING, Museum
from support.language_requests import speak
from support.naming import (
    DUTCH,
    ELSEWHERE,
    ENGLISH,
    FARM,
    IN_ENGLISH,
    NIGHT_WATCH,
    SIGNAC,
    SOURCE,
    UNNAMED,
    Opened,
    a_work,
    add_source,
    allow_wikidata,
    has,
    is_refused,
    matching,
    no_match,
    run,
    set_up,
    show_work,
    switch_source,
    titles,
    translate,
    try_to_match,
)
from support.scripted_model import Script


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
