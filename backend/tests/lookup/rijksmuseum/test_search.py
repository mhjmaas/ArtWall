"""Searching the Rijksmuseum, whose search takes the artist and the title apart."""

from __future__ import annotations

import asyncio
from collections.abc import Callable

import pytest

from artwall.lookup.asking.courtesy import Courtesy
from artwall.lookup.exceptions import SourceError
from artwall.lookup.results.result import SourceResult
from artwall.lookup.rijksmuseum.search import pairs_in
from artwall.lookup.search import search
from artwall.lookup.sources.source import Source
from support.fake_rijksmuseum import Rijksmuseum, Work

Search = Callable[[str], list[SourceResult]]
MILKMAID = Work("The Milkmaid", "Johannes Vermeer")


@pytest.fixture
def find(quick: Source, courtesy: Courtesy) -> Search:
    return lambda words: asyncio.run(search(quick, words, courtesy))


def titles(found: list[SourceResult]) -> list[str | None]:
    return [one.title for one in found]


@pytest.mark.parametrize(
    "words",
    [
        "The Milkmaid",
        "The Milkmaid Vermeer",
        "The Milkmaid Johannes Vermeer",
        "Johannes Vermeer, The Milkmaid",
        "Johannes Vermeer - Milkmaid",
        "Milkmaid by Vermeer",
        "Vermeer",
    ],
)
def test_words_find_the_title_the_artist_or_both(
    find: Search, museum: Rijksmuseum, words: str
) -> None:
    museum.works = {1: MILKMAID, 2: Work("The Threatened Swan", "Jan Asselijn")}
    assert titles(find(words)) == ["The Milkmaid"]


def test_a_print_with_all_words_in_its_title_does_not_hide_the_painting(
    find: Search, museum: Rijksmuseum
) -> None:
    museum.works = {
        1: Work("The Night Watch by Rembrandt", "Moses de Vries", "medal"),
        2: Work("The Night Watch", "Rembrandt van Rijn"),
    }
    found = find("Night Watch Rembrandt")
    assert titles(found) == ["The Night Watch", "The Night Watch by Rembrandt"]


def test_the_name_of_an_artist_gives_their_works_first(
    find: Search, museum: Rijksmuseum
) -> None:
    """And no title is looked for in the name."""
    museum.works = {1: Work("After Johannes Vermeer", "Franz", "photo"), 2: MILKMAID}
    assert titles(find("Johannes Vermeer")) == [
        "The Milkmaid",
        "After Johannes Vermeer",
    ]
    assert len(museum.searches) == 2


def test_paintings_come_first_when_there_are_many_works(
    find: Search, museum: Rijksmuseum
) -> None:
    museum.works = {
        number: Work(f"Self-portrait {number}", "Rembrandt", "print")
        for number in range(1, 30)
    }
    museum.works[30] = Work("Self-portrait 30", "Rembrandt")
    found = find("Rembrandt")
    assert len(found) == 10
    assert found[0].title == "Self-portrait 30"
    assert len(museum.details) == 10


def test_nothing_found_is_no_problem(find: Search, museum: Rijksmuseum) -> None:
    museum.works = {1: MILKMAID}
    assert find("one two three four five six seven") == []
    assert len(museum.searches) <= 10
    assert museum.details == []


def test_a_work_whose_details_fail_is_left_out(
    find: Search, museum: Rijksmuseum
) -> None:
    museum.works = {1: MILKMAID, 2: Work("The Love Letter", "Johannes Vermeer")}
    museum.broken = {1}
    assert titles(find("Vermeer")) == ["The Love Letter"]


def test_it_is_told_when_no_details_can_be_had(
    find: Search, museum: Rijksmuseum
) -> None:
    museum.works, museum.broken = {1: MILKMAID}, {1}
    with pytest.raises(SourceError):
        find("Vermeer")


def test_another_answer_than_expected_is_told_and_not_kept(
    find: Search, museum: Rijksmuseum
) -> None:
    museum.works = {1: MILKMAID}
    museum.answers_oddly = True
    with pytest.raises(SourceError, match="did not answer as expected") as told:
        find("Milkmaid")
    assert told.value.temporary
    museum.answers_oddly = False
    assert titles(find("Milkmaid")) == ["The Milkmaid"]


def test_small_words_and_numbers_are_no_artist_or_title() -> None:
    assert list(pairs_in("van Gogh")) == []
    assert list(pairs_in("Milkmaid")) == []
    assert list(pairs_in("")) == []
    assert ("van Gogh", "Self-portrait") in list(pairs_in("Self-portrait van Gogh"))
    assert ("1660", "Milkmaid") not in list(pairs_in("Milkmaid 1660"))
