"""A title and a description for each language, as a user saves and clears them."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.artworks.origins import CURATOR, Origin
from artwall.artworks.texts import Text
from artwall.core.codes import told
from support.artist_names import by_user, call_artist, stored_names
from support.edit_requests import SUNSET, detail, save
from support.language_requests import speak
from support.pictures_to_add import mark
from support.told_codes import refused_fields
from support.work_texts import described, give_texts, titled

WIKIDATA = Origin("source", "Wikidata", "https://www.wikidata.org/wiki/Q1")
ENGLISH_TITLE = Text("The Night Watch", WIKIDATA)
FROM_FILE = "Sunset One"
USER_TYPED = Origin("user")


@pytest.fixture(autouse=True)
def of_art(client: TestClient) -> None:
    """Only art can lack a translation."""
    mark(client, "Albums", "art")


def test_a_title_shows_in_the_language_in_which_it_was_typed(
    client: TestClient,
) -> None:
    """Each detail looks for a text by itself."""
    save(client, {"title": "The Night Watch", "description": "A company goes out."})

    speak(client, "nl")
    typed = save(client, {"title": "De Nachtwacht"})

    assert (typed["title"], typed["description"]) == (
        "De Nachtwacht",
        "A company goes out.",
    )
    assert typed["texts"]["title"]["language"] == "nl"
    assert typed["texts"]["description"]["language"] == "en"
    speak(client, "en")
    assert detail(client)["title"] == "The Night Watch"
    speak(client, "nl")
    assert detail(client)["title"] == "De Nachtwacht"


def test_the_wall_shows_the_titles_of_the_chosen_language(
    client: TestClient,
) -> None:
    save(client, {"title": "The Night Watch"})
    speak(client, "nl")
    save(client, {"title": "De Nachtwacht"})

    def shown() -> str:
        items = client.get("/api/art").json()["items"]
        [title] = [one["title"] for one in items if one["relative_path"] == SUNSET]
        return str(title)

    assert shown() == "De Nachtwacht"
    speak(client, "en")
    assert shown() == "The Night Watch"


def test_the_request_can_tell_the_language_of_the_form(
    client: TestClient,
) -> None:
    """Somebody else switched since the form was opened in Dutch."""
    save(client, {"title": "The Night Watch"})

    saved = save(client, {"title": "De Nachtwacht", "language": "nl"})

    assert saved["title"] == "The Night Watch"
    speak(client, "nl")
    assert detail(client)["title"] == "De Nachtwacht"


def test_an_artist_typed_in_a_form_has_a_name_in_its_language(
    client: TestClient,
) -> None:
    save(client, {"artist": "Jheronimus Bosch", "language": "nl"})
    assert {"nl": by_user("Jheronimus Bosch")} in stored_names(client)


def test_a_language_that_is_not_offered_is_refused(client: TestClient) -> None:
    artwork_id = detail(client)["id"]
    changes = {"title": "Die Nachtwache", "language": "de"}
    response = client.patch(f"/api/art/{artwork_id}", json=changes)
    assert response.status_code == 422
    assert refused_fields(response) == {"language": told("language-not-offered")}


def test_what_a_user_leaves_alone_is_not_saved(client: TestClient) -> None:
    """The form can send a value that only shows for want of a Dutch one."""
    give_texts(client, "title", en=ENGLISH_TITLE)
    speak(client, "nl")

    saved = save(client, {"title": "The Night Watch", "year": 1642})

    assert saved["origins"]["title"] == WIKIDATA.as_dict()
    assert titled(client) == {"en": "The Night Watch"}
    assert saved["texts"]["title"]["missing"] is True


def test_correcting_only_a_translation_checks_the_work(client: TestClient) -> None:
    translated = Text("De Nachtwaker", CURATOR, made_from="en")
    give_texts(client, "title", en=ENGLISH_TITLE, nl=translated)

    saved = save(client, {"title": "De Nachtwacht", "language": "nl"})

    assert saved["curation_status"] == "checked-by-you"
    assert titled(client) == {"en": "The Night Watch", "nl": "De Nachtwacht"}


@pytest.mark.parametrize(
    ("origin", "is_outdated"), [(CURATOR, True), (Origin("user"), False)]
)
def test_a_translation_is_outdated_once_its_original_changes(
    client: TestClient, origin: Origin, is_outdated: bool
) -> None:
    give_texts(
        client,
        "description",
        en=Text("Ships.", CURATOR),
        nl=Text("Schepen.", origin, made_from="en"),
    )

    save(client, {"description": "Ships that leave."})

    speak(client, "nl")
    facts = detail(client)["texts"]["description"]
    assert detail(client)["description"] == "Schepen."
    assert (facts["outdated"], facts["missing"]) == (is_outdated, is_outdated)
    assert facts["made_from"] == "en"


def test_the_title_of_a_file_stays_below_the_one_that_a_user_types(
    client: TestClient,
) -> None:
    """Nobody knows its language, so any other text goes before it. It is only the name of
    the file, so the one that was typed cannot be cleared for it."""
    assert detail(client)["texts"]["title"]["language"] == "und"

    save(client, {"title": "Avondkleuren", "language": "nl"})

    assert titled(client) == {"und": FROM_FILE, "nl": "Avondkleuren"}
    assert detail(client)["title"] == "Avondkleuren"
    changes = {"title": "", "language": "nl"}
    response = client.patch(f"/api/art/{detail(client)['id']}", json=changes)
    assert refused_fields(response) == {"title": told("title-missing")}


def found_in(work: dict[str, Any], *fields: str) -> dict[str, Any]:
    """Return what a form sends that uses the details of another work."""
    return {
        **{field: work[field] for field in fields},
        "found": {field: work["id"] for field in fields},
    }


def test_a_text_that_was_found_shows_and_keeps_its_language(
    client: TestClient,
) -> None:
    other = "Albums/Nested/Blue-Ray.png"
    give_texts(client, "title", path=other, en=ENGLISH_TITLE)
    save(client, {"title": "Avondkleuren", "language": "nl"})
    speak(client, "nl")

    used = save(client, found_in(detail(client, other), "title"))

    assert used["title"] == "The Night Watch"
    assert used["origins"]["title"] == WIKIDATA.as_dict()
    assert titled(client) == {"en": "The Night Watch", "und": FROM_FILE}
    assert used["texts"]["title"]["missing"] is True


def test_a_text_of_another_work_keeps_the_language_that_it_has_there(
    client: TestClient,
) -> None:
    """The Curator wrote it, which alone does not tell the language."""
    other = "Albums/Nested/Blue-Ray.png"
    give_texts(client, "description", path=other, nl=Text("Schepen.", CURATOR))

    used = save(client, found_in(detail(client, other), "description"))

    assert used["origins"]["description"] == CURATOR.as_dict()
    assert described(client) == {"nl": "Schepen."}


def test_the_same_words_from_elsewhere_can_tell_their_language(
    client: TestClient,
) -> None:
    other = "Albums/Nested/Blue-Ray.png"
    give_texts(client, "title", path=other, en=ENGLISH_TITLE)
    give_texts(client, "title", und=Text(ENGLISH_TITLE.text, USER_TYPED))

    save(client, found_in(detail(client, other), "title"))

    assert titled(client) == {"en": "The Night Watch"}
    assert detail(client)["origins"]["title"] == WIKIDATA.as_dict()


def test_a_title_that_the_curator_kept_tells_so(client: TestClient) -> None:
    kept = Text("Guernica", CURATOR, made_from="en", kept=True)
    give_texts(client, "title", en=Text("Guernica", WIKIDATA), nl=kept)
    speak(client, "nl")
    assert detail(client)["texts"]["title"]["kept"] is True


def test_a_text_that_was_found_never_replaces_one_of_a_user_in_another_language(
    client: TestClient,
) -> None:
    other = "Albums/Nested/Blue-Ray.png"
    give_texts(client, "title", path=other, en=ENGLISH_TITLE)
    save(client, {"title": "My evening"})
    speak(client, "nl")

    used = save(client, found_in(detail(client, other), "title"))

    assert used["title"] == "The Night Watch"
    assert titled(client)["en"] == "My evening"


def test_a_work_can_be_asked_for_as_a_form_in_another_language_has_it(
    client: TestClient,
) -> None:
    """Somebody goes on with a draft from before a switch."""
    save(client, {"title": "The Night Watch", "artist": "Hieronymus Bosch"})
    call_artist(client, "Hieronymus Bosch", nl="Jheronimus Bosch")
    save(client, {"title": "De Nachtwacht", "language": "nl"})
    address = f"/api/art/{detail(client)['id']}"

    asked = client.get(address, params={"language": "nl"}).json()

    assert (asked["title"], asked["artist"]) == ("De Nachtwacht", "Jheronimus Bosch")
    assert asked["texts"]["title"]["next"] == {
        "text": "The Night Watch",
        "language": "en",
    }
    assert detail(client)["title"] == "The Night Watch"
    refused = client.get(address, params={"language": "de"})
    assert refused.status_code == 422


def test_a_work_tells_its_texts_in_the_languages_of_artwall(client: TestClient) -> None:
    """To compare what a source has with. What is about an earlier match says nothing,
    and neither does another title than those."""
    texts = {
        "en": Text("Night Watch", WIKIDATA, outdated=True),
        "nl": Text("De Nachtwacht", WIKIDATA),
        "de": Text("Die Nachtwache", WIKIDATA),
        "und": Text("IMG 1", WIKIDATA),
    }
    give_texts(client, "title", **texts)
    speak(client, "nl")
    assert detail(client)["texts"]["title"]["by_language"] == {"nl": "De Nachtwacht"}
    assert detail(client)["texts"]["description"]["by_language"] == {}
