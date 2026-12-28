"""What becomes of the title that a sidecar tells when the Curator finds a match."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from artwall.artworks.origins import FILE, Origin
from artwall.artworks.texts import Text
from artwall.catalog.saving.curation import Curation
from support.edit_requests import detail
from support.pictures_to_add import mark
from support.work_texts import give_texts, stored_texts, titled


@pytest.fixture(autouse=True)
def of_art(client: TestClient) -> None:
    """Only art is curated."""
    mark(client, "Albums", "art")


@pytest.mark.parametrize("language_told", ["en", "nl"])
@pytest.mark.parametrize("title", ["Slaapkamer", "Bedroom"])
def test_a_match_never_drops_a_title_that_a_sidecar_tells_in_another_language(
    client: TestClient, language_told: str, title: str
) -> None:
    """It goes on to show where it did, also before a title of the match whose language
    nobody knows. Nothing else has the words of a sidecar."""
    of_file = Text("Van Gogh's room", FILE)
    give_texts(client, "title", **{language_told: of_file})
    matches = {
        "Slaapkamer": Origin("source", "Wikipedia", "https://de.wikipedia.org/wiki/S"),
        "Bedroom": Origin("source", "My museum", "https://museum.example/1"),
    }

    fields = {"title": (title, matches[title])}
    catalog = client.app.state.catalog  # type: ignore[attr-defined]
    catalog.save_curation(
        detail(client)["id"], Curation("curated", "Found it.", fields=fields)
    )

    assert stored_texts(client, "title")[language_told] == of_file
    assert title in titled(client).values()
    if language_told == "en" or title == "Bedroom":
        assert detail(client)["title"] == of_file.text
