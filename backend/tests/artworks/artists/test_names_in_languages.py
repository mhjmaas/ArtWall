"""Telling artists apart by names in English, Dutch, German, French, Spanish, and
Italian, whose words are all compared together."""

from __future__ import annotations

from itertools import combinations

import pytest

from artwall.artworks.artists.alike import AlikeArtists
from artwall.artworks.artists.names import (
    is_nobody,
    same_artist,
    tell_apart,
    written_out,
)
from support.names_in_languages import (
    ATTRIBUTED,
    BY_ANOTHER,
    DA_VINCI,
    NAMES,
    NOBODY,
    SAME,
    THE_ELDER,
    THE_YOUNGER,
    TWO,
)

REMBRANDT = "Rembrandt van Rijn"


def are_same(one: str, other: str) -> bool:
    """Tell whether two names are of the same artist, in whatever order they come."""
    [answer] = {same_artist(one, other), same_artist(other, one)}
    return answer


@pytest.mark.parametrize("name", sum(BY_ANOTHER.values(), ()))
def test_a_follower_a_copy_and_a_workshop_are_somebody_else(name: str) -> None:
    assert not are_same(name, "Rembrandt")
    assert not are_same(name, REMBRANDT)
    assert tell_apart([name], [REMBRANDT])
    assert written_out(name) != written_out("Rembrandt")
    assert are_same(name, name)


@pytest.mark.parametrize("name", ATTRIBUTED.values())
def test_an_attributed_work_is_by_the_artist(name: str) -> None:
    assert are_same(name, REMBRANDT)
    assert not tell_apart([name], [REMBRANDT])


@pytest.mark.parametrize("ages", [THE_ELDER, THE_YOUNGER], ids=["elder", "younger"])
def test_an_age_is_the_same_in_every_language(ages: dict[str, str]) -> None:
    for one, other in combinations(ages.values(), 2):
        assert are_same(one, other)
        assert written_out(one) == written_out(other)
        assert not tell_apart([one], [other])


@pytest.mark.parametrize("elder", THE_ELDER.values())
@pytest.mark.parametrize("younger", THE_YOUNGER.values())
def test_a_father_is_not_his_son(elder: str, younger: str) -> None:
    assert not are_same(elder, younger)
    assert tell_apart([elder], [younger])
    assert written_out(elder) != written_out(younger)
    assert AlikeArtists([elder]).like(younger) == []


@pytest.mark.parametrize(("one", "other"), SAME)
def test_names_of_the_same_artist(one: str, other: str) -> None:
    assert are_same(one, other)


@pytest.mark.parametrize(("one", "other"), TWO)
def test_names_of_two_artists(one: str, other: str) -> None:
    assert not are_same(one, other)


def test_an_italian_copy_never_becomes_the_artist_without_asking() -> None:
    """Names that are written out the same are taken for one artist."""
    for copy in ("da Rembrandt", "Rembrandt, da"):
        assert written_out(copy) != written_out("Rembrandt")
        assert tell_apart([copy], ["Rembrandt"])
    assert written_out("da Leonardo da Vinci") != written_out("Leonardo da Vinci")
    assert tell_apart(["da Leonardo da Vinci"], ["Leonardo da Vinci"])


@pytest.mark.parametrize("name", DA_VINCI)
def test_leonardo_is_himself(name: str) -> None:
    assert not tell_apart([name], ["Leonardo"])
    assert not tell_apart(["Vinci"], [name])
    assert are_same(name, "Vinci")


@pytest.mark.parametrize("name", sum(NOBODY.values(), ()))
def test_nobody_is_nobody_in_every_language(name: str) -> None:
    assert is_nobody(name)


@pytest.mark.parametrize("name", NAMES)
def test_a_name_is_somebody(name: str) -> None:
    assert not is_nobody(name)


@pytest.mark.parametrize("name", ["Jan de Jonge", "Henry Le Jeune", "Ernst Jünger"])
def test_a_last_name_that_can_be_an_age_stays_as_it_is_written(name: str) -> None:
    """Names that are written the same become one artist without asking."""
    first = name.split()[0]
    assert written_out(name) != written_out(f"{first} the Younger")
    assert not tell_apart([name], [first])
