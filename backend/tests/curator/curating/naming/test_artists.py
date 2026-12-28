"""What the artist of a work is called in the chosen language, when no match tells
it."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from support.artist_names import stored_names
from support.edit_requests import detail, save
from support.fake_wikidata import Wikidata, item_id, name
from support.fake_wikidata import work as item
from support.language_requests import speak
from support.naming import (
    NIGHT_WATCH,
    SEEROSEN,
    allow_wikidata,
    no_match,
    run,
)
from support.scripted_model import Script

GIVEN = {"title": "Waterlelies", "title_language": "de"}


@pytest.fixture
def monet(wikidata: Wikidata) -> None:
    """An artist with works, whom Dutch calls by another name, and a namesake
    without."""
    wikidata.items["Q296"] = name("Claude Monet", nl="Claude Oscar Monet")
    wikidata.items["Q7"] = name("Claude Monet")
    wikidata.items["Q8"] = item({"en": "Haystacks"}, P170=[item_id("Q296")])


@pytest.mark.usefixtures("monet")
def test_wikidata_names_the_only_artist_with_works_there(
    client: TestClient, scripts: list[Script]
) -> None:
    """With the ID, so the Curator is not asked."""
    speak(client, "nl")
    script, _ = run(client, scripts, SEEROSEN, no_match(**GIVEN))

    assert list(script.answers[0]) == ["saved"]
    work = detail(client, SEEROSEN)
    assert work["artist"] == "Claude Oscar Monet"
    assert work["origins"]["artist"] == {"type": "file"}
    told = {"en": ("Claude Monet", "source"), "nl": ("Claude Oscar Monet", "source")}
    [monet] = [one for one in stored_names(client) if "nl" in one]
    assert {language: monet[language] for language in told} == told


@pytest.mark.usefixtures("monet")
def test_two_artists_of_one_name_leave_it_to_the_curator(
    client: TestClient, scripts: list[Script], wikidata: Wikidata
) -> None:
    wikidata.items["Q9"] = item({"en": "Another"}, P170=[item_id("Q7")])
    speak(client, "nl")
    script, _ = run(
        client, scripts, SEEROSEN, no_match(**GIVEN), no_match(artist_name="C. Monet")
    )

    assert "how people write “Claude Monet” in Dutch" in str(
        script.answers[0]["name_missing"]
    )
    assert detail(client, SEEROSEN)["artist"] == "C. Monet"
    [monet] = [one for one in stored_names(client) if "nl" in one]
    assert monet == {"en": ("Claude Monet", "file"), "nl": ("C. Monet", "curator")}
    speak(client, "en")
    assert detail(client, SEEROSEN)["artist"] == "Claude Monet"


@pytest.mark.parametrize("given", ["Rembrandt", "Onbekende kunstenaar"])
def test_a_name_of_somebody_else_or_of_nobody_is_left_out(
    client: TestClient, scripts: list[Script], given: str
) -> None:
    allow_wikidata(client, on=False)
    speak(client, "nl")
    before = detail(client, NIGHT_WATCH)["artist"]
    run(client, scripts, SEEROSEN, no_match(**GIVEN, artist_name=given), no_match())

    assert detail(client, SEEROSEN)["artist"] == "Claude Monet"
    assert detail(client, NIGHT_WATCH)["artist"] == before == "Rembrandt"


@pytest.mark.usefixtures("monet")
def test_a_name_that_a_user_typed_stays(
    client: TestClient, scripts: list[Script]
) -> None:
    speak(client, "nl")
    save(client, {"artist": "Monet, de schilder"}, SEEROSEN)
    run(client, scripts, SEEROSEN, no_match(**GIVEN, artist_name="Claude Monet"))

    assert detail(client, SEEROSEN)["artist"] == "Monet, de schilder"
