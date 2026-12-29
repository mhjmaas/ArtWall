"""Test helpers for an order that the Curator carries out: what it lacks before, and what
came of it."""

from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient

from artwall.artworks.origins import CURATOR
from artwall.artworks.texts import Text
from support.edit_requests import save
from support.fake_wikidata import Wikidata
from support.list_requests import add, change, entry, lists
from support.translating import (
    BRIDGE,
    HARVEST,
    MILL,
    at_wikidata,
    finished,
    know,
    match,
    order,
)
from support.work_texts import give_texts

ABOUT_SWELL = "The sea in motion, when there is a lot of wind."


def texts_from_before(client: TestClient, wikidata: Wikidata) -> None:
    """Give three works an English title, of which Wikidata knows one in Dutch, with
    descriptions, and one of them a tag of the user with a sentence."""
    know(wikidata, "Q10", "The Harvest", "De oogst")
    know(wikidata, "Q11", "The Mill")
    know(wikidata, "Q12", "The Bridge")
    for path, title, item in (
        (HARVEST, "The Harvest", "Q10"),
        (MILL, "The Mill", "Q11"),
        (BRIDGE, "The Bridge", "Q12"),
    ):
        match(client, path, title, at_wikidata(wikidata, item))
        described = Text(f"The painting shows {title} on a hot day in June.", CURATOR)
        give_texts(client, "description", path, en=described)
        give_texts(client, "notes", path)
    add(client, "tags", "Swell")
    change(client, "tags", "Swell", description=ABOUT_SWELL)
    save(client, {"tags": ["Swell"]}, MILL)


def carried_out(client: TestClient, language: str = "nl") -> dict[str, Any]:
    """Order everything, and return what is told once that is done."""
    order(client, language)
    return finished(client)


def tag(client: TestClient, name: str) -> dict[str, Any]:
    """Return a tag of the lists by the name that it shows."""
    return entry(lists(client), "tags", name)
