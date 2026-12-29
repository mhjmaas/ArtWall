"""The title of a work that is translated: what the sources have goes before the
Curator, and a translation proves nothing."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic_ai.models import Model

from artwall.artworks.origins import CURATOR, FILE, USER, Origin
from artwall.artworks.texts import Text
from artwall.catalog.saving.curation import Curation
from artwall.curator.tools.own_titles import own_titles
from support.curator_runs import seeing, stored
from support.edit_requests import detail
from support.fake_wikidata import Wikidata, item_id, text_value, work
from support.language_requests import speak
from support.naming import switch_source
from support.paintings import as_file, brushwork
from support.scripted_model import Script
from support.translating import (
    HARVEST,
    MILL,
    VAN_GOGH,
    at_wikidata,
    know,
    match,
    save_found,
)
from support.translating_works import (
    ALL,
    NOTES,
    in_english,
    naming,
    saving,
    state,
    told,
    translated,
    words,
)
from support.work_texts import give_texts, stored_texts

ONLY_TEXTS = {name: one for name, one in ALL.items() if name != "title"}
IN_DUTCH = "Vincent Willem van Gogh"
ELSEWHERE = Origin("source", "Cleveland", "https://cleveland.example/5")
"""A museum of the user, whose pages tell Artwall nothing."""


@pytest.fixture
def art_root(art_root: Path) -> Path:
    """The mill is a painting that can be recognized."""
    (art_root / MILL).write_bytes(as_file(brushwork(1)))
    return art_root


@pytest.fixture
def mill(harvest: TestClient) -> TestClient:
    """The mill of a museum that nothing can be asked by its page, with an English
    title."""
    match(harvest, MILL, "The Mill", ELSEWHERE)
    in_english(harvest, MILL)
    give_texts(harvest, "title", MILL, en=Text("The Mill", ELSEWHERE))
    return harvest


def shows_the_mill(wikidata: Wikidata, dutch: str | None = "De molen") -> None:
    """Have Wikidata know a mill with the picture of the user's."""
    labels = {"en": "The Mill", **({"nl": dutch} if dutch else {})}
    wikidata.items["Q77"] = work(
        labels, P170=[item_id(VAN_GOGH)], P18=[text_value("Mill.jpg")]
    )
    wikidata.pictures["Mill.jpg"] = as_file(brushwork(1).resize((640, 480)))


def test_the_page_of_its_match_goes_first(
    harvest: TestClient, scripts: list[Script | Model], wikidata: Wikidata
) -> None:
    know(wikidata, "Q10", "The Harvest", "De korenoogst")
    speak(harvest, "en")
    match(harvest, HARVEST, "The Harvest", at_wikidata(wikidata, "Q10"))
    speak(harvest, "nl")
    in_texts = Script([saving(**ONLY_TEXTS)])
    in_english(harvest)
    title = Text("The Harvest", at_wikidata(wikidata, "Q10"))
    give_texts(harvest, "title", HARVEST, en=title)
    scripts.append(in_texts)

    translated(harvest)

    found = stored_texts(harvest, "title", HARVEST)["nl"]
    assert (found.text, found.origin.type) == ("De korenoogst", "source")
    assert "title" not in told(in_texts)
    assert told(in_texts)["names"]["The Harvest"] == "De korenoogst"
    assert detail(harvest, HARVEST)["artist"] == IN_DUTCH


def test_the_curator_gets_every_title_that_the_source_has(
    harvest: TestClient, scripts: list[Script | Model], wikidata: Wikidata
) -> None:
    """One that is the same as the original is left to the Curator."""
    know(wikidata, "Q10", "The Harvest", "The Harvest")
    wikidata.items["Q10"]["labels"]["fr"] = {"language": "fr", "value": "La Moisson"}
    origin = at_wikidata(wikidata, "Q10")
    match(harvest, HARVEST, "The Harvest", origin)
    in_english(harvest)
    give_texts(harvest, "title", HARVEST, en=Text("The Harvest", origin))
    script = Script([saving(**ALL)])
    scripts.append(script)

    translated(harvest)

    known = told(script)["title"]["titles_that_sources_have"]
    assert {one["title"] for one in known} >= {"The Harvest", "La Moisson"}
    found = stored_texts(harvest, "title", HARVEST)["nl"]
    assert found == Text(
        "De oogst", Origin("curator", origin.name, origin.link), made_from="en"
    )


def test_a_source_that_has_its_picture_goes_before_the_curator(
    mill: TestClient, scripts: list[Script | Model], wikidata: Wikidata
) -> None:
    """The same artist and a recognized picture tell that it is the same work."""
    shows_the_mill(wikidata)
    script = Script([saving(**ONLY_TEXTS)])
    scripts += [Script([naming("Vincent van Gogh")]), script]

    translated(mill, MILL)

    found = stored_texts(mill, "title", MILL)["nl"]
    assert (found.text, found.origin.name) == ("De molen", "Wikidata")
    assert "title" not in told(script)
    assert detail(mill, MILL)["origins"]["artist"]["name"] == "Cleveland"


@pytest.mark.parametrize("is_other", ["artist", "picture", "study"])
def test_any_other_result_says_nothing(
    mill: TestClient,
    scripts: list[Script | Model],
    wikidata: Wikidata,
    is_other: str,
) -> None:
    shows_the_mill(wikidata, "Studie voor De molen" if is_other == "study" else "Molen")
    if is_other == "artist":
        wikidata.items["Q77"]["claims"]["P170"] = [item_id("Q130531")]
    elif is_other == "picture":
        wikidata.pictures["Mill.jpg"] = as_file(brushwork(9))
    script = Script([saving(**{**ALL, "title": "Korenmolen"})])
    scripts += [Script([naming("Vincent van Gogh")]), script]

    translated(mill, MILL)

    found = stored_texts(mill, "title", MILL)["nl"]
    assert (found.text, found.origin.type) == ("Korenmolen", "curator")


def test_a_work_without_a_match_is_not_searched_for(
    harvest: TestClient, scripts: list[Script | Model], wikidata: Wikidata
) -> None:
    """That would be looking for a match again."""
    shows_the_mill(wikidata)
    save_found(harvest, MILL, Curation("unable-to-match", "Found nothing."))
    give_texts(harvest, "title", MILL, en=Text("The Mill", FILE))
    before = len(wikidata.requests)
    script = Script([saving(title="De molen", notes="Niets gevonden.")])
    scripts.append(script)

    translated(harvest, MILL)

    assert words(harvest, path=MILL)["title"] == "De molen"
    assert detail(harvest, MILL)["curation_status"] == "unable-to-match"
    assert len(wikidata.requests) == before


def test_a_title_of_the_user_gets_a_translation_and_not_that_of_a_source(
    harvest: TestClient, scripts: list[Script | Model], wikidata: Wikidata
) -> None:
    know(wikidata, "Q10", "The Harvest", "De korenoogst")
    match(harvest, HARVEST, "The Harvest", at_wikidata(wikidata, "Q10"))
    in_english(harvest)
    give_texts(harvest, "title", HARVEST, en=Text("My favourite Van Gogh", USER))
    scripts.append(Script([saving(**{**ALL, "title": "Mijn favoriete Van Gogh"})]))

    translated(harvest)

    now = stored_texts(harvest, "title", HARVEST)
    assert now["nl"] == Text("Mijn favoriete Van Gogh", CURATOR, made_from="en")
    assert now["en"].origin == USER


def test_the_very_same_title_is_kept(
    harvest: TestClient, scripts: list[Script | Model]
) -> None:
    scripts.append(Script([saving(**{**ALL, "title": "The Harvest"})]))

    translated(harvest)

    assert stored_texts(harvest, "title", HARVEST)["nl"].kept


def test_a_translated_title_does_not_tell_which_work_it_is(
    harvest: TestClient, scripts: list[Script | Model]
) -> None:
    scripts.append(Script([saving(**ALL)]))

    translated(harvest)

    catalog = harvest.app.state.catalog  # type: ignore[attr-defined]
    known = catalog.curators_art.find(detail(harvest, HARVEST)["id"])
    titles = {one.text for one in own_titles(known)}
    assert "The Harvest" in titles
    assert "De oogst" not in titles


@pytest.mark.parametrize("is_described", [True, False])
def test_the_picture_only_comes_along_for_a_title_without_a_description(
    harvest: TestClient,
    scripts: list[Script | Model],
    here: object,
    is_described: bool,
) -> None:
    seeing(stored(here.data_dir))  # type: ignore[attr-defined]
    if not is_described:
        give_texts(harvest, "description", HARVEST)
    script = Script([saving(**ALL)])
    scripts.append(script)

    translated(harvest)

    assert len(script.pictures) == (0 if is_described else 1)


@pytest.mark.parametrize("asked", ["for its page", "by a search"])
def test_the_curator_makes_up_no_title_while_a_source_is_silent(
    mill: TestClient,
    scripts: list[Script | Model],
    wikidata: Wikidata,
    asked: str,
) -> None:
    """The rest is translated, the title goes on to show in English, and a user can ask
    for it again."""
    if asked == "for its page":
        know(wikidata, "Q11", "The Mill", "De molen")
        origin = at_wikidata(wikidata, "Q11")
        give_texts(mill, "title", MILL, en=Text("The Mill", origin))
    wikidata.broken = True
    script = Script([saving(**ALL)])
    # The page of its match tells who made it too, and no search does.
    names = Script([naming("Vincent van Gogh")])
    scripts += [script] if asked == "for its page" else [names, script]

    translated(mill, MILL)

    assert words(mill, path=MILL) == {**ALL, "title": None}
    assert "title" not in told(script)
    now = detail(mill, MILL)
    assert (now["title"], now["artist"]) == ("The Mill", "Vincent van Gogh")
    assert state(mill, MILL) == (True, False)
    assert scripts == []

    wikidata.broken = False
    shows_the_mill(wikidata)
    if asked == "for its page":
        scripts.append(names)
    nothing_left = Script([])
    scripts.append(nothing_left)
    translated(mill, MILL)

    assert words(mill, path=MILL)["title"] == "De molen"
    assert nothing_left.requests == []


def test_a_source_that_is_off_stops_nothing(
    harvest: TestClient, scripts: list[Script | Model], wikidata: Wikidata
) -> None:
    """Whoever switched it off wants to do without."""
    know(wikidata, "Q10", "The Harvest", "De korenoogst")
    in_english(harvest)
    origin = at_wikidata(wikidata, "Q10")
    give_texts(harvest, "title", HARVEST, en=Text("The Harvest", origin))
    switch_source(harvest, "Wikidata", on=False)
    before = len(wikidata.requests)
    scripts.append(Script([saving(**ALL)]))

    translated(harvest)

    assert words(harvest)["title"] == "De oogst"
    assert words(harvest, "en")["notes"] == NOTES
    assert len(wikidata.requests) == before
