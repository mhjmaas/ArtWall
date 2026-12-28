"""What the Curator changes of the texts that a work has in several languages."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.artworks.origins import CURATOR, FILE, USER, Origin, OriginField
from artwall.artworks.record import Candidate, WorkPart
from artwall.artworks.texts import Text
from artwall.catalog.saving.curation import Curation
from artwall.core.codes import told
from support.edit_requests import SUNSET, detail, save
from support.language_requests import language, speak
from support.pictures_to_add import mark
from support.work_texts import give_texts, stored_texts, titled


def wikidata(number: int) -> Origin:
    return Origin("source", "Wikidata", f"https://www.wikidata.org/wiki/Q{number}")


THIS, OTHER = wikidata(1), wikidata(2)
ABOUT_THIS = Origin("curator", "Wikipedia", "https://nl.wikipedia.org/wiki/Nachtwacht")
OWN_SOURCE = Origin("source", "My museum", "https://museum.example/1")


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


def test_what_it_finds_has_the_language_of_its_source(client: TestClient) -> None:
    """The title of the file stays below that of the match, and its description is in
    English, whatever the language of the article is."""
    work = curate(
        client,
        Curation(
            "curated",
            "Found it.",
            fields={
                "title": ("The Night Watch", THIS),
                "description": ("A company goes out.", ABOUT_THIS),
            },
        ),
    )

    languages = {part: one["language"] for part, one in work["texts"].items()}
    assert languages == {"title": "en", "description": "en", "notes": "en"}
    assert titled(client) == {"en": "The Night Watch", "und": "Sunset One"}
    assert work["origins"]["title"] == THIS.as_dict()


@pytest.mark.parametrize(
    ("link", "expected"),
    [
        ("https://nl.wikipedia.org/wiki/De_Nachtwacht", "nl"),
        ("https://en.m.wikipedia.org/wiki/The_Night_Watch", "en"),
        ("https://simple.wikipedia.org/wiki/The_Night_Watch", "en"),
        ("https://www.wikipedia.org/", "und"),
    ],
)
def test_a_title_from_wikipedia_has_the_language_of_its_link(
    client: TestClient, link: str, expected: str
) -> None:
    title = matched("De Nachtwacht", Origin("source", "Wikipedia", link))
    assert curate(client, title)["texts"]["title"]["language"] == expected


@pytest.mark.parametrize("typed", ["Mijn avond", ""])
def test_once_a_user_typed_or_cleared_a_detail_it_stays_in_every_language(
    client: TestClient, typed: str
) -> None:
    give_texts(client, "description", en=Text("Ships.", CURATOR), nl=Text(typed, USER))
    give_texts(client, "title", en=Text("Evening", CURATOR), nl=Text(typed, USER))
    before = [stored_texts(client, part) for part in ("title", "description")]
    found = Curation(
        "curated",
        "Found it.",
        fields={"title": ("Dusk", OTHER), "description": ("Boats.", ABOUT_THIS)},
    )

    work = curate(client, found)

    assert (work["title"], work["description"]) == ("Evening", "Ships.")
    after = [stored_texts(client, part) for part in ("title", "description")]
    assert after == before


def test_an_article_about_both_does_not_make_another_match_the_same_one(
    client: TestClient,
) -> None:
    article = Origin("curator", "Wikipedia", "https://en.wikipedia.org/wiki/Watch")
    for title, origin in (("The Night Watch", THIS), ("Nachtwacht", OWN_SOURCE)):
        found = {"title": (title, origin), "description": ("A company.", article)}
        work = curate(client, Curation("curated", "Found it.", fields=found))

    assert (work["title"], work["origins"]["title"]) == (
        "Nachtwacht",
        OWN_SOURCE.as_dict(),
    )


def test_a_detail_that_another_match_lacks_is_outdated_but_never_missing_by_itself(
    client: TestClient,
) -> None:
    """There is nothing about the new match to make it from. Who never switched sees and
    lacks nothing."""
    found = {"title": ("The Night Watch", THIS), "description": ("Men.", ABOUT_THIS)}
    curate(client, Curation("curated", "Found it.", fields=found))

    work = curate(client, matched("The Day Watch", OTHER))

    assert (work["description"], work["texts"]["description"]["outdated"]) == (
        "Men.",
        True,
    )
    assert work["texts"]["description"]["missing"] is False
    assert language(client)["works_lacking"] == 0
    give_texts(client, "title", en=Text("The Day Watch", OTHER))
    give_texts(
        client,
        "description",
        en=Text("Men.", CURATOR, outdated=True),
        nl=Text("Mannen.", CURATOR, made_from="en", outdated=True),
    )
    speak(client, "nl")
    texts = detail(client)["texts"]
    assert (texts["title"]["missing"], texts["description"]["missing"]) == (True, False)


@pytest.mark.parametrize("text", [Text("Men.", USER), Text("Men.", FILE)])
def test_another_match_leaves_what_a_user_typed_or_a_file_told(
    client: TestClient, text: Text
) -> None:
    curate(client, matched("The Night Watch", THIS))
    give_texts(client, "description", nl=text)
    curate(client, matched("The Day Watch", OTHER))
    assert stored_texts(client, "description") == {"nl": text}


@pytest.mark.parametrize("chosen", ["en", "nl"])
def test_without_a_match_a_title_of_a_source_stays_in_either_language(
    client: TestClient, chosen: str
) -> None:
    translated = Text("De Nachtwacht", CURATOR, made_from="en", kept=False)
    give_texts(client, "title", en=Text("The Night Watch", THIS), nl=translated)
    before = stored_texts(client, "title")
    speak(client, chosen)
    fields = {"title": ("Nothing", CURATOR)}
    curate(client, Curation("unable-to-match", "Nothing.", fields=fields))
    assert stored_texts(client, "title") == before


def test_after_another_match_the_texts_of_the_old_one_are_outdated(
    client: TestClient,
) -> None:
    curate(client, matched("The Night Watch", THIS))
    give_texts(
        client,
        "title",
        en=Text("The Night Watch", THIS),
        nl=Text("De Nachtwacht", THIS),
        und=Text("Sunset One", FILE, from_name=True),
    )
    give_texts(
        client,
        "notes",
        en=Text("Found it.", CURATOR),
        nl=Text("Gevonden.", CURATOR, made_from="en"),
    )

    work = curate(client, matched("The Day Watch", OTHER, "Found another."))

    assert (work["title"], work["curators_notes"]) == (
        "The Day Watch",
        "Found another.",
    )
    assert outdated(client, "title") == {"en": False, "nl": True, "und": False}
    assert outdated(client, "notes") == {"en": False, "nl": True}
    speak(client, "nl")
    shown = detail(client)
    assert (shown["title"], shown["curators_notes"]) == ("De Nachtwacht", "Gevonden.")
    assert shown["texts"]["title"]["missing"] is True


def test_the_same_match_leaves_its_texts_in_other_languages(client: TestClient) -> None:
    give_texts(
        client,
        "title",
        en=Text("The Night Watch", THIS),
        nl=Text("De Nachtwacht", THIS),
    )

    give_texts(client, "description", nl=Text("Een groep.", ABOUT_THIS))
    english = Origin("curator", "Wikipedia", "https://en.wikipedia.org/wiki/Watch")
    fields = {
        "title": ("The Night Watch", THIS),
        "description": ("A company.", english),
    }

    curate(client, Curation("curated", "Found it.", fields=fields))

    assert outdated(client, "title") == {"en": False, "nl": False}
    assert outdated(client, "description") == {"en": False, "nl": False}


def test_a_new_match_shows_when_nobody_knows_the_language_of_its_title(
    client: TestClient,
) -> None:
    """An English title of the old one would go before it in every language."""
    curate(client, matched("The Night Watch", THIS))

    work = curate(client, matched("Nachtwacht", OWN_SOURCE))

    assert work["title"] == "Nachtwacht"
    assert titled(client) == {"und": "Nachtwacht"}


def test_its_reasons_are_in_the_language_in_which_it_wrote_them(
    client: TestClient,
) -> None:
    """They stand in the notes that are in the language of the catalog."""
    result = Candidate(
        source_id="wikidata",
        source="Wikidata",
        title="Day",
        artist=None,
        year=None,
        style=None,
        description=None,
        tags=(),
        picture=None,
        link=None,
        why={"en": "Another room", "nl": "Een andere kamer"},
    )
    found = Curation(
        "unable-to-match",
        "Niets gevonden.",
        candidates=(result,),
        artwalls_notes=(told("no-style-fits", why="Het is een foto."),),
        language="nl",
    )

    work = curate(client, found)

    assert work["artwalls_notes"] == [told("no-style-fits", why="Het is een foto.")]
    assert work["texts"]["notes"]["language"] == "nl"
    [considered] = work["curator_candidates"]
    assert considered["why"] == "Another room"
    # Saving something else leaves them as they are.
    save(client, {"year": 1642})
    speak(client, "nl")
    [considered] = detail(client)["curator_candidates"]
    assert considered["why"] == "Een andere kamer"
    assert work["artwalls_notes"] == detail(client)["artwalls_notes"]


def test_it_tells_how_many_works_lack_something(client: TestClient) -> None:
    """A work of art with a text, but none in that language, or an outdated one."""

    def lacking() -> dict[str, int]:
        found = {}
        for one in ("en", "nl"):
            speak(client, one)
            found[one] = language(client)["works_lacking"]
        speak(client, "en")
        return found

    # The name of a file is no title.
    assert lacking() == {"en": 0, "nl": 0}

    curate(client, matched("The Night Watch", THIS))
    assert lacking() == {"en": 0, "nl": 1}

    english = Text("The Night Watch", THIS)
    give_texts(client, "title", en=english, nl=Text("De Nachtwacht", THIS))
    # Its notes still are in English alone.
    assert lacking() == {"en": 0, "nl": 1}
    give_texts(client, "notes")
    assert lacking() == {"en": 0, "nl": 0}
    give_texts(client, "title", en=english, nl=Text("Wacht", THIS, "en", outdated=True))
    assert lacking() == {"en": 0, "nl": 1}
    give_texts(client, "title", en=english, nl=Text("", USER))
    assert lacking() == {"en": 0, "nl": 0}

    give_texts(client, "title", en=english)
    assert detail(client, SUNSET)["texts"]["title"]["missing"] is False
    assert lacking() == {"en": 0, "nl": 1}
    save(client, {"kind": "other"})
    assert lacking() == {"en": 0, "nl": 0}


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
