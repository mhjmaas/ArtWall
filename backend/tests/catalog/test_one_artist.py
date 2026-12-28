"""What a source tells about an artist, and when that makes two artists one. A wrong
combination cannot be undone."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from artwall.artworks.origins import CURATOR
from artwall.artworks.told_artist import ToldArtist
from support.artist_names import (
    RIJKSMUSEUM,
    artists,
    by_user,
    call_artist,
    forget_the_language,
    from_museum,
    in_dutch,
    match_artist,
    stored_names,
    told_by_wikidata,
)
from support.client import rescan
from support.curator_runs import mark_folders
from support.edit_requests import BLUE_RAY, SUNSET, detail, save
from support.files import make_image
from support.language_requests import speak
from support.list_requests import saved_search, search, total

DAWN = "Albums/Dawn.jpg"
BOSCH, JHERONIMUS = "Hieronymus Bosch", "Jheronimus Bosch"


@pytest.fixture(autouse=True)
def of_art(client: TestClient) -> None:
    mark_folders(client, {"Albums": "art"})


def works_of_each(client: TestClient) -> list[int]:
    """Return how many works each artist has, also those of one name."""
    options = client.get("/api/art/options").json()["artists"]
    return sorted(one["count"] for one in options)


def test_the_same_id_makes_two_artists_one(client: TestClient) -> None:
    match_artist(client, SUNSET, told_by_wikidata(1, en=BOSCH))
    save(client, {"artist": "El Bosco"}, DAWN)

    match_artist(client, DAWN, told_by_wikidata(1, en="El Bosco", nl=JHERONIMUS))

    assert in_dutch(client) == {JHERONIMUS: 2, None: 1}
    [names] = stored_names(client)
    # What a user typed goes before a source.
    assert names == {"en": by_user("El Bosco"), "nl": (JHERONIMUS, "source")}


def test_the_one_who_was_there_first_keeps_the_name_of_a_source(
    client: TestClient,
) -> None:
    match_artist(client, SUNSET, told_by_wikidata(1, en="Hokusai"))

    shown = match_artist(client, DAWN, told_by_wikidata(1, en="Katsushika Hokusai"))

    assert shown == "Hokusai"
    assert artists(client) == {"Hokusai": 2, None: 1}
    # The other name still means the artist: in an address, typed, and from a source.
    assert total(client, artist="Katsushika Hokusai") == 2
    saved = save(client, {"artist": "Katsushika Hokusai"}, BLUE_RAY)
    assert saved["artist"] == "Hokusai"


def test_the_one_who_stays_is_spelled_as_before(
    client: TestClient, art_root: Path
) -> None:
    make_image(art_root / "Albums/Wave.jpg", (3, 2, 1))
    (art_root / "Albums/Wave.json").write_text('{"artist": "Bosch, Hieronymus"}')
    match_artist(client, SUNSET, told_by_wikidata(1, en=BOSCH))
    rescan(client)
    assert artists(client) == {BOSCH: 1, "Bosch, Hieronymus": 1, None: 2}

    match_artist(client, DAWN, told_by_wikidata(1, en=BOSCH, nl="Bosch, Hieronymus"))

    assert artists(client) == {BOSCH: 3, None: 1}


@pytest.mark.parametrize(
    "told",
    [
        told_by_wikidata(1, en=BOSCH, nl=JHERONIMUS),
        from_museum(en=BOSCH, nl=JHERONIMUS),
    ],
    ids=["with an ID", "without one"],
)
def test_exactly_that_name_from_a_source_makes_two_artists_one(
    client: TestClient, art_root: Path, told: ToldArtist
) -> None:
    """With the missing works and the saved searches of both."""
    match_artist(client, SUNSET, from_museum(en=JHERONIMUS))
    match_artist(client, BLUE_RAY, from_museum(en=JHERONIMUS))
    search(client, "By him", artists=[JHERONIMUS])
    search(client, "By both", artists=[JHERONIMUS, "~none"])
    away = art_root.with_name("away.png")
    (art_root / BLUE_RAY).rename(away)
    rescan(client)

    assert match_artist(client, DAWN, told) == JHERONIMUS

    assert artists(client) == {JHERONIMUS: 2}
    assert total(client, collection="saved-search:By him") == 2
    assert saved_search(client, "By both")["artists"] == [JHERONIMUS, "~none"]
    away.rename(art_root / BLUE_RAY)
    rescan(client)
    assert artists(client) == {JHERONIMUS: 3}
    assert len(stored_names(client)) == 1


def test_saved_searches_and_missing_works_of_the_one_who_goes_follow(
    client: TestClient, art_root: Path
) -> None:
    match_artist(client, SUNSET, told_by_wikidata(1, en=BOSCH))
    match_artist(client, DAWN, from_museum(en="El Bosco"))
    match_artist(client, BLUE_RAY, from_museum(en="El Bosco"))
    search(client, "Of him", artists=["El Bosco"])
    search(client, "Of both", artists=["El Bosco", BOSCH])
    away = art_root.with_name("away.png")
    (art_root / BLUE_RAY).rename(away)
    rescan(client)

    match_artist(client, DAWN, told_by_wikidata(1, en=BOSCH, nl="El Bosco"))

    assert artists(client) == {BOSCH: 2}
    for name in ("Of him", "Of both"):
        assert saved_search(client, name)["artists"] == [BOSCH]
        assert total(client, collection=f"saved-search:{name}") == 2
    away.rename(art_root / BLUE_RAY)
    rescan(client)
    assert detail(client, BLUE_RAY)["artist"] == BOSCH


@pytest.mark.parametrize("same", ["John Smith", "john  SMITH"])
def test_different_ids_are_never_one_also_with_the_same_name(
    client: TestClient, same: str
) -> None:
    match_artist(client, SUNSET, told_by_wikidata(1, en="John Smith", nl="Jan Smid"))
    match_artist(client, DAWN, told_by_wikidata(2, en=same, nl="Jan Smid"))

    assert works_of_each(client) == [1, 1, 1]
    # Each goes on with their own works, also when a name is all that is stored.
    match_artist(client, BLUE_RAY, told_by_wikidata(2, en="John Smith"))
    assert works_of_each(client) == [1, 2]
    save(client, {"year": 1900}, BLUE_RAY)
    assert works_of_each(client) == [1, 2]
    # A source without an ID cannot tell which of them it is.
    match_artist(client, BLUE_RAY, from_museum(en="J. Smith", nl="John Smith"))
    assert works_of_each(client) == [1, 1, 1]


def test_a_work_goes_to_the_other_one_of_its_name_with_another_match(
    client: TestClient,
) -> None:
    match_artist(client, SUNSET, told_by_wikidata(1, en="John Smith"))
    match_artist(client, DAWN, told_by_wikidata(1, en="John Smith"))

    match_artist(client, DAWN, told_by_wikidata(2, en="John Smith"))

    assert works_of_each(client) == [1, 1, 1]


def test_who_a_user_typed_stays_when_a_match_is_by_a_namesake(
    client: TestClient,
) -> None:
    match_artist(client, SUNSET, told_by_wikidata(1, en="John Smith"))
    save(client, {"artist": "John Smith"}, DAWN)

    match_artist(client, DAWN, told_by_wikidata(2, en="John Smith", nl="Jan Smid"))

    assert artists(client) == {"John Smith": 2, None: 1}
    assert stored_names(client) == [{"en": ("John Smith", "source")}]


@pytest.mark.parametrize("typed_before", [False, True])
def test_two_with_different_names_of_a_user_in_one_language_stay_two(
    client: TestClient, typed_before: bool
) -> None:
    """So does one typed before anybody told the language of a name."""
    save(client, {"artist": BOSCH})
    save(client, {"artist": "El Bosco"}, DAWN)
    if typed_before:
        forget_the_language(client, BOSCH)
    match_artist(client, SUNSET, told_by_wikidata(1, en=BOSCH))

    match_artist(client, DAWN, told_by_wikidata(1, en="El Bosco", nl=BOSCH))

    assert artists(client) == {BOSCH: 1, "El Bosco": 1, None: 1}


def test_names_that_a_user_typed_in_two_languages_are_both_kept(
    client: TestClient,
) -> None:
    save(client, {"artist": BOSCH})
    speak(client, "nl")
    save(client, {"artist": "Jeroen Bosch"}, DAWN)
    speak(client, "en")

    match_artist(client, SUNSET, told_by_wikidata(1, en=BOSCH, nl="Jeroen Bosch"))

    assert stored_names(client) == [
        {"en": by_user(BOSCH), "nl": by_user("Jeroen Bosch")}
    ]
    assert artists(client) == {BOSCH: 2, None: 1}


@pytest.mark.parametrize("artist_id", [None, "Q1"])
def test_a_name_that_only_the_curator_gave_combines_nobody(
    client: TestClient, artist_id: str | None
) -> None:
    """Neither one who has it, nor the work of a match with one who has it."""
    match_artist(client, SUNSET, from_museum(en="Jan de Oude"))
    call_artist(client, "Jan de Oude", origin=CURATOR, nl="Jan the Elder")

    told = ToldArtist({"en": "Jan the Elder"}, RIJKSMUSEUM, artist_id)
    assert match_artist(client, DAWN, told) == "Jan the Elder"
    told = ToldArtist({"en": "Old Jan", "nl": "Jan the Elder"}, RIJKSMUSEUM, artist_id)
    match_artist(client, BLUE_RAY, told)

    assert artists(client) == {"Jan de Oude": 1, "Jan the Elder": 2}


def test_a_match_that_is_not_confirmed_combines_nobody_and_gives_no_id(
    client: TestClient,
) -> None:
    match_artist(client, SUNSET, from_museum(en=JHERONIMUS))
    unsure = told_by_wikidata(1, False, en=BOSCH, nl=JHERONIMUS)

    assert match_artist(client, DAWN, unsure) == BOSCH
    match_artist(client, BLUE_RAY, told_by_wikidata(1, en="El Bosco"))
    assert artists(client) == {JHERONIMUS: 1, BOSCH: 1, "El Bosco": 1}

    # Once it is confirmed, it does.
    match_artist(client, DAWN, told_by_wikidata(1, en=BOSCH, nl=JHERONIMUS))
    assert len(stored_names(client)) == 1


def test_two_artists_who_share_a_name_stay_two_when_a_source_tells_only_that(
    client: TestClient,
) -> None:
    """It says nothing about whether the father and the son are one person."""
    match_artist(client, SUNSET, from_museum(en="Jan Brueghel"))
    match_artist(client, DAWN, from_museum(en="Jan Brueghel II"))
    call_artist(client, "Jan Brueghel II", nl="Jan Brueghel")

    match_artist(client, BLUE_RAY, from_museum(en="Jan Brueghel", nl="Jan Brueghel"))

    assert artists(client) == {"Jan Brueghel": 2, "Jan Brueghel II": 1}


def test_a_father_and_a_son_stay_two_when_a_source_calls_one_as_the_other(
    client: TestClient,
) -> None:
    match_artist(client, SUNSET, from_museum(en="Jan Brueghel II", nl="Jan Brueghel"))
    father = told_by_wikidata(1, en="Jan Brueghel the Elder", nl="Jan Brueghel")

    match_artist(client, DAWN, father)

    assert artists(client) == {
        "Jan Brueghel II": 1,
        "Jan Brueghel the Elder": 1,
        None: 1,
    }


def test_a_file_with_the_name_of_who_became_another_one_follows(
    client: TestClient, art_root: Path
) -> None:
    match_artist(client, SUNSET, told_by_wikidata(1, en="Hokusai"))
    match_artist(client, DAWN, told_by_wikidata(1, en="Katsushika Hokusai"))
    make_image(art_root / "Albums/Wave.jpg", (3, 2, 1))
    (art_root / "Albums/Wave.json").write_text('{"artist": "Katsushika Hokusai"}')
    rescan(client)

    assert detail(client, "Albums/Wave.jpg")["artist"] == "Hokusai"

    # A name goes with the last work of its artist.
    for path in (SUNSET, DAWN, "Albums/Wave.jpg"):
        save(client, {"artist": None}, path)
    saved = save(client, {"artist": "Katsushika Hokusai"})
    assert saved["artist"] == "Katsushika Hokusai"
