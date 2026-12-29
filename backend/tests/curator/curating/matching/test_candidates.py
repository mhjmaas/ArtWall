"""What is kept of a result that the Curator considered, in the languages of its
source."""

from __future__ import annotations

from dataclasses import replace

from artwall.curator.curating.matching.results import candidate
from artwall.lookup.results.recent import RecentResults
from artwall.lookup.results.result import SourceResult
from artwall.lookup.sources.source import RIJKSMUSEUM, STARTING_SOURCES, Source

NIGHT_WATCH = SourceResult(
    title="The Night Watch",
    artist="Raphael",
    year=1642,
    style=None,
    description="A company goes out.",
    tags=(),
    picture=None,
    link="https://museum.example/1",
    titles={"en": "The Night Watch", "nl": "De Nachtwacht", "fr": "La Ronde de nuit"},
    descriptions={"en": "A company goes out."},
    artist_names={"en": "Raphael", "nl": "Rafaël"},
    artist_id="Q5597",
)


def test_it_keeps_the_languages_that_artwall_offers() -> None:
    [found] = RecentResults().found(RIJKSMUSEUM, [NIGHT_WATCH])
    kept = candidate(found)
    assert kept.titles == {"en": "The Night Watch", "nl": "De Nachtwacht"}
    # The source alone does not tell this language.
    assert kept.descriptions == {"en": "A company goes out."}
    assert kept.artist_names == {"en": "Raphael", "nl": "Rafaël"}
    assert kept.artist_id == "Q5597"


def test_it_keeps_no_text_twice_that_can_only_be_in_english() -> None:
    chicago: Source = STARTING_SOURCES[0]
    plain = replace(NIGHT_WATCH, titles={}, descriptions={}, artist_names={})
    [found] = RecentResults().found(chicago, [plain])
    kept = candidate(found)
    assert (kept.titles, kept.descriptions, kept.artist_names) == ({}, {}, {})
