"""Artists whom nothing surely shows to be one, or whose names a user typed as well."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from support.artist_names import (
    artists,
    by_user,
    catalog_of,
    from_museum,
    match_artist,
    stored_names,
    told_by_wikidata,
)
from support.client import rescan
from support.curator_runs import mark_folders
from support.edit_requests import BLUE_RAY, SUNSET, detail, save
from support.files import make_image
from support.language_requests import speak
from support.list_requests import total

DAWN, WAVE = "Albums/Dawn.jpg", "Albums/Wave.jpg"
FATHER, SON = "Jan Brueghel", "Jan Brueghel II"
SON_TOLD = told_by_wikidata(2, en=SON, nl=FATHER)


@pytest.fixture(autouse=True)
def of_art(client: TestClient) -> None:
    mark_folders(client, {"Albums": "art"})


def wave_by(client: TestClient, art_root: Path, artist: str) -> None:
    """Add a work whose file tells its artist."""
    make_image(art_root / WAVE, (3, 2, 1))
    told = json.dumps({"artist": artist})
    (art_root / WAVE).with_suffix(".json").write_text(told, encoding="utf-8")
    rescan(client)


@pytest.mark.parametrize("by_file", [True, False])
def test_a_name_that_a_user_typed_after_a_source_or_a_file_is_not_lost(
    client: TestClient, art_root: Path, by_file: bool
) -> None:
    if by_file:
        wave_by(client, art_root, "Rembrandt")
    else:
        match_artist(client, DAWN, from_museum(en="Rembrandt"))
    save(client, {"artist": "Rembrandt"}, BLUE_RAY)
    told = told_by_wikidata(1, en="Rembrandt van Rijn", nl="Rembrandt")

    match_artist(client, SUNSET, told)

    assert detail(client, BLUE_RAY)["artist"] == "Rembrandt"
    assert artists(client)["Rembrandt"] == 3


@pytest.mark.parametrize("before_it_was_kept", [True, False])
def test_two_whose_names_a_user_typed_after_a_source_stay_two(
    client: TestClient, art_root: Path, before_it_was_kept: bool
) -> None:
    """Also when only the works tell that a user typed them, as in older catalogs."""
    make_image(art_root / WAVE, (3, 2, 1))
    rescan(client)
    velours = "Jan Brueghel de Velours"
    match_artist(client, SUNSET, from_museum(en=FATHER))
    match_artist(client, DAWN, from_museum(en=velours))
    save(client, {"artist": FATHER}, BLUE_RAY)
    save(client, {"artist": velours}, WAVE)
    assert stored_names(client) == [{"en": by_user(FATHER)}, {"en": by_user(velours)}]
    if before_it_was_kept:
        with catalog_of(client) as connection:
            connection.execute(
                'UPDATE entry_texts SET origin = \'{"type": "file"}\''
                " WHERE part = 'name' AND origin LIKE '%\"user\"%'"
            )

    match_artist(client, DAWN, told_by_wikidata(1, en=velours, nl=FATHER))

    assert artists(client) == {FATHER: 2, velours: 2}


def test_a_name_that_is_taken_over_is_not_the_users(client: TestClient) -> None:
    """A user who chooses the English name while Artwall speaks Dutch does not say that
    it is the Dutch one."""
    match_artist(client, SUNSET, from_museum(en="Titian"))
    speak(client, "nl")

    save(client, {"artist": "Titian"}, DAWN)

    assert stored_names(client) == [{"en": by_user("Titian")}]


def test_a_father_does_not_get_the_id_of_his_son(
    client: TestClient, art_root: Path
) -> None:
    """Wikidata calls the son by the name of the father in Dutch."""
    wave_by(client, art_root, FATHER)
    match_artist(client, SUNSET, SON_TOLD)
    save(client, {"artist": FATHER}, BLUE_RAY)

    match_artist(client, BLUE_RAY, SON_TOLD)

    assert artists(client) == {FATHER: 2, SON: 1, None: 1}


def test_the_same_id_does_not_make_a_father_and_a_son_one(client: TestClient) -> None:
    match_artist(client, SUNSET, told_by_wikidata(1, en=FATHER))

    match_artist(client, DAWN, told_by_wikidata(1, en=SON))

    assert artists(client) == {FATHER: 1, SON: 1, None: 1}


def test_an_artist_whose_first_name_tells_less_still_learns_the_others(
    client: TestClient,
) -> None:
    told = told_by_wikidata(1, en=FATHER, nl=SON)

    match_artist(client, SUNSET, told)
    match_artist(client, DAWN, told)

    assert artists(client) == {FATHER: 2, None: 1}
    assert stored_names(client)[0]["nl"] == (SON, "source")


@pytest.mark.parametrize("typed", [True, False])
def test_a_name_that_somebody_has_in_another_language_does_not_make_him_his_son(
    client: TestClient, typed: bool
) -> None:
    match_artist(client, SUNSET, SON_TOLD)

    if typed:
        shown = save(client, {"artist": FATHER}, DAWN)["artist"]
    else:
        shown = match_artist(client, DAWN, from_museum(en=FATHER))

    assert shown == FATHER
    assert artists(client) == {SON: 1, FATHER: 1, None: 1}


def test_a_file_with_the_name_of_the_father_is_not_by_the_son(
    client: TestClient, art_root: Path
) -> None:
    match_artist(client, SUNSET, SON_TOLD)
    # An address from when Artwall spoke Dutch still leads to him.
    assert total(client, artist=FATHER) == 1

    wave_by(client, art_root, FATHER)

    assert detail(client, WAVE)["artist"] == FATHER
