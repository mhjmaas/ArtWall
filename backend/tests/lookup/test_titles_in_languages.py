"""The titles of a work and the names of its artist, in the languages of a source."""

from __future__ import annotations

import asyncio
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from artwall.languages.offered import NOT_KNOWN
from artwall.lookup.asking.courtesy import Courtesy
from artwall.lookup.results.in_languages import artist_told, titles_to_keep
from artwall.lookup.results.recent import FoundResult, RecentResults
from artwall.lookup.search import search
from artwall.lookup.sources.source import WIKIDATA, WIKIPEDIA, Source, WikidataSites
from support.fake_wikidata import (
    Wikidata,
    in_wikipedia,
    item_id,
    name,
    open_wikidata,
    wikipedia_at,
    work,
)


@pytest.fixture
def wikidata() -> Iterator[Wikidata]:
    with open_wikidata() as wikidata:
        wikidata.items = {}
        yield wikidata


@pytest.fixture
def courtesy(tmp_path: Path, wikidata: Wikidata) -> Courtesy:
    base = wikidata.base
    return Courtesy(tmp_path, WikidataSites(base, base, wikipedia_at(base)))


def found(courtesy: Courtesy, source: Source = WIKIDATA) -> FoundResult:
    """Return the one work that a source has, as Artwall remembers it."""
    [result] = asyncio.run(search(source, "painting", courtesy))
    recent = RecentResults()
    [reference] = recent.remember(source, [result])
    remembered = recent.get(reference)
    assert remembered is not None
    return remembered


def painted(labels: dict[str, str], **articles: str) -> dict[str, Any]:
    item = work(labels, description="painting", P170=[item_id("Q5")])
    return in_wikipedia(item, **articles)


@pytest.mark.parametrize(
    ("labels", "articles", "kept"),
    [
        # The article goes before the label, without what tells it from others.
        (
            {"en": "The Slave Ship", "nl": "The Slave Ship"},
            {"en": "The Slave Ship", "nl": "Het slavenschip (Turner)"},
            {"en": "The Slave Ship", "nl": "Het slavenschip"},
        ),
        (
            {"en": "The Milkmaid", "nl": "Het melkmeisje"},
            {},
            {"en": "The Milkmaid", "nl": "Het melkmeisje"},
        ),
        # The same in another language, also in one that Artwall does not speak.
        ({"en": "Guernica", "nl": "Guernica"}, {}, {"en": "Guernica"}),
        (
            {"en": "The Blue Rider", "de": "Der Reiter", "nl": "Der Reiter"},
            {},
            {"en": "The Blue Rider"},
        ),
        ({"en": "Flora", "es": "La flora"}, {"nl": "Flora (Titiaan)"}, {"en": "Flora"}),
        # Small languages take over the title of a larger one.
        (
            {"en": "The Night Watch", "io": "De Nachtwacht", "nl": "De Nachtwacht"},
            {},
            {"en": "The Night Watch", "nl": "De Nachtwacht"},
        ),
        # Belgian Dutch is no other language.
        (
            {"en": "Snow", "nl-be": "Sneeuw", "nl": "Sneeuw"},
            {},
            {"en": "Snow", "nl": "Sneeuw"},
        ),
        # A title for all languages.
        ({"mul": "Guernica", "nl": "Guernica"}, {}, {NOT_KNOWN: "Guernica"}),
        ({"mul": "Guernica", "en": "Guernica"}, {}, {"en": "Guernica"}),
        # Otherwise the Dutch one would show in English, in its place.
        (
            {"mul": "The Starry Night", "nl": "De sterrennacht"},
            {},
            {"en": "The Starry Night", "nl": "De sterrennacht"},
        ),
        # Without either, the first that there is.
        ({"nl": "Bloemen"}, {}, {"nl": "Bloemen"}),
        ({"de": "Die gelbe Kuh"}, {}, {"de": "Die gelbe Kuh"}),
        ({"de": "Kuh", "nl": "Kuh"}, {}, {"de": "Kuh"}),
        (
            {"de": "Die Kuh", "nl": "De koe"},
            {},
            {"de": "Die Kuh", "nl": "De koe"},
        ),
        # It keeps the words that somebody with English always saw.
        ({"nl": "Bloemen"}, {"nl": "Vaas met bloemen"}, {"nl": "Bloemen"}),
        ({"en": "The Bedroom"}, {"en": "Bedroom in Arles"}, {"en": "The Bedroom"}),
    ],
)
def test_which_titles_a_match_gives(
    courtesy: Courtesy,
    wikidata: Wikidata,
    labels: dict[str, str],
    articles: dict[str, str],
    kept: dict[str, str],
) -> None:
    wikidata.items["Q1"] = painted(labels, **articles)

    match = found(courtesy)

    assert titles_to_keep(match) == kept
    assert match.result.title in kept.values()


@pytest.mark.parametrize(
    ("labels", "articles", "names"),
    [
        (
            {"en": "Hieronymus Bosch", "nl": "Jheronimus Bosch"},
            {},
            {"en": "Hieronymus Bosch", "nl": "Jheronimus Bosch"},
        ),
        # The article has the name that people use.
        (
            {"en": "Aelbert Cuyp", "nl": "Albert Cuyp"},
            {"nl": "Aelbert Cuyp (schilder)"},
            {"en": "Aelbert Cuyp", "nl": "Aelbert Cuyp"},
        ),
        # That for all languages counts where there is no other.
        ({"mul": "Paul Klee"}, {}, {"en": "Paul Klee", "nl": "Paul Klee"}),
        (
            {"mul": "Rafael", "en": "Raphael"},
            {},
            {"en": "Raphael", "nl": "Rafael"},
        ),
        ({"en": "Paul Klee"}, {}, {"en": "Paul Klee"}),
        ({"ja": "北斎", "nl": "Hokusai"}, {}, {"ja": "北斎", "nl": "Hokusai"}),
    ],
)
def test_the_names_and_the_id_of_the_artist(
    courtesy: Courtesy,
    wikidata: Wikidata,
    labels: dict[str, str],
    articles: dict[str, str],
    names: dict[str, str],
) -> None:
    wikidata.items["Q1"] = painted({"en": "Snow"})
    wikidata.items["Q5"] = in_wikipedia(name("", **labels), **articles)
    if "en" not in labels:
        del wikidata.items["Q5"]["labels"]["en"]

    match = found(courtesy)
    told = artist_told(match, is_certain=True)

    assert told is not None
    assert (told.names, told.wikidata_id) == (names, "Q5")
    assert match.result.artist in names.values()


def test_an_artist_without_a_name_does_not_lend_its_id_to_the_next(
    courtesy: Courtesy, wikidata: Wikidata
) -> None:
    both = work(
        {"en": "Snow"}, description="painting", P170=[item_id("Q8"), item_id("Q5")]
    )
    wikidata.items.update(Q1=both, Q8=name(" "), Q5=name("Paul Klee"))

    told = artist_told(found(courtesy), is_certain=True)

    assert told is not None
    assert (told.names, told.wikidata_id) == ({"en": "Paul Klee"}, "Q5")


def test_a_result_of_wikipedia_has_them_too_and_its_text_in_english(
    courtesy: Courtesy, wikidata: Wikidata
) -> None:
    wikidata.items["Q1"] = painted(
        {"en": "The Night Watch", "nl": "De Nachtwacht"}, en="Night Watch"
    )
    wikidata.items["Q5"] = name("Rembrandt", nl="Rembrandt van Rijn")
    wikidata.articles["en"] = {"Night Watch": ("Q1", "A painting of a company.")}

    match = found(courtesy, WIKIPEDIA)
    told = artist_told(match, is_certain=True)

    assert titles_to_keep(match) == {"en": "The Night Watch", "nl": "De Nachtwacht"}
    assert match.result.descriptions == {"en": "A painting of a company."}
    assert told is not None
    assert told.names == {"en": "Rembrandt", "nl": "Rembrandt van Rijn"}
    assert told.wikidata_id == "Q5"


def test_the_languages_take_no_more_requests(
    courtesy: Courtesy, wikidata: Wikidata
) -> None:
    """Only the articles in the languages that Artwall offers are asked for."""
    wikidata.items["Q1"] = painted({"en": "Snow"}, nl="Sneeuw", de="Schnee")
    wikidata.items["Q5"] = name("Paul Klee")

    found(courtesy)

    assert wikidata.actions == ["query", "wbgetentities", "wbgetentities"]
    details, names = (one["query"] for one in wikidata.requests[1:])
    assert details["props"] == ["labels|claims|sitelinks"]
    assert names["props"] == ["labels|sitelinks"]
    assert details["sitefilter"] == names["sitefilter"] == ["nlwiki"]
