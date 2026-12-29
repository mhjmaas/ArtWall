"""What a match brings along: its titles, and the names of its artist, in every language
that its source has, also while Artwall speaks one of them."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from support.artist_names import artists, stored_names
from support.by_artist import (
    RIGHT,
    RIGHT_TITLE,
    SISLEY,
    listing,
    looking,
    saving_listed,
)
from support.curating import curated, details
from support.fake_wikidata import Wikidata, in_wikipedia, item_id, name
from support.language_requests import speak
from support.scripted_model import Script
from support.work_texts import titled

DUTCH = "Fred Sisley"


@pytest.fixture(autouse=True)
def dutch_names(wikidata: Wikidata, nothing_to_go_by: None) -> None:
    snow = f"Q{9_000 + RIGHT}"
    wikidata.items[snow]["claims"]["P136"] = [item_id("Q191163")]
    wikidata.items[snow] = in_wikipedia(wikidata.items[snow], nl="Sneeuw (Sisley)")
    wikidata.items["Q191163"] = name("landscape art")
    wikidata.items[SISLEY] = name("Alfred Sisley", nl=DUTCH)


def matched(client: TestClient, scripts: list[Script], artwork: str) -> dict[str, Any]:
    script = Script(
        [listing(like=artwork), looking(artwork), saving_listed(collections=[])]
    )
    scripts.append(script)
    assert curated(client, artwork)["result"] == "curated", script.answers
    assert len(script.requests) == 4
    return details(client, artwork)


def test_a_work_that_is_matched_in_english_has_its_dutch_names_after_a_switch(
    client: TestClient, scripts: list[Script], winter: str, wikidata: Wikidata
) -> None:
    work = matched(client, scripts, winter)
    origin = {
        "type": "source",
        "name": "Wikidata",
        "link": f"{wikidata.base}/wiki/Q{9_000 + RIGHT}",
    }
    assert (work["title"], work["artist"]) == (RIGHT_TITLE, "Alfred Sisley")

    speak(client, "nl")

    work = details(client, winter)
    assert (work["title"], work["artist"]) == ("Sneeuw", DUTCH)
    assert work["origins"]["title"] == work["origins"]["artist"] == origin
    assert work["texts"]["title"]["missing"] is False
    assert artists(client)[DUTCH] == 1


def test_a_match_in_dutch_brings_the_english_names(
    client: TestClient, scripts: list[Script], winter: str
) -> None:
    speak(client, "nl")

    work = matched(client, scripts, winter)

    assert (work["title"], work["artist"]) == ("Sneeuw", DUTCH)
    speak(client, "en")
    work = details(client, winter)
    assert (work["title"], work["artist"]) == (RIGHT_TITLE, "Alfred Sisley")
    assert titled(client, work["relative_path"])["en"] == RIGHT_TITLE
    assert {"en": ("Alfred Sisley", "source"), "nl": (DUTCH, "source")} in (
        stored_names(client)
    )
