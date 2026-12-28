"""How the name of an artist is spelled, when it is given in other capitals. That is no
other artist."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from artwall.artworks.origins import Origins
from artwall.catalog.saving.edit import ArtworkEdit, EditedFields
from support.artist_names import (
    WIKIDATA,
    artists,
    by_user,
    call_artist,
    curate_artist,
    stored_names,
)
from support.client import ClientFactory
from support.curator_runs import mark_folders
from support.edit_requests import BLUE_RAY, SUNSET, detail, save
from support.language_requests import speak

DAWN = "Albums/Dawn.jpg"


def test_the_user_who_saves_a_name_in_other_capitals_spells_it_for_all_works(
    client: TestClient,
) -> None:
    """On any work, and also over a spelling that a user typed before."""
    save(client, {"artist": "Claude Monet"})
    for path, name in ((DAWN, "claude monet"), (DAWN, "Claude MONET")):
        assert save(client, {"artist": name}, path)["artist"] == name
        assert detail(client)["artist"] == name

    assert save(client, {"artist": "Claude Monet"}, BLUE_RAY)["artist"] == (
        "Claude Monet"
    )
    assert artists(client) == {"Claude Monet": 3}
    assert len(stored_names(client)) == 1


def test_a_name_in_another_language_is_spelled_where_it_is(client: TestClient) -> None:
    """It does not become the name in the language that the user has."""
    save(client, {"artist": "Hieronymus Bosch"})
    call_artist(client, "Hieronymus Bosch", nl="Jheronimus Bosch")

    save(client, {"artist": "Jheronimus BOSCH"}, BLUE_RAY)

    assert detail(client, BLUE_RAY)["artist"] == "Hieronymus Bosch"
    assert stored_names(client)[0] == {
        "en": by_user("Hieronymus Bosch"),
        "nl": by_user("Jheronimus BOSCH"),
    }


def test_a_user_spells_a_name_in_the_language_that_they_have(
    client: TestClient,
) -> None:
    save(client, {"artist": "Jan STEEN"})
    speak(client, "nl")
    assert save(client, {"artist": "Jan Steen"})["artist"] == "Jan Steen"
    assert stored_names(client) == [
        {"en": by_user("Jan STEEN"), "nl": by_user("Jan Steen")}
    ]


@pytest.mark.parametrize("language", ["en", "nl"])
def test_a_spelling_that_a_user_takes_over_from_a_source_wins_too(
    client: TestClient, language: str
) -> None:
    speak(client, language)
    save(client, {"artist": "claude monet"})
    work = detail(client)["id"]
    fields: EditedFields = {"artist": "Claude Monet"}
    edit = ArtworkEdit(fields, Origins(fields={"artist": WIKIDATA}))
    catalog = client.app.state.catalog  # type: ignore[attr-defined]

    catalog.save_edit(work, edit)

    assert detail(client)["artist"] == "Claude Monet"


def test_a_source_never_replaces_what_a_user_spelled(client: TestClient) -> None:
    mark_folders(client, {"Albums": "art"})
    save(client, {"artist": "Claude MONET"})

    assert curate_artist(client, DAWN, "Claude Monet", WIKIDATA) == "Claude MONET"
    assert curate_artist(client, BLUE_RAY, "claude monet", WIKIDATA) == "Claude MONET"


def test_a_source_spells_a_name_that_only_files_told(
    art_root: Path, client_factory: ClientFactory
) -> None:
    for path, name in ((SUNSET, "JAN STEEN"), (DAWN, "Jan STEEN")):
        sidecar = (art_root / path).with_suffix(".json")
        sidecar.write_text(json.dumps({"artist": name}), encoding="utf-8")
    with client_factory() as client:
        mark_folders(client, {"Albums": "art"})
        assert [*artists(client).values()] == [2, 1]
        [names] = stored_names(client)
        assert {*names} == {"und"} and names["und"][1] == "file"

        assert curate_artist(client, BLUE_RAY, "Jan Steen", WIKIDATA) == "Jan Steen"

        assert artists(client) == {"Jan Steen": 3}
        assert stored_names(client)[0]["en"] == ("Jan Steen", "source")
