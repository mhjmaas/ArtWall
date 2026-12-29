"""What curating read of a match, which an order for translations does not ask again."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from support.fake_wikidata import Wikidata
from support.language_requests import speak
from support.naming import NIGHT_WATCH, lacks_title, matching, no_match, run
from support.scripted_model import Script
from support.translating import translations


@pytest.mark.usefixtures("night_watch")
def test_a_match_that_was_read_in_every_language_is_not_asked_for_again(
    client: TestClient, scripts: list[Script], wikidata: Wikidata
) -> None:
    """The museum tells one language, and the item in Wikidata has no Dutch title."""
    del wikidata.items["Q219831"]["sitelinks"]
    speak(client, "nl")
    run(client, scripts, NIGHT_WATCH, matching("Chicago"), no_match())
    assert lacks_title(client, NIGHT_WATCH)

    told = translations(client)

    assert (told["works_lacking"], told["can_fetch"]) == (1, False)


@pytest.mark.usefixtures("night_watch")
def test_a_match_of_which_wikidata_told_nothing_can_be_asked_for(
    client: TestClient, scripts: list[Script], wikidata: Wikidata
) -> None:
    speak(client, "nl")
    wikidata.broken = True
    run(client, scripts, NIGHT_WATCH, matching("Chicago"), no_match())
    assert lacks_title(client, NIGHT_WATCH)

    assert translations(client)["can_fetch"]
