"""The names of an artist in every language after a user said that another one is of the
same artist."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from support.artist_names import (
    artists,
    by_user,
    call_artist,
    forget_the_language,
    from_museum,
    in_dutch,
    match_artist,
    stored_names,
)
from support.edit_requests import SUNSET, save
from support.language_requests import speak
from support.list_requests import total
from support.same_artist import (
    BOSCH,
    DAWN,
    JHERONIMUS,
    NIGHT,
    REMBRANDT,
    RIJN,
    WAVE,
    ask,
    say_yes,
)

pytestmark = pytest.mark.usefixtures("five_works")


def test_the_names_of_the_one_who_stays_win(client: TestClient) -> None:
    """Whoever gave them: that is what the line says. In a language that only the other
    one had, that name goes on."""
    match_artist(client, WAVE, from_museum(en=REMBRANDT))
    save(client, {"artist": RIJN})
    call_artist(client, RIJN, nl="Rembrandt Harmenszoon")

    say_yes(client, REMBRANDT)

    assert stored_names(client) == [
        {"en": by_user(REMBRANDT), "nl": ("Rembrandt Harmenszoon", "source")}
    ]


def test_a_name_from_before_artwall_knew_languages_goes_on_to_show_in_english(
    client: TestClient,
) -> None:
    for path in (SUNSET, WAVE):
        save(client, {"artist": BOSCH}, path)
    forget_the_language(client, BOSCH)
    speak(client, "nl")

    say_yes(client, JHERONIMUS)

    assert artists(client) == {JHERONIMUS: 2, None: 3}
    speak(client, "en")
    assert artists(client) == {BOSCH: 2, None: 3}


def test_somebody_who_only_uses_english_corrects_such_a_name_for_good(
    client: TestClient,
) -> None:
    for path in (SUNSET, WAVE):
        save(client, {"artist": RIJN}, path)
    forget_the_language(client, RIJN)

    say_yes(client, REMBRANDT)

    assert artists(client) == in_dutch(client) == {REMBRANDT: 2, None: 3}


def test_two_such_names_become_one_name(rembrandts: TestClient) -> None:
    client = rembrandts
    for name in (RIJN, REMBRANDT):
        forget_the_language(client, name)

    say_yes(client, REMBRANDT)

    assert artists(client) == in_dutch(client) == {REMBRANDT: 4, None: 1}
    assert total(client, artist=RIJN) == 4


def test_a_name_that_the_other_artist_has_in_another_language(
    bosch: TestClient,
) -> None:
    """The question tells the name that the works will really get."""
    client = bosch
    call_artist(client, BOSCH, nl=JHERONIMUS)
    save(client, {"artist": "El Bosco"}, NIGHT)
    question = ask(client, BOSCH, NIGHT)
    assert question is not None
    assert (question["kind"], question["called"]) == ("two-artists", JHERONIMUS)

    assert say_yes(client, BOSCH, NIGHT)["artist"] == JHERONIMUS

    assert artists(client) == {JHERONIMUS: 4, None: 1}
    assert total(client, artist="El Bosco") == 4
    speak(client, "en")
    assert artists(client) == {BOSCH: 4, None: 1}


def test_the_name_is_in_the_language_of_the_form(bosch: TestClient) -> None:
    """Also when Artwall was switched while it was open."""
    client = bosch
    speak(client, "en")

    saved = say_yes(client, JHERONIMUS, language="nl")

    assert saved["artist"] == BOSCH
    assert in_dutch(client) == {JHERONIMUS: 3, None: 2}
    question = ask(client, BOSCH, language="nl")
    assert question is not None
    assert (question["kind"], question["artist_name"]) == ("own-name", JHERONIMUS)
    assert ask(client, BOSCH) is None
    say_yes(client, BOSCH, language="nl")
    assert in_dutch(client) == {BOSCH: 3, None: 2}


def test_two_become_one_in_the_language_of_the_form(client: TestClient) -> None:
    match_artist(client, WAVE, from_museum(en=BOSCH, nl=JHERONIMUS))
    save(client, {"artist": "El Bosco"})
    save(client, {"artist": "El Bosco"}, DAWN)

    say_yes(client, JHERONIMUS, language="nl")

    # In English, what the user typed there stays, as this work had it.
    assert artists(client) == {"El Bosco": 3, None: 2}
    assert in_dutch(client) == {JHERONIMUS: 3, None: 2}


def test_a_name_that_says_that_it_is_a_son_can_be_the_same_artist(
    client: TestClient,
) -> None:
    """Artwall never takes the one for the other by itself, but the user can."""
    match_artist(client, SUNSET, from_museum(en="Jan Brueghel II"))
    match_artist(client, WAVE, from_museum(en="Jan Brueghel II"))

    say_yes(client, "Jan Brueghel", language="nl")

    assert artists(client) == {"Jan Brueghel II": 2, None: 3}
    assert in_dutch(client) == {"Jan Brueghel": 2, None: 3}


def test_a_name_in_other_capitals_is_spelled_as_the_user_does(
    rembrandts: TestClient,
) -> None:
    assert say_yes(rembrandts, "REMBRANDT")["artist"] == "REMBRANDT"
    assert artists(rembrandts) == {"REMBRANDT": 4, None: 1}


@pytest.mark.parametrize("other", ["source", "user", "from before too"])
def test_a_name_from_before_shows_in_english_when_two_become_one(
    client: TestClient, other: str
) -> None:
    """The one who stays was typed before Artwall knew languages, and gets the works of
    somebody else in a Dutch form."""
    for path in (WAVE, NIGHT):
        save(client, {"artist": REMBRANDT}, path)
    if other == "source":
        match_artist(client, SUNSET, from_museum(en=RIJN))
    else:
        save(client, {"artist": RIJN})
    forget_the_language(client, REMBRANDT)
    if other == "from before too":
        forget_the_language(client, RIJN)
    speak(client, "nl")

    say_yes(client, REMBRANDT)

    assert artists(client) == {REMBRANDT: 3, None: 2}
    speak(client, "en")
    # What a user typed goes before a source, and ours goes first of two of a user.
    assert artists(client) == {REMBRANDT: 3, None: 2}
    assert total(client, artist=RIJN) == 3


@pytest.mark.parametrize("ours", ["en", "nl"])
def test_the_name_from_before_of_the_one_who_goes(
    client: TestClient, ours: str
) -> None:
    """English goes on with it when the one who stays has no English name."""
    match_artist(client, WAVE, from_museum(**{ours: REMBRANDT}))
    save(client, {"artist": RIJN})
    forget_the_language(client, RIJN)
    speak(client, "nl")

    say_yes(client, REMBRANDT)

    assert artists(client) == {REMBRANDT: 2, None: 3}
    speak(client, "en")
    assert artists(client) == {REMBRANDT if ours == "en" else RIJN: 2, None: 3}
