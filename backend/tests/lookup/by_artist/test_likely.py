"""Which works of an artist are compared first."""

from __future__ import annotations

from dataclasses import replace

from artwall.lookup.by_artist.likely import likely_first
from artwall.lookup.results.result import SourceResult
from artwall.lookup.sources.source import WIKIDATA

NOTHING = SourceResult(
    title=None,
    artist="Claude Monet",
    year=None,
    style=None,
    description=None,
    tags=(),
    picture=None,
    link=None,
)


def order(
    works: list[SourceResult], *titles: str, year: int | None = None
) -> list[str | None]:
    found = likely_first(
        [(WIKIDATA, one) for one in works], titles, "Claude Monet", year
    )
    return [result.title for _, result in found]


def titled(title: str, year: int | None = None, *names: str) -> SourceResult:
    return replace(NOTHING, title=title, year=year, names=names)


def test_titles_with_the_words_of_the_file_come_first() -> None:
    works = [titled("Haystacks"), titled("Cliffs"), titled("The Cliffs at Étretat")]

    assert order(works, "The cliffs at Etretat") == [
        "The Cliffs at Étretat",
        "Cliffs",
        "Haystacks",
    ]


def test_a_title_in_another_language_counts() -> None:
    works = [titled("Haystacks"), titled("Poplars", None, "Les Peupliers")]

    assert order(works, "Peupliers") == ["Poplars", "Haystacks"]


def test_the_year_decides_between_equal_titles() -> None:
    works = [titled("Water Lilies", 1906), titled("Water Lilies II", 1915)]

    assert order(works, "Water lilies", year=1915)[0] == "Water Lilies II"
    assert order(works, "Water lilies") == ["Water Lilies", "Water Lilies II"]


def test_the_name_of_the_artist_tells_nothing_and_the_rest_keeps_its_order() -> None:
    works = [titled("Haystacks"), titled(""), titled("Portrait of Claude Monet")]

    assert order(works, "Claude Monet - IMG 0012") == [one.title for one in works]
