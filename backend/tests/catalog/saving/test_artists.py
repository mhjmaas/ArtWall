"""Which spelling of an artist's name the Curator goes on with."""

from __future__ import annotations

import pytest

from artwall.catalog.saving.artists import KnownArtist, KnownArtists


def known(*artists: tuple[str, int] | tuple[str, int, bool]) -> KnownArtists:
    return KnownArtists(
        KnownArtist(one[0], one[1], len(one) == 3 and one[2]) for one in artists
    )


@pytest.mark.parametrize("name", ["Jan ASSELIJN", "Asselijn, Jan", "jan asselijn"])
def test_the_same_name_is_spelled_as_the_art_has_it(name: str) -> None:
    artists = known(("Claude Monet", 9), ("Jan Asselijn", 2))

    assert artists.spelling_of(name) == "Jan Asselijn"
    assert artists.like(name) == []


def test_a_users_spelling_goes_before_the_most_used_one() -> None:
    artists = known(("Paul Cezanne", 9), ("Paul Cézanne", 1, True))

    assert artists.spelling_of("Cézanne, Paul") == "Paul Cézanne"


def test_a_name_in_capitals_is_used_only_when_there_is_no_other() -> None:
    assert known(("Jan ASSELIJN", 9), ("Jan Asselijn", 1)).spelling_of(
        "Asselijn, Jan"
    ) == ("Jan Asselijn")
    assert known(("Jan ASSELIJN", 9)).spelling_of("Jan Asselijn") == "Jan Asselijn"
    assert known(("Jan ASSELIJN", 9)).spelling_of("ASSELIJN, Jan") == "Jan ASSELIJN"
    assert known(("Jan BOL", 9), ("Jan Bol", 5)).spelling_of("Bol, Jan") == "Jan Bol"
    assert known(("BOL, Jan", 9)).spelling_of("Jan Bol") == "Jan Bol"
    assert known(("Hiroshige II", 9)).spelling_of("hiroshige ii") == "Hiroshige II"
    assert known(("JMW Turner", 9)).spelling_of("jmw turner") == "JMW Turner"


def test_alike_names_are_offered_and_not_taken_over() -> None:
    artists = known(
        ("Jan ASSELIJN", 3), ("Asselijn, Jan", 2), ("Jan Steen", 2), ("Unknown", 4)
    )

    assert artists.spelling_of("Jan Asselyn") is None
    assert artists.like("Jan Asselyn") == [KnownArtist("Asselijn, Jan", 5, False)]


def test_names_of_files_count_least() -> None:
    from_files = KnownArtist("Paul Cezanne", 9, only_in_file_names=True)
    told = KnownArtist("Cézanne, Paul", 1)

    assert KnownArtists([from_files]).spelling_of("Paul Cézanne") is None
    assert KnownArtists([from_files]).like("Paul Cézanne") == []
    assert KnownArtists([from_files, told]).spelling_of("PAUL CEZANNE") == told.name
    assert KnownArtists([from_files]).like("Paul Cezane") == [from_files]


def test_names_without_words_are_never_the_same() -> None:
    assert known(("?", 1)).spelling_of("!") is None
    assert known(("?", 1)).like("!") == []
