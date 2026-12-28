"""Listing the works of an artist in the museums that Artwall starts with."""

from __future__ import annotations

from dataclasses import replace

import pytest

from artwall.lookup.by_artist.listing import can_list
from artwall.lookup.sources.source import WIKIART, WIKIDATA, Source
from support.artist_requests import Ask
from support.fake_museums import (
    CHICAGO,
    CHICAGO_SEARCH,
    CLEVELAND,
    CLEVELAND_SEARCH,
    MET_WORK,
    THE_MET,
    Museums,
)

SISLEY, MONET = "Alfred Sisley", "Claude Monet"
every_museum = pytest.mark.parametrize(
    "museum", [CHICAGO, THE_MET, CLEVELAND], ids=lambda museum: museum.id
)


def test_chicago_lists_every_page_of_the_artist(ask: Ask, museums: Museums) -> None:
    museums.works = {n: (f"Snow {n}", SISLEY) for n in range(1, 151)}
    museums.works[500] = ("Water Lilies", MONET)

    found = ask(museums.moved_here(CHICAGO), "alfred sisley")

    assert (found.total, found.complete) == (150, True)
    assert len({one.title for one in found.results}) == 150
    assert found.results[0].link == "https://www.artic.edu/artworks/1"
    asked = museums.asked_for(CHICAGO_SEARCH)
    assert [one["query"]["page"] for one in asked] == ["1", "2"]
    assert "image_id" in asked[0]["query"]["fields"]


def test_cleveland_lists_every_page_of_the_artist(ask: Ask, museums: Museums) -> None:
    museums.works = {n: (f"Snow {n}", SISLEY) for n in range(1, 151)}
    museums.works[500] = ("Water Lilies", MONET)

    found = ask(museums.moved_here(CLEVELAND), "alfred sisley")

    assert (found.total, found.complete) == (150, True)
    assert len({one.title for one in found.results}) == 150
    first = found.results[0]
    assert (first.artist, first.year) == (SISLEY, 1874)
    assert first.link == "https://clevelandart.org/art/1"
    asked = [one["query"] for one in museums.asked_for(CLEVELAND_SEARCH)]
    assert [one["skip"] for one in asked] == ["0", "100"]
    assert all("q" not in one and "creators" in one["fields"] for one in asked)


def test_the_met_lists_the_works_of_the_artist(ask: Ask, museums: Museums) -> None:
    museums.works = {n: (f"Snow {n}", SISLEY) for n in range(1, 13)}

    found = ask(museums.moved_here(THE_MET), SISLEY)

    assert (found.total, found.complete) == (12, True)
    assert found.results[0].title == "Snow 1"


@every_museum
def test_works_by_someone_else_are_left_out(
    ask: Ask, museums: Museums, museum: Source
) -> None:
    museums.works = {
        1: ("Snow", SISLEY),
        2: ("Copy of Snow", f"After {SISLEY}"),
    }

    found = ask(museums.moved_here(museum), SISLEY)

    assert [one.title for one in found.results] == ["Snow"]
    assert (found.total, found.complete) == (1, True)


@every_museum
def test_an_unknown_artist_has_no_works(
    ask: Ask, museums: Museums, museum: Source
) -> None:
    found = ask(museums.moved_here(museum), "Nobody")

    assert (found.results, found.total, found.complete) == ((), 0, True)


def test_many_works_by_others_are_no_works_by_the_artist(
    ask: Ask, museums: Museums
) -> None:
    museums.works = {n: (f"Copy {n}", f"After {SISLEY}") for n in range(1, 131)}

    found = ask(museums.moved_here(THE_MET), SISLEY)

    assert (found.results, found.total, found.complete) == ((), 0, True)


def test_the_met_is_asked_for_a_hundred_works_at_most(
    ask: Ask, museums: Museums
) -> None:
    """Each takes a request of its own."""
    museums.works = {n: (f"Snow {n}", SISLEY) for n in range(1, 131)}

    found = ask(museums.moved_here(THE_MET), SISLEY)

    assert (len(found.results), found.total, found.complete) == (100, 130, False)
    assert len(museums.asked_for(MET_WORK)) == 100


def test_a_work_that_cannot_be_read_makes_the_list_not_complete(
    ask: Ask, museums: Museums
) -> None:
    museums.works = {n: (f"Snow {n}", SISLEY) for n in range(1, 4)}
    museums.broken = {2}

    found = ask(museums.moved_here(THE_MET), SISLEY)

    assert (len(found.results), found.total, found.complete) == (2, 3, False)


def test_a_list_is_used_again_after_a_restart(ask: Ask, museums: Museums) -> None:
    museums.works = {1: ("Snow", SISLEY)}
    first = ask(museums.moved_here(THE_MET), SISLEY)
    asked = len(museums.requests)

    assert ask(museums.moved_here(THE_MET), SISLEY) == first
    assert len(museums.requests) == asked


def test_only_sources_that_artwall_knows_can_list() -> None:
    assert all(map(can_list, (WIKIDATA, WIKIART, CHICAGO, THE_MET, CLEVELAND)))
    own = replace(CHICAGO, id="another-museum")
    assert not can_list(own)
    # The user can give a source of the start another address.
    changed = replace(CHICAGO, search_address="https://other.example/find?q={query}")
    assert not can_list(changed)
