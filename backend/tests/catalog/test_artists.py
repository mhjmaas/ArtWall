"""Artists, each of whom is one for all of their works, with a name for each language."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from artwall.artworks.origins import Origin
from artwall.catalog.saving.curation import Curation
from support.artist_names import (
    WIKIDATA,
    artists,
    by_user,
    call_artist,
    groups,
    stored_names,
)
from support.client import ClientFactory, rescan
from support.curator_runs import mark_folders
from support.edit_requests import BLUE_RAY, SUNSET, USER, detail, save
from support.files import make_image
from support.language_requests import speak
from support.list_requests import lists, saved_search, search, total

DAWN = "Albums/Dawn.jpg"
BOSCH, JHERONIMUS = "Hieronymus Bosch", "Jheronimus Bosch"


@pytest.fixture
def bosch(client: TestClient) -> TestClient:
    """Two works by Bosch, who has a Dutch name too, and one by Jan Steen."""
    save(client, {"artist": BOSCH})
    save(client, {"artist": BOSCH}, DAWN)
    save(client, {"artist": "Jan Steen"}, BLUE_RAY)
    call_artist(client, BOSCH, nl=JHERONIMUS)
    return client


def curate(client: TestClient, path: str, artist: str, origin: Origin) -> str:
    """Let the Curator save the artist of a work, and return the name that shows."""
    found = Curation("curated", "Found it.", fields={"artist": (artist, origin)})
    catalog = client.app.state.catalog  # type: ignore[attr-defined]
    catalog.save_curation(detail(client, path)["id"], found)
    shown: str = detail(client, path)["artist"]
    return shown


def test_a_name_in_another_language_shows_everywhere_after_a_switch(
    bosch: TestClient,
) -> None:
    client = bosch
    # In English, nothing tells that there is another name. Bosch is before Steen.
    assert artists(client) == {BOSCH: 2, "Jan Steen": 1}
    assert groups(client) == [(BOSCH, 2), ("Jan Steen", 1)]

    speak(client, "nl")

    assert [detail(client, one)["artist"] for one in (SUNSET, DAWN, BLUE_RAY)] == [
        JHERONIMUS,
        JHERONIMUS,
        "Jan Steen",
    ]
    wall = client.get("/api/art").json()["items"]
    assert [one["artist"] for one in wall].count(JHERONIMUS) == 2
    # Sorted by the name that shows.
    options = client.get("/api/art/options").json()["artists"]
    assert [one["name"] for one in options] == ["Jan Steen", JHERONIMUS]
    assert groups(client) == [("Jan Steen", 1), (JHERONIMUS, 2)]
    # An address or a user can still have the other name.
    for name in (BOSCH, JHERONIMUS):
        assert total(client, artist=name) == 2
        assert groups(client, artist=name) == [(JHERONIMUS, 2)]
        assert total(client, q=name) == 2

    speak(client, "en")
    assert groups(client) == [(BOSCH, 2), ("Jan Steen", 1)]


def test_who_said_who_made_a_work_is_apart_from_who_gave_the_name(
    bosch: TestClient,
) -> None:
    assert detail(bosch)["origins"]["artist"] == USER
    assert stored_names(bosch) == [
        {"en": by_user(BOSCH), "nl": (JHERONIMUS, "source")},
        {"en": by_user("Jan Steen")},
    ]


def test_another_artist_for_a_work_leaves_the_others_alone(bosch: TestClient) -> None:
    client = bosch
    speak(client, "nl")

    saved = save(client, {"artist": "Pieter Bruegel"})

    assert saved["artist"] == "Pieter Bruegel"
    assert detail(client, DAWN)["artist"] == JHERONIMUS
    speak(client, "en")
    assert detail(client)["artist"] == "Pieter Bruegel"
    assert detail(client, DAWN)["artist"] == BOSCH
    assert stored_names(client)[0]["nl"] == (JHERONIMUS, "source")
    assert stored_names(client)[-1] == {"nl": by_user("Pieter Bruegel")}


@pytest.mark.parametrize("name", [BOSCH, JHERONIMUS, "jheronimus  bosch"])
def test_a_name_in_any_language_means_the_artist_who_has_it(
    bosch: TestClient, name: str
) -> None:
    save(bosch, {"artist": name}, BLUE_RAY)

    assert artists(bosch) == {BOSCH: 3}
    speak(bosch, "nl")
    assert artists(bosch) == {JHERONIMUS: 3}


def test_no_artist_counts_in_every_language(bosch: TestClient) -> None:
    client = bosch
    speak(client, "nl")

    save(client, {"artist": None})

    for language in ("nl", "en"):
        speak(client, language)
        cleared = detail(client)
        assert (cleared["artist"], cleared["origins"]["artist"]) == (None, USER)
        assert artists(client)[None] == 1
    assert total(client, artist="~none") == 1


def test_two_artists_of_one_name_stay_apart(bosch: TestClient, art_root: Path) -> None:
    """Whatever happens to their works, and to the saved searches, meanwhile."""
    client = bosch
    search(client, "Of Steen", artists=["Jan Steen"])
    search(client, "Of Bosch", artists=[BOSCH])
    call_artist(client, "Jan Steen", nl=JHERONIMUS)
    speak(client, "nl")
    assert groups(client) == [(JHERONIMUS, 2), (JHERONIMUS, 1)]
    options = client.get("/api/art/options").json()["artists"]
    assert options == [
        {"name": JHERONIMUS, "count": 2},
        {"name": JHERONIMUS, "count": 1},
    ]
    keys = client.get("/api/art/sections", params={"group": "artist"}).json()
    assert len({one["key"] for one in keys["sections"]}) == 2

    for path in (SUNSET, DAWN, BLUE_RAY):
        save(client, {"title": "Aan het water", "artist": JHERONIMUS}, path)
    away = art_root.parent / "Blue-Ray.png"
    shutil.move(art_root / BLUE_RAY, away)
    rescan(client)
    shutil.move(away, art_root / BLUE_RAY)
    make_image(art_root / SUNSET, (4, 5, 6))
    rescan(client)
    for name, count in (("Of Steen", 1), ("Of Bosch", 2)):
        kept = {**saved_search(client, name), "query": "water"}
        client.put(f"/api/saved-searches/{name}", json=kept).raise_for_status()
        assert total(client, collection=f"saved-search:{name}") == count

    speak(client, "en")
    assert detail(client, BLUE_RAY)["artist"] == "Jan Steen"
    assert artists(client) == {BOSCH: 2, "Jan Steen": 1}
    assert saved_search(client, "Of Steen")["artists"] == ["Jan Steen"]


def test_an_artist_whose_last_work_gets_another_one_is_gone(
    bosch: TestClient,
) -> None:
    client = bosch
    save(client, {"artist": BOSCH}, BLUE_RAY)

    assert artists(client) == {BOSCH: 3}
    assert [one["en"] for one in stored_names(client)] == [by_user(BOSCH)]

    mark_folders(client, {"Albums": "art"})
    save(client, {"artist": None}, BLUE_RAY)
    assert curate(client, SUNSET, "Jan Steen", WIKIDATA) == BOSCH  # The user's stays.
    save(client, {"artist": None})
    save(client, {"artist": None}, DAWN)
    assert artists(client) == {None: 3}
    assert stored_names(client) == []


def test_an_artist_stays_as_long_as_anything_has_them(
    client: TestClient, art_root: Path
) -> None:
    save(client, {"artist": "Of a search"})
    save(client, {"artist": "Missing"}, BLUE_RAY)
    search(client, "Kept", artists=["Of a search"])
    (art_root / BLUE_RAY).rename(art_root.with_name("away.png"))
    rescan(client)
    save(client, {"artist": None})
    assert artists(client) == {None: 2}
    assert len(stored_names(client)) == 2
    assert saved_search(client, "Kept")["artists"] == ["Of a search"]

    client.delete("/api/saved-searches/Kept").raise_for_status()
    assert [*stored_names(client)[0].values()] == [by_user("Missing")]
    gone = client.delete("/api/scan/missing", params={"works": 1, "copies": 0})
    assert gone.is_success, gone.text

    assert stored_names(client) == []


def test_the_artist_of_a_deleted_work_goes_with_it(client: TestClient) -> None:
    work = save(client, {"artist": "Jan Steen"})
    told = {
        "sha256": work["sha256"],
        "places": [one["relative_path"] for one in work["places"]],
    }
    answer = client.request("DELETE", f"/api/art/{work['id']}", json=told)
    assert answer.is_success, answer.text

    assert artists(client) == {None: 2}
    assert stored_names(client) == []


def test_a_name_in_other_capitals_is_the_same_artist(client: TestClient) -> None:
    """Who corrects it for a work that has the artist corrects it for all works. A name
    in capitals gives way to one that is not."""
    save(client, {"artist": "Claude Monet"})
    save(client, {"artist": "claude monet"}, DAWN)
    assert artists(client) == {"Claude Monet": 2, None: 1}

    save(client, {"artist": "Claude MONET"})
    assert detail(client, DAWN)["artist"] == "Claude MONET"

    save(client, {"artist": "Claude Monet"}, BLUE_RAY)
    assert artists(client) == {"Claude Monet": 3}
    assert len(stored_names(client)) == 1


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

        assert curate(client, BLUE_RAY, "Jan Steen", WIKIDATA) == "Jan Steen"

        assert artists(client) == {"Jan Steen": 3}
        assert stored_names(client)[0]["en"] == ("Jan Steen", "source")


@pytest.mark.parametrize(
    ("origin", "language"),
    [
        (WIKIDATA, "en"),
        (Origin("source", "WikiArt"), "en"),
        (Origin("source", "The Met", "https://www.metmuseum.org/art/1"), "en"),
        (Origin("source", "My museum", "https://www.artic.edu/artworks/1"), "en"),
        (Origin("source", "Rijksmuseum", "https://id.rijksmuseum.nl/1"), "und"),
        (Origin("source", "blog.example", "https://blog.example/met"), "und"),
        (Origin("source", "Mine", "https://notwikidata.org/wiki/Q1"), "und"),
    ],
)
def test_the_language_of_a_new_name_is_what_its_source_speaks(
    client: TestClient, origin: Origin, language: str
) -> None:
    mark_folders(client, {"Albums": "art"})
    speak(client, "nl")

    assert curate(client, SUNSET, "Jan Steen", origin) == "Jan Steen"

    assert stored_names(client) == [{language: ("Jan Steen", "source")}]


def test_a_name_from_before_still_means_the_artist(
    art_root: Path, client_factory: ClientFactory
) -> None:
    """Nobody gives up the name of an artist, as they do that of a tag."""
    sidecar = (art_root / SUNSET).with_suffix(".json")
    sidecar.write_text(json.dumps({"artist": "Titiaan"}), encoding="utf-8")
    with client_factory() as client:
        call_artist(client, "Titiaan", en="Titian")

        save(client, {"artist": "Titiaan"}, BLUE_RAY)

        assert detail(client, BLUE_RAY)["artist"] == "Titian"
        assert artists(client) == {"Titian": 2, None: 1}


def test_artists_are_in_no_list(bosch: TestClient) -> None:
    found = lists(bosch)
    assert set(found) >= {"styles", "tags", "collections"}
    assert BOSCH not in json.dumps(found)
