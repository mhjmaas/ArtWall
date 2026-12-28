"""Reading the works of the Rijksmuseum, whose answers have texts in two languages."""

from __future__ import annotations

import asyncio
from typing import Any

import pytest

from artwall.lookup.asking.courtesy import Courtesy
from artwall.lookup.results.result import SourceResult
from artwall.lookup.rijksmuseum.works import read_work
from artwall.lookup.search import search
from artwall.lookup.sources.source import Source
from support.fake_rijksmuseum import Rijksmuseum, Work, concept, person, text


def read(**work: Any) -> dict[str, Any]:
    return read_work({"aggregatedCHO": work})


def test_a_work_has_everything_that_the_museum_tells(
    quick: Source, courtesy: Courtesy, museum: Rijksmuseum
) -> None:
    more = {
        "title": {"nl": "Het melkmeisje", "en": "The Milkmaid"},
        "alternative": {"nl": ["De keukenmeid", "De melkmeid"]},
        "created": [text("en", "c. 1660"), text("nl", "ca. 1660")],
        "description": {"en": "A maidservant pours milk.", "nl": "Een meisje."},
        "subject": [concept("en", "bread, loaf"), person("Tanneke Everpoel")],
    }
    museum.works = {1: Work("The Milkmaid", "Johannes Vermeer", more=more)}
    [found] = asyncio.run(search(quick, "Milkmaid", courtesy))
    assert found == SourceResult(
        title="The Milkmaid",
        artist="Johannes Vermeer",
        year=1660,
        style=None,
        description="A maidservant pours milk.",
        tags=("bread", "Tanneke Everpoel"),
        picture="https://iiif.example/1/full/!843,843/0/a.jpg",
        link="https://www.rijksmuseum.nl/en/collection/object/1",
        names=("Het melkmeisje", "The Milkmaid", "De keukenmeid", "De melkmeid"),
        titles={"en": "The Milkmaid", "nl": "Het melkmeisje"},
        descriptions={"en": "A maidservant pours milk.", "nl": "Een meisje."},
        artist_names={"en": "Johannes Vermeer", "nl": "Johannes Vermeer"},
    )


def test_dutch_is_better_than_nothing() -> None:
    work = read(title={"nl": "Bloemen"}, description={"nl": "Een boeket."})
    assert (work["title"], work["description"]) == ("Bloemen", "Een boeket.")


def test_texts_and_names_have_the_language_that_the_museum_marks() -> None:
    """The first one of each, and a number after a name is left out in both."""
    artist = {
        **person(""),
        "http://www.w3.org/2004/02/skos/core#prefLabel": [
            text("nl", "Rembrandt van Rijn (I)"),
            text("en", "Rembrandt (I)"),
        ],
    }
    work = read(
        title=[text("nl", "Bloemen"), text("nl", "Een vaas"), "Flowers"],
        creator=[person("anonymous"), artist],
    )
    assert work["titles"] == {"und": "Flowers", "nl": "Bloemen"}
    [told] = work["artists"]
    assert told["names"] == {"en": "Rembrandt", "nl": "Rembrandt van Rijn"}


@pytest.mark.parametrize(
    ("name", "artist"),
    [
        ("Utagawa Hiroshige (I)", ["Utagawa Hiroshige"]),
        ("Utagawa Hiroshige (II)", ["Utagawa Hiroshige (II)"]),
        ("anonymous", []),
        ("Anoniem", []),
        ("onbekende kunstenaar", []),
    ],
)
def test_an_artist_is_only_a_name(name: str, artist: list[str]) -> None:
    assert read(creator=[person(name)])["artist"] == artist


@pytest.mark.parametrize(
    ("created", "year"),
    [
        ("1642", "1642"),
        ("c. 1829 - c. 1833", "c. 1829 - c. 1833"),
        ("1860 - 1912", ""),
    ],
)
def test_a_long_time_is_no_year(created: str, year: str) -> None:
    assert read(created=[text("en", created)])["year"] == year


@pytest.mark.parametrize(
    ("subject", "tags"),
    [
        ("dog", ["dog"]),
        ("head-gear: turban", ["turban"]),
        ("maid ~ house personnel", ["maid"]),
        ("weapons (+ war)", ["weapons"]),
        ("historical persons", []),
        ("historical persons - BB - woman", []),
        ("warfare; military affairs", []),
        ("farm or solitary house in landscape", []),
    ],
)
def test_only_short_subjects_are_tags(subject: str, tags: list[str]) -> None:
    assert read(subject=concept("en", subject))["tags"] == tags
    assert read(subject=[concept("nl", subject)])["tags"] == []


@pytest.mark.parametrize(
    "answer",
    [
        {},
        {"aggregatedCHO": None, "isShownBy": 3},
        {
            "aggregatedCHO": {
                "title": {"en": 5, "nl": None},
                "creator": ["https://id.rijksmuseum.nl/1", 7, {}],
                "created": {"@value": 1642},
                "subject": "dog",
            }
        },
    ],
)
def test_what_is_not_as_expected_is_left_out(answer: dict[str, Any]) -> None:
    assert not any(read_work(answer).values())
