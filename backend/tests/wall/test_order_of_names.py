"""The one order that names have, on the wall, among the filters, and in the lists."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from support.artist_names import call_artist, groups
from support.edit_requests import BLUE_RAY, SUNSET, save
from support.language_requests import speak

# Without capitals and accents: first signs, then whole numbers, and then letters.
IN_ORDER = [
    "‘t Hooft",
    "’Zoo",
    "3 sisters",
    "12 apostles",
    "Étretat",
    "Etude 2",
    "Étude 10",
    "Études",
    "Øresund",
    "Zee",
    "Zoo",
]


def names_of(options: list[dict[str, Any]]) -> list[str | None]:
    return [one["name"] for one in options]


@pytest.mark.parametrize("kind", ["tags", "collections"])
def test_the_filters_and_the_wall_have_one_order(client: TestClient, kind: str) -> None:
    names = sorted(IN_ORDER, key=len)
    save(client, {kind: names})
    # A saved search stands among the collections.
    if kind == "collections":
        client.post("/api/saved-searches", json={"name": "Euros"}).raise_for_status()

    params = {"group": kind.removesuffix("s")}
    sections = client.get("/api/art/sections", params=params).json()["sections"]
    on_the_wall = [one["name"] for one in sections if one["name"] is not None]
    assert on_the_wall == names_of(client.get("/api/art/options").json()[kind])
    expected = [*IN_ORDER]
    if kind == "collections":
        expected.insert(IN_ORDER.index("Øresund"), "Euros")
    assert on_the_wall == expected
    listed = names_of(client.get("/api/lists").json()[kind])
    assert [one for one in listed if one in IN_ORDER] == IN_ORDER


def test_an_artist_stands_by_the_name_on_the_screen(client: TestClient) -> None:
    save(client, {"artist": "Hieronymus Bosch"}, SUNSET)
    save(client, {"artist": "Ingres"}, BLUE_RAY)
    call_artist(client, "Hieronymus Bosch", nl="Jheronimus Bosch")

    def both() -> tuple[list[str | None], list[str | None]]:
        options = client.get("/api/art/options").json()["artists"]
        return names_of(options), [name for name, _ in groups(client)]

    english = ["Hieronymus Bosch", "Ingres", None]
    assert both() == (english, english)
    speak(client, "nl")
    dutch = ["Ingres", "Jheronimus Bosch", None]
    assert both() == (dutch, dutch)
