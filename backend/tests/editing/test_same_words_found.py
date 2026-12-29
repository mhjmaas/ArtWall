"""Taking over a text whose words show already, for want of one in the language of the
form."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.artworks.origins import Origin
from artwall.artworks.texts import Text
from support.edit_requests import BLUE_RAY, detail, save
from support.language_requests import speak
from support.pictures_to_add import mark
from support.work_texts import described, give_texts, stored_texts, titled

OURS, THEIRS = Origin("source", "Ours"), Origin("source", "Theirs")
TYPED = Origin("user")


@pytest.fixture(autouse=True)
def in_dutch(client: TestClient) -> None:
    mark(client, "Albums", "art")
    speak(client, "nl")


def use(client: TestClient, field: str = "title") -> dict[str, Any]:
    """Take a text of the other work, as a form in Dutch shows it."""
    other = detail(client, BLUE_RAY)
    return save(client, {field: other[field], "found": {field: other["id"]}})


def test_each_text_stays_in_the_language_that_it_has_there(client: TestClient) -> None:
    """The words are a Dutch title there, and only the English one here."""
    give_texts(client, "title", en=Text("Nympheas", OURS))
    theirs = {"en": Text("Water Lilies", THEIRS), "nl": Text("Nympheas", THEIRS)}
    give_texts(client, "title", BLUE_RAY, **theirs)

    use(client)

    assert stored_texts(client, "title") == theirs


def test_a_users_text_with_the_same_words_is_left_alone(client: TestClient) -> None:
    """And it does not become a Dutch one, so it can still be translated."""
    give_texts(client, "title", en=Text("Nympheas", TYPED))
    give_texts(client, "title", BLUE_RAY, en=Text("Nympheas", THEIRS))

    used = use(client)

    assert stored_texts(client, "title") == {"en": Text("Nympheas", TYPED)}
    assert used["texts"]["title"]["missing"] is True


def test_the_same_words_in_no_known_language_say_nothing_new(
    client: TestClient,
) -> None:
    give_texts(client, "title", en=Text("Nympheas", TYPED))
    give_texts(client, "title", BLUE_RAY, und=Text("Nympheas", THEIRS))

    use(client)

    assert titled(client) == {"en": "Nympheas"}


def test_a_text_that_the_user_emptied_in_another_language_stays_empty(
    client: TestClient,
) -> None:
    """The one that shows then is kept in the language of the form."""
    give_texts(client, "description", en=Text("", TYPED), nl=Text("Lelies.", OURS))
    give_texts(client, "description", BLUE_RAY, en=Text("Lilies.", THEIRS))

    used = use(client, "description")

    assert used["description"] == "Lilies."
    assert described(client) == {"en": "", "nl": "Lilies."}
