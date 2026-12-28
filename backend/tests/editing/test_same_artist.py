"""Another name for the artist of a work: whether it is the same artist, and what a yes
changes."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from support.artist_names import (
    artists,
    by_user,
    call_artist,
    from_museum,
    in_dutch,
    match_artist,
    stored_names,
    told_by_wikidata,
)
from support.client import rescan
from support.edit_requests import BLUE_RAY, SUNSET, detail, save
from support.language_requests import speak
from support.list_requests import saved_search, search, total
from support.same_artist import (
    BOSCH,
    DAWN,
    JHERONIMUS,
    NIGHT,
    REMBRANDT,
    RIJN,
    WAVE,
    ask,
    hang_five_works,
    say_yes,
    three_by_bosch,
    two_rembrandts,
)


@pytest.fixture(autouse=True)
def five_works(client: TestClient, art_root: Path) -> None:
    hang_five_works(client, art_root)


@pytest.fixture
def bosch(client: TestClient) -> TestClient:
    three_by_bosch(client)
    return client


@pytest.fixture
def rembrandts(client: TestClient) -> TestClient:
    two_rembrandts(client)
    return client


def test_a_new_name_can_be_what_the_same_artist_is_called(bosch: TestClient) -> None:
    client = bosch
    question = ask(client, JHERONIMUS)
    assert question is not None
    assert question["kind"] == "new-name"
    assert (question["artist_name"], question["called"]) == (BOSCH, JHERONIMUS)
    # This work is not among them.
    assert (question["other"], question["other_works"]) == (None, 2)
    # Asking changes nothing.
    assert artists(client) == {BOSCH: 3, None: 2}

    saved = say_yes(client, JHERONIMUS)

    assert saved["artist"] == JHERONIMUS
    assert "one_artist_now" not in saved
    assert artists(client) == {JHERONIMUS: 3, None: 2}
    assert stored_names(client) == [
        {"en": (BOSCH, "source"), "nl": by_user(JHERONIMUS)}
    ]
    speak(client, "en")
    assert artists(client) == {BOSCH: 3, None: 2}


def test_without_a_yes_only_this_work_changes(bosch: TestClient) -> None:
    save(bosch, {"artist": JHERONIMUS})
    assert artists(bosch) == {BOSCH: 2, JHERONIMUS: 1, None: 2}


def test_an_artist_can_be_called_what_another_language_calls_them(
    bosch: TestClient,
) -> None:
    client = bosch
    call_artist(client, BOSCH, nl=JHERONIMUS)
    question = ask(client, BOSCH)
    assert question is not None
    assert question["kind"] == "own-name"
    assert (question["artist_name"], question["called"]) == (JHERONIMUS, BOSCH)
    assert (question["other"], question["other_works"]) == (None, 2)

    # Without a yes, that name is known already, and the artist keeps the other one.
    assert save(client, {"artist": BOSCH})["artist"] == JHERONIMUS
    assert artists(client) == {JHERONIMUS: 3, None: 2}

    assert say_yes(client, BOSCH)["artist"] == BOSCH
    assert artists(client) == {BOSCH: 3, None: 2}
    assert stored_names(client) == [{"en": by_user(BOSCH), "nl": by_user(BOSCH)}]
    # The Dutch name is not lost: it still leads to him.
    assert total(client, artist=JHERONIMUS) == 3
    again = ask(client, JHERONIMUS)
    assert again is not None and again["kind"] == "own-name"


def test_two_artists_become_one_after_a_yes(rembrandts: TestClient) -> None:
    client = rembrandts
    question = ask(client, REMBRANDT)
    assert question is not None
    assert question["kind"] == "two-artists"
    assert (question["artist_name"], question["called"]) == (RIJN, REMBRANDT)
    assert question["other"] not in (None, question["artist"])
    # One more work gets the name.
    assert question["other_works"] == 1

    saved = say_yes(client, REMBRANDT)

    assert saved["artist"] == REMBRANDT
    assert saved["one_artist_now"] == [REMBRANDT, RIJN]
    assert artists(client) == {REMBRANDT: 4, None: 1}
    assert in_dutch(client) == {REMBRANDT: 4, None: 1}
    # A name that a user typed is never lost.
    assert total(client, artist=RIJN) == 4
    assert save(client, {"artist": RIJN}, BLUE_RAY)["artist"] == REMBRANDT


def test_without_a_yes_two_artists_stay_two(rembrandts: TestClient) -> None:
    save(rembrandts, {"artist": REMBRANDT})
    assert artists(rembrandts) == {RIJN: 1, REMBRANDT: 3, None: 1}


@pytest.mark.parametrize("path", [SUNSET, WAVE])
def test_the_last_work_of_an_artist_takes_the_names_along(
    client: TestClient, path: str
) -> None:
    """Whichever of the two was there first."""
    save(client, {"artist": RIJN})
    save(client, {"artist": REMBRANDT}, WAVE)
    [other] = {RIJN, REMBRANDT} - {detail(client, path)["artist"]}
    question = ask(client, other, path)
    assert question is not None and question["other_works"] == 0

    assert say_yes(client, other, path)["artist"] == other

    assert artists(client) == {other: 2, None: 3}
    for name in (RIJN, REMBRANDT):
        assert total(client, artist=name) == 2


@pytest.mark.parametrize("name", [REMBRANDT, "Rembrandt Harmensz."])
def test_missing_works_and_saved_searches_follow(
    client: TestClient, art_root: Path, name: str
) -> None:
    """When two become one, and when an artist only gets another name."""
    for path in (SUNSET, DAWN):
        save(client, {"artist": RIJN}, path)
    save(client, {"artist": REMBRANDT}, WAVE)
    search(client, "By him", artists=[RIJN])
    search(client, "By others", artists=[RIJN, REMBRANDT, "~none"])
    away = art_root.with_name("away.jpg")
    (art_root / DAWN).rename(away)
    rescan(client)
    question = ask(client, name)
    # What is not on the wall does not count.
    assert question is not None and question["other_works"] == 0

    say_yes(client, name)

    works = artists(client)[name]
    assert saved_search(client, "By him")["artists"] == [name]
    others = [name] if name == REMBRANDT else [name, REMBRANDT]
    assert saved_search(client, "By others")["artists"] == [*others, "~none"]
    assert total(client, collection="saved-search:By him") == works
    away.rename(art_root / DAWN)
    rescan(client)
    assert detail(client, DAWN)["artist"] == name
    assert artists(client)[name] == works + 1


@pytest.mark.parametrize(
    ("before", "typed"),
    [
        (None, REMBRANDT),
        (RIJN, ""),
        (RIJN, "  "),
        (RIJN, RIJN),
        # That corrects the spelling on all works without a question.
        (RIJN, "rembrandt  VAN Rijn"),
    ],
)
def test_there_is_nothing_to_ask(
    client: TestClient, before: str | None, typed: str
) -> None:
    save(client, {"artist": before})
    assert ask(client, typed) is None


def test_wikidata_can_know_that_they_are_two(client: TestClient) -> None:
    match_artist(client, SUNSET, told_by_wikidata(1, en="Claude Monet"))
    match_artist(client, WAVE, told_by_wikidata(2, en="Édouard Manet"))
    match_artist(client, NIGHT, from_museum(en="Manet"))

    assert ask(client, "Édouard Manet") is None
    # Nobody knows that of this one, so it is asked after a correction too.
    question = ask(client, "Manet")
    assert question is not None and question["kind"] == "two-artists"


def test_two_with_one_id_are_known_to_be_one_by_the_one_who_stays(
    client: TestClient,
) -> None:
    match_artist(client, SUNSET, told_by_wikidata(1, en=RIJN))
    save(client, {"artist": REMBRANDT}, WAVE)

    say_yes(client, REMBRANDT)

    # The ID went along, so somebody else with another one is another artist.
    match_artist(client, NIGHT, told_by_wikidata(2, en="Rembrandt Peale"))
    assert ask(client, "Rembrandt Peale") is None
