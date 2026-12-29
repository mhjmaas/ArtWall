"""What becomes of the titles that a work has when an order fetches its names."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from artwall.artworks.origins import USER, Origin
from artwall.artworks.texts import Text
from support.fake_wikidata import Wikidata
from support.language_requests import speak
from support.translating import HARVEST, at_wikidata, fetched, know, match, shown
from support.work_texts import give_texts


def typed(client: TestClient, path: str, **by_language: str) -> None:
    texts = {one: Text(text, USER) for one, text in by_language.items()}
    give_texts(client, "title", path, **texts)


@pytest.mark.parametrize(
    ("before", "in_dutch", "in_english"),
    [
        # A title of the user's own gets none of a source beside it.
        ({"en": "My wheat"}, "My wheat", "My wheat"),
        ({"und": "Mijn graan"}, "Mijn graan", "Mijn graan"),
        # One that the source has too gets its translation.
        ({"en": "The Harvest"}, "De oogst", "The Harvest"),
        ({"nl": "Mijn graan"}, "Mijn graan", "Mijn graan"),
        # From before Artwall kept languages: it goes on to show in English.
        ({"und": "The Harvest"}, "De oogst", "The Harvest"),
        ({"und": "De oogst"}, "De oogst", "De oogst"),
        ({"und": "La Moisson"}, "De oogst", "La Moisson"),
    ],
)
def test_a_title_that_a_user_typed_stays(
    client: TestClient,
    wikidata: Wikidata,
    before: dict[str, str],
    in_dutch: str,
    in_english: str,
) -> None:
    know(wikidata, "Q10", "The Harvest", "De oogst")
    wikidata.items["Q10"]["labels"]["fr"] = {"language": "fr", "value": "La Moisson"}
    match(client, HARVEST, "The Harvest", at_wikidata(wikidata, "Q10"))
    typed(client, HARVEST, **before)
    speak(client, "nl")

    fetched(client)

    assert shown(client, HARVEST)[0] == in_dutch
    speak(client, "en")
    assert shown(client, HARVEST)[0] == in_english


def test_a_source_replaces_what_only_the_curator_made(
    client: TestClient, wikidata: Wikidata
) -> None:
    know(wikidata, "Q10", "The Harvest", "De oogst")
    link = at_wikidata(wikidata, "Q10")
    match(client, HARVEST, "The Harvest", link)
    by_curator = Origin("curator", link.name, link.link)
    give_texts(
        client,
        "title",
        HARVEST,
        en=Text("The Harvest", link),
        nl=Text("Het oogsten", by_curator, made_from="en"),
    )
    speak(client, "nl")

    fetched(client)

    # The work was asked for because of its artist, whose name was lacking.
    assert shown(client, HARVEST) == ("De oogst", "Vincent Willem van Gogh")
