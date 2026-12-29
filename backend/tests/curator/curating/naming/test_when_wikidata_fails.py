"""Wikidata that answers with an error, or not in time, while Artwall asks it what a
work or its artist is called: the Curator settles that, and the work is saved."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from support.edit_requests import detail
from support.fake_wikidata import Wikidata
from support.language_requests import speak
from support.naming import (
    NIGHT_WATCH,
    SEEROSEN,
    fail,
    matching,
    no_match,
    run,
    titles,
)
from support.scripted_model import Script


@pytest.mark.parametrize("how", ["broken", "slow"])
@pytest.mark.usefixtures("night_watch")
def test_the_curator_gives_the_title_of_a_match(
    client: TestClient,
    scripts: list[Script],
    wikidata: Wikidata,
    monkeypatch: pytest.MonkeyPatch,
    how: str,
) -> None:
    fail(wikidata, monkeypatch, how)
    speak(client, "nl")
    given = {"title": "De nachtelijke wacht", "artist_name": "Rembrandt"}
    script, result = run(client, scripts, NIGHT_WATCH, matching("Chicago", **given))

    assert (result, list(script.answers[0])) == ("curated", ["saved"])
    assert titles(client, NIGHT_WATCH)["nl"] == (
        "De nachtelijke wacht",
        "translated from en",
    )


@pytest.mark.parametrize("how", ["broken", "slow"])
def test_the_curator_gives_the_name_of_an_artist(
    client: TestClient,
    scripts: list[Script],
    wikidata: Wikidata,
    monkeypatch: pytest.MonkeyPatch,
    how: str,
) -> None:
    fail(wikidata, monkeypatch, how)
    speak(client, "nl")
    given = {"title": "Waterlelies", "title_language": "de", "artist_name": "C. Monet"}
    script, result = run(client, scripts, SEEROSEN, no_match(**given))

    assert result == "unable-to-match"
    assert "name_missing" not in script.answers[-1]
    assert detail(client, SEEROSEN)["artist"] == "C. Monet"
