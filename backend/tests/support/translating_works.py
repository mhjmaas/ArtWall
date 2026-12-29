"""Test helpers for a work that the Curator translates, with a scripted model."""

from __future__ import annotations

import json
from typing import Any

from fastapi.testclient import TestClient

from artwall.artworks.origins import CURATOR, Origin
from artwall.artworks.texts import Text
from support.edit_requests import detail
from support.scripted_model import Script, Turn
from support.translating import HARVEST, until
from support.work_texts import give_texts, stored_texts

MUSEUM = Origin("source", "Chicago", "https://museum.example/1")
DESCRIPTION = (
    "The painting shows a field at harvest time. Two women bind the corn, and a cart"
    " waits by the road. Van Gogh painted it in 1888, on a hot day in June."
)
BESCHRIJVING = (
    "Het schilderij toont een akker in de oogsttijd. Twee vrouwen binden het koren en"
    " een kar wacht langs de weg. Van Gogh schilderde het in 1888, op een hete dag in"
    " juni."
)
NOTES = "I found the painting by its picture. Your file has another title."
NOTITIES = (
    "Ik vond het schilderij aan de afbeelding. Je bestand heeft een andere titel."
)
ALL = {"title": "De oogst", "description": BESCHRIJVING, "notes": NOTITIES}


def saving(**given: Any) -> Turn:
    """A turn that saves translations."""
    return [("save_translation", given)]


def naming(*names: str, **more: Any) -> Turn:
    """A turn that saves names, in the order in which they were asked for."""
    given = [
        {"number": number, "name": name, **more}
        for number, name in enumerate(names, start=1)
    ]
    return [("save_names", {"names_given": given})]


def in_english(client: TestClient, path: str = HARVEST) -> None:
    """Give a work its texts in English, as an earlier match left them."""
    title = Text("The Harvest", MUSEUM)
    description = Text(DESCRIPTION, Origin("curator", MUSEUM.name, MUSEUM.link))
    give_texts(client, "title", path, en=title)
    give_texts(client, "description", path, en=description)
    give_texts(client, "notes", path, en=Text(NOTES, CURATOR))


def ask(client: TestClient, path: str = HARVEST, language: str = "nl") -> bool:
    """Press the button of a work, and return whether it waits then."""
    work = detail(client, path)["id"]
    answer = client.post(
        "/api/translations/work", json={"id": work, "language": language}
    )
    assert answer.status_code == 202, answer.text
    waits: bool = answer.json()["waits"]
    return waits


def state(client: TestClient, path: str = HARVEST) -> tuple[bool, bool]:
    """Return whether the page of a work says that something is missing, and that it
    waits for that."""
    told = detail(client, path)["translation"]
    return told["is_missing"], told["waits"]


def translated(client: TestClient, path: str = HARVEST) -> None:
    """Press the button of a work, and wait until it waits no more."""
    ask(client, path)
    until(lambda: not state(client, path)[1])


def words(
    client: TestClient, language: str = "nl", path: str = HARVEST
) -> dict[str, str | None]:
    """Return what the catalog has of a work in a language."""
    found = {}
    for part in ("title", "description", "notes"):
        one = stored_texts(client, part, path).get(language)  # type: ignore[arg-type]
        found[part] = None if one is None else one.text
    return found


def told(script: Script) -> dict[str, Any]:
    """Return what the model got to translate."""
    content = script.first_request()[0].parts[0].content  # type: ignore[union-attr]
    text = content if isinstance(content, str) else str(content[0])
    found: dict[str, Any] = json.loads(text.partition("as JSON:\n")[2])
    return found
