"""The titles that a match brings along, in every language that its source marks."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.artworks.origins import CURATOR, Origin, OriginField
from artwall.artworks.record import WorkPart
from artwall.artworks.texts import Text
from artwall.catalog.saving.curation import Curation
from support.edit_requests import detail, save
from support.language_requests import speak
from support.pictures_to_add import mark
from support.work_texts import give_texts, stored_texts, titled


def wikidata(number: int) -> Origin:
    return Origin("source", "Wikidata", f"https://www.wikidata.org/wiki/Q{number}")


THIS, OTHER = wikidata(1), wikidata(2)


@pytest.fixture(autouse=True)
def of_art(client: TestClient) -> None:
    """Only art is curated."""
    mark(client, "Albums", "art")


def curate(client: TestClient, found: Curation) -> dict[str, Any]:
    """Save what the Curator found, and return the work as the API tells it."""
    catalog = client.app.state.catalog  # type: ignore[attr-defined]
    catalog.save_curation(detail(client)["id"], found)
    return detail(client)


def matched(title: str, origin: Origin, notes: str = "Found it.") -> Curation:
    return Curation("curated", notes, fields={"title": (title, origin)})


def in_languages(origin: Origin, **titles: str) -> Curation:
    """Return a match whose source marks the languages of its titles."""
    first = next(iter(titles.values()))
    fields: dict[OriginField, tuple[str | int, Origin]] = {"title": (first, origin)}
    return Curation("curated", "Found it.", fields=fields, titles=titles)


def outdated(client: TestClient, part: WorkPart) -> dict[str, bool]:
    """Tell which languages have an outdated text of a detail."""
    return {
        language: one.outdated for language, one in stored_texts(client, part).items()
    }


def test_a_match_brings_its_title_in_every_language(client: TestClient) -> None:
    """In place of what only the Curator made. Another match takes the place of all of
    them."""
    translated = Text("De nachtelijke wacht", CURATOR, made_from="en")
    give_texts(client, "title", en=Text("The Night Watch", THIS), nl=translated)
    curate(client, in_languages(THIS, en="The Night Watch", nl="De Nachtwacht"))

    speak(client, "nl")
    work = detail(client)
    assert (work["title"], work["origins"]["title"]) == (
        "De Nachtwacht",
        THIS.as_dict(),
    )
    assert work["texts"]["title"]["missing"] is False
    speak(client, "en")

    curate(client, in_languages(OTHER, en="The Day Watch", nl="De dagwacht"))
    assert titled(client) == {"en": "The Day Watch", "nl": "De dagwacht"}
    assert outdated(client, "title") == {"en": False, "nl": False}

    curate(client, in_languages(THIS, nl="De Nachtwacht"))
    assert detail(client)["title"] == "De Nachtwacht"
    assert titled(client) == {"nl": "De Nachtwacht"}


def test_a_title_for_all_languages_does_not_repeat_the_english_one(
    client: TestClient,
) -> None:
    """Artwall kept it as English before it knew better."""
    curate(client, matched("Guernica", THIS))
    curate(client, in_languages(THIS, und="Guernica"))
    assert titled(client) == {"en": "Guernica", "und": "Sunset One"}

    curate(client, in_languages(OTHER, und="Guernica"))
    assert titled(client) == {"und": "Guernica"}


def test_titles_of_a_match_leave_those_of_a_user_alone(client: TestClient) -> None:
    save(client, {"title": "Mijn wacht", "language": "nl"})

    curate(client, in_languages(THIS, en="The Night Watch", nl="De Nachtwacht"))

    assert titled(client) == {"nl": "Mijn wacht", "und": "Sunset One"}
