"""Listing the works of an artist in the Rijksmuseum."""

from __future__ import annotations

import asyncio

from artwall.lookup.asking.courtesy import Courtesy
from artwall.lookup.by_artist.listing import ArtistWorks, can_list, works_by
from artwall.lookup.sources.source import Source
from support.fake_rijksmuseum import Rijksmuseum, Work


def listed(source: Source, artist: str, courtesy: Courtesy) -> ArtistWorks:
    return asyncio.run(works_by(source, artist, courtesy))


def test_only_works_of_the_artist_are_listed(
    quick: Source, courtesy: Courtesy, museum: Rijksmuseum
) -> None:
    museum.works = {
        1: Work("The Milkmaid", "Johannes Vermeer"),
        2: Work("Landscape", "Johannes Vermeer van Haarlem"),
    }
    assert can_list(quick)
    found = listed(quick, "johannes vermeer", courtesy)
    assert [one.title for one in found.results] == ["The Milkmaid"]
    assert (found.total, found.complete) == (1, True)
    assert listed(quick, "Vermeer", courtesy).results == ()
    assert listed(quick, "Nobody", courtesy).complete


def test_an_artist_is_known_by_other_names(
    quick: Source, courtesy: Courtesy, museum: Rijksmuseum
) -> None:
    museum.works = {
        1: Work("Rain", "Utagawa Hiroshige (I)", aliases=("Hiroshige", "Ando"))
    }
    [found] = listed(quick, "Hiroshige", courtesy).results
    assert found.artist == "Utagawa Hiroshige"


def test_of_many_works_a_hundred_are_listed_with_the_paintings_first(
    quick: Source, courtesy: Courtesy, museum: Rijksmuseum
) -> None:
    museum.works = {
        number: Work(f"Print {number}", "Rembrandt", "print")
        for number in range(1, 150)
    }
    museum.works[150] = Work("The Night Watch", "Rembrandt")
    found = listed(quick, "Rembrandt", courtesy)
    assert found.results[0].title == "The Night Watch"
    assert len(found.results) == len(museum.details) == 100
    assert (found.total, found.complete) == (150, False)
