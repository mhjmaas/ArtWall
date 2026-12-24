"""Finding the artists whose names are like another one."""

from __future__ import annotations

import pytest

from artwall.artworks.alike_artists import MOST_ALIKE, AlikeArtists


@pytest.mark.parametrize(
    ("one", "other"),
    [
        ("Jan Asselijn", "Jan Asselyn"),
        ("Jan Asselijn", "Asselyn, Jan"),
        ("Jan Asselijn", "Jan ASSELIJN"),
        ("Aelbert Cuyp", "Aelbert Cuijp"),
        ("Aelbert Cuyp", "Albert Cuyp"),
        ("Jan Wijnants", "Jan Wynants"),
        ("Jacob van Ruisdael", "Jacob van Ruysdael"),
        ("Meindert Hobbema", "Meyndert Hobbema"),
        ("Wassily Kandinsky", "Vasily Kandinsky"),
        ("Pieter Bruegel", "Pieter Brueghel the Younger"),
        ("Pieter de Hooch", "Pieter de Hoogh"),
        ("Ivan Aivazovsky", "Ivan Ajvazovskij"),
        ("Kazimir Malevich", "Kasimir Malewitsch"),
        ("Gerard ter Borch", "Gerard Terborch"),
        ("Albrecht Dürer", "Albrecht Duerer"),
        ("Claude Monet", "C. Monet"),
        ("Rembrandt", "Rembrandt van Rijn"),
        ("Edgar Degas", "Hilaire Germain Edgar Degas"),
    ],
)
def test_other_spellings_find_each_other(one: str, other: str) -> None:
    assert AlikeArtists([other]).like(one) == [other]
    assert AlikeArtists([one]).like(other) == [one]


@pytest.mark.parametrize(
    ("one", "other"),
    [
        ("Claude Monet", "Edouard Manet"),
        ("Jacob van Ruisdael", "Salomon van Ruysdael"),
        ("Jan van de Velde", "Willem van de Velde"),
        ("Camille Pissarro", "Lucien Pissarro"),
        ("Carel Fabritius", "Barent Fabritius"),
        ("Orazio Gentileschi", "Artemisia Gentileschi"),
        ("Jan Brueghel", "Pieter Brueghel"),
        ("Pieter Bruegel the Elder", "Pieter Brueghel the Younger"),
        ("Rembrandt van Rijn", "After Rembrandt van Rijn"),
        ("Utagawa Hiroshige II", "Utagawa Hiroshige III"),
        ("Paul Klee", "Paul Nash"),
        ("Unknown", "Unknown artist"),
    ],
)
def test_other_artists_do_not(one: str, other: str) -> None:
    assert AlikeArtists([other]).like(one) == []
    assert AlikeArtists([one]).like(other) == []


def test_the_most_alike_come_first_and_only_a_few() -> None:
    names = [f"Jan Asselijn{letter}" for letter in "abcdefgh"]

    found = AlikeArtists([*names, "Jan Asselyn", "Jan Asselijn"]).like("Jan Asselijn")

    assert found[0] == "Jan Asselijn"
    assert len(found) == MOST_ALIKE


def test_equally_alike_ones_keep_their_order() -> None:
    assert AlikeArtists(["Jan Steenb", "Jan Steena"]).like("Jan Steen") == [
        "Jan Steenb",
        "Jan Steena",
    ]


@pytest.mark.parametrize(
    "typed",
    ["Assely", "asselyn", "jan assely", "assely jan", "Jan Asselyn", "Asselyn, J"],
)
def test_a_name_is_found_while_it_is_typed(typed: str) -> None:
    artists = AlikeArtists(["Claude Monet", "Jan Steen", "Jan Asselijn"])

    assert artists.like_typed(typed) == ["Jan Asselijn"]


@pytest.mark.parametrize("typed", ["Asselij", "jan a", "JAN", "", " ", "?", "x"])
def test_a_name_that_has_the_typed_words_is_left_to_the_search(typed: str) -> None:
    assert AlikeArtists(["Jan Asselijn"]).like_typed(typed) == []
