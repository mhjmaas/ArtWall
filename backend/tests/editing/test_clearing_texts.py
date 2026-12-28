"""What is left when a user empties a title or a description, in each language."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from artwall.artworks.origins import CURATOR, Origin
from artwall.artworks.texts import Text
from artwall.core.codes import told
from support.edit_requests import USER, detail, save
from support.language_requests import speak
from support.pictures_to_add import mark
from support.told_codes import refused_fields
from support.work_texts import described, give_texts, titled

WIKIDATA = Origin("source", "Wikidata", "https://www.wikidata.org/wiki/Q1")
ENGLISH_TITLE = Text("The Night Watch", WIKIDATA)
USER_TYPED = Origin("user")


@pytest.fixture(autouse=True)
def of_art(client: TestClient) -> None:
    """Only art can lack a translation."""
    mark(client, "Albums", "art")


def test_a_description_stays_empty_in_that_language_only(client: TestClient) -> None:
    save(client, {"description": "A company goes out."})
    speak(client, "nl")

    cleared = save(client, {"description": None})

    assert cleared["description"] is None
    assert cleared["origins"]["description"] == USER
    assert cleared["texts"]["description"] == {
        "language": "nl",
        "others": ["en"],
        "by_language": {"en": "A company goes out."},
        "made_from": None,
        "kept": False,
        "outdated": False,
        "missing": False,
    }
    speak(client, "en")
    assert detail(client)["description"] == "A company goes out."


def test_a_title_shows_the_next_one(client: TestClient) -> None:
    give_texts(client, "title", en=ENGLISH_TITLE, nl=Text("De Nachtwaker", CURATOR))
    speak(client, "nl")

    cleared = save(client, {"title": ""})

    assert cleared["title"] == "The Night Watch"
    assert cleared["texts"]["title"]["language"] == "en"
    assert cleared["texts"]["title"]["missing"] is False
    assert titled(client) == {"en": "The Night Watch", "nl": ""}


@pytest.mark.parametrize("language", ["en", "nl"])
def test_the_only_title_cannot_be_cleared(client: TestClient, language: str) -> None:
    artwork_id = detail(client)["id"]
    changes = {"title": "", "language": language}
    response = client.patch(f"/api/art/{artwork_id}", json=changes)
    assert response.status_code == 422
    assert refused_fields(response) == {"title": told("title-missing")}


@pytest.mark.parametrize(
    ("titles", "form", "shows"),
    [
        ({"en": "The Night Watch", "nl": "Fout"}, "nl", ("The Night Watch", "en")),
        ({"en": "Wrong", "nl": "De Nachtwacht"}, "en", ("De Nachtwacht", "nl")),
        # The English one shows for want of a Dutch one, and goes on to.
        ({"en": "The Night Watch"}, "nl", ("The Night Watch", "en")),
        ({"und": "The Night Watch", "nl": "Fout"}, "nl", ("The Night Watch", "und")),
    ],
)
def test_the_title_that_shows_next_is_told_before(
    client: TestClient,
    titles: dict[str, str],
    form: str,
    shows: tuple[str, str],
) -> None:
    """The form has it in grey in the empty field."""
    texts = {one: Text(title, USER_TYPED) for one, title in titles.items()}
    give_texts(client, "title", **texts)
    speak(client, form)

    told_before = detail(client)["texts"]["title"]["next"]
    cleared = save(client, {"title": ""})

    assert (told_before["text"], told_before["language"]) == shows
    assert (cleared["title"], cleared["title_language"]) == shows
    # Nobody has to fill in one again, the Curator neither.
    assert titled(client)[form] == ""


@pytest.mark.parametrize("before", [USER_TYPED, Origin("file")])
def test_what_was_corrected_in_english_is_no_other_title(
    client: TestClient, before: Origin
) -> None:
    """Artwall was only in English when somebody typed it, so a correction says that
    it was wrong."""
    give_texts(client, "title", und=Text("The Nite Watch", before))
    save(client, {"title": "The Night Watch"})

    facts = detail(client)["texts"]["title"]
    address = f"/api/art/{detail(client)['id']}"
    response = client.patch(address, json={"title": ""})

    assert facts["next"] is None
    assert refused_fields(response) == {"title": told("title-missing")}


def test_a_text_of_which_the_language_is_not_known_goes_completely(
    client: TestClient,
) -> None:
    give_texts(client, "description", und=Text("Ships.", Origin("user")))
    speak(client, "nl")
    assert detail(client)["description"] == "Ships."

    assert save(client, {"description": None})["description"] is None

    speak(client, "en")
    cleared = detail(client)
    assert cleared["description"] is None
    assert cleared["texts"]["description"]["missing"] is False
    assert described(client) == {"nl": ""}


def test_a_cleared_original_leaves_its_translation_as_it_is(
    client: TestClient,
) -> None:
    give_texts(
        client,
        "description",
        en=Text("Ships.", CURATOR),
        nl=Text("Schepen.", CURATOR, made_from="en"),
    )
    save(client, {"description": None})
    speak(client, "nl")
    assert detail(client)["texts"]["description"]["outdated"] is False


def test_a_description_that_was_corrected_in_english_does_not_come_back(
    client: TestClient,
) -> None:
    """It was emptied without a word, so it is not to show after a switch either."""
    give_texts(client, "description", und=Text("Old wrong boats.", Origin("file")))
    save(client, {"description": "Boats."})

    save(client, {"description": None})

    assert detail(client)["description"] is None
    speak(client, "nl")
    assert detail(client)["description"] is None


def test_an_old_description_stays_below_one_in_another_language(
    client: TestClient,
) -> None:
    """The Dutch one is a translation, and not a correction."""
    give_texts(client, "description", und=Text("Boats.", USER_TYPED))
    save(client, {"description": "Boten.", "language": "nl"})

    save(client, {"description": None, "language": "nl"})

    assert detail(client)["description"] == "Boats."
    speak(client, "nl")
    assert detail(client)["description"] is None
