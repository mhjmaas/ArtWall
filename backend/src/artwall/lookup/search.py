"""Searching one source, which manual lookup and the Curator both do."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace
from typing import Any

from artwall.artworks.search_text import name_key
from artwall.catalog.saving.edit import MAX_LENGTHS
from artwall.core.codes import told
from artwall.languages.offered import ENGLISH
from artwall.lookup.asking.client import SourceClient
from artwall.lookup.asking.courtesy import Courtesy
from artwall.lookup.asking.each import fetch_each
from artwall.lookup.asking.pace import Priority
from artwall.lookup.cleveland import with_plain_artists
from artwall.lookup.exceptions import SourceError
from artwall.lookup.results.found_text import (
    clean_line,
    clean_text,
    parse_year,
    shortened,
    web_address,
)
from artwall.lookup.results.result import NamedArtist, SourceResult
from artwall.lookup.rijksmuseum.search import search_rijksmuseum
from artwall.lookup.sources.mapping import scalar_text, texts_for, values_at
from artwall.lookup.sources.source import (
    CLEVELAND_ID,
    RIJKSMUSEUM_ID,
    THE_MET_ID,
    WIKIART_ID,
    WIKIDATA_ID,
    WIKIPEDIA_ID,
    Source,
)
from artwall.lookup.wikiart.client import WikiArtClient
from artwall.lookup.wikiart.search import search_wikiart, wikiart_details
from artwall.lookup.wikidata.search import search_wikidata
from artwall.lookup.wikipedia.search import search_wikipedia

MAX_RESULTS = 10
MAX_TAGS = 50


async def search(
    source: Source,
    words: str,
    courtesy: Courtesy,
    *,
    priority: Priority = Priority.BY_HAND,
    fresh: bool = False,
    language: str = ENGLISH,
) -> list[SourceResult]:
    """Return up to ten results in the source's order, five of Wikidata
    and Wikipedia.

    Raises SourceError. Manual lookup searches by hand, and the Curator with its own
    priority, and in the language in which it writes: of Wikipedia, that returns up to
    five in that language before the English ones.

    A source also answers with works that do not match, so none is a match by itself.
    What the source answered before is used again, unless the search is fresh.
    """
    if source.has_place_for_key and not source.key:
        raise SourceError(
            "key",
            told("key-place-empty"),
            "The address has a place for an API key. Enter one.",
        )
    results: Sequence[object]
    if source.id == WIKIART_ID:
        async with WikiArtClient(
            source, courtesy, priority=priority, fresh=fresh
        ) as client:
            results = await search_wikiart(client.fetch, courtesy.wikiart, words)
        return [read_from_wikiart(source, result) for result in results]
    async with SourceClient(source, courtesy, priority=priority, fresh=fresh) as client:
        if source.id == WIKIDATA_ID:
            works = await search_wikidata(client.fetch, courtesy.wikidata, words)
            return [read_from_wikidata(source, work) for work in works]
        if source.id == WIKIPEDIA_ID:
            works = await search_wikipedia(
                client.fetch, courtesy.wikidata, words, language
            )
            return [read_from_wikidata(source, work) for work in works]
        if source.id == RIJKSMUSEUM_ID:
            works = await search_rijksmuseum(client, courtesy.rijksmuseum, words)
            return [read_from_rijksmuseum(source, work) for work in works]
        answer = await client.fetch(source.search_url(words), "search")
        results = listed_results(source, answer)
        if source.details_address:
            results = await results_with_details(source, client, results[:MAX_RESULTS])
    found = [read_result(source, result) for result in results[:MAX_RESULTS]]
    if found and not source.built_in and not any(one.title for one in found):
        field, names = source.fields.title, _names_in(results[0])
        raise SourceError(
            "mapping",
            told("title-not-there", field=field, names=names),
            f"The fields did not work: no result has a title at “{field}”."
            f"{_it_has(names)}",
        )
    return found


async def with_details(
    source: Source,
    result: SourceResult,
    courtesy: Courtesy,
    *,
    priority: Priority = Priority.BY_HAND,
) -> SourceResult:
    """Return a result with the details that its search did not ask for. Raises
    SourceError."""
    if result.details_id is None:
        return result
    async with WikiArtClient(source, courtesy, priority=priority) as client:
        details = await wikiart_details(
            client.fetch, courtesy.wikiart, result.details_id
        )
    more = read_from_wikiart(source, details)
    return replace(
        result,
        style=more.style,
        description=more.description,
        tags=more.tags,
        link=more.link,
        details_id=None,
    )


def read_from_wikidata(source: Source, result: dict[str, Any]) -> SourceResult:
    """Read a work of Wikidata, which has its title in many languages, or the article
    of Wikipedia about it."""
    descriptions = result.get("descriptions", {})
    read = _with_languages(source, {**result, "descriptions": descriptions})
    return replace(read, wikidata_id=result["id"])


def read_from_rijksmuseum(source: Source, result: dict[str, Any]) -> SourceResult:
    """Read a work of the Rijksmuseum, which has its titles in English and Dutch."""
    return _with_languages(source, result)


def _with_languages(source: Source, result: dict[str, Any]) -> SourceResult:
    """Read a work of a source that marks the language of its texts."""
    names = tuple(filter(None, map(clean_line, result["names"])))
    # The artist of the result is the first who has a name.
    creators: list[NamedArtist] = result["artists"]
    artists = ((one["id"], _cleaned(one["names"], "artist")) for one in creators)
    artist_id, artist_names = next((one for one in artists if one[1]), (None, {}))
    return replace(
        read_result(source, result),
        names=names,
        titles=_cleaned(result["titles"], "title"),
        descriptions=_cleaned(result["descriptions"], "description"),
        artist_names=artist_names,
        artist_id=artist_id,
    )


def _cleaned(texts: Mapping[str, str], field: str) -> dict[str, str]:
    """Return texts by language as read_result makes them."""
    clean = clean_text if field == "description" else clean_line
    return {
        language: shortened(cleaned, MAX_LENGTHS[field])
        for language, text in texts.items()
        if (cleaned := clean(text))
    }


def read_from_wikiart(source: Source, result: dict[str, Any]) -> SourceResult:
    """Read a work of WikiArt, whose details may still have to be asked for."""
    return replace(read_result(source, result), details_id=result["details_id"])


def listed_results(source: Source, answer: object) -> list[object]:
    """Return the results, or their IDs when there is a details address."""
    path, _, inner = source.results_path.partition("[]")
    at_path = values_at(answer, path) if path else [answer]
    if at_path == [None]:
        return []  # How The Met says that it found nothing.
    if not at_path or not isinstance(at_path[0], list):
        names = _names_in(answer)
        where = f"at “{path}”" if path else "in the answer itself"
        raise SourceError(
            "results",
            told("results-not-there", path=path, names=names)
            if path
            else told("results-not-itself", names=names),
            f"The result list did not work: there is no list {where}.{_it_has(names)}",
        )
    results = [
        value
        for item in at_path[0]
        for value in (values_at(item, inner.lstrip(".")) if inner else [item])
    ]
    usable = [
        result
        for result in results
        if (_id_of(result) if source.details_address else isinstance(result, dict))
    ]
    if results and not usable:
        at = source.results_path
        said = f"The result list did not work: the results at “{at}”"
        if source.details_address:
            raise SourceError(
                "results",
                told("results-without-id", path=at),
                f"{said} have no ID for the details address.",
            )
        raise SourceError(
            "results",
            told("results-not-complete", path=at),
            f"{said} are not complete. If they are IDs, enter a details address.",
        )
    return usable


def _id_of(result: object) -> str:
    return scalar_text(result.get("id") if isinstance(result, dict) else result)


def _names_in(value: object) -> list[str]:
    """Help to find the right name, by telling those that are there."""
    if not isinstance(value, dict):
        return []
    return [clean_line(name)[:40] for name in value][:30]


def _it_has(names: list[str]) -> str:
    return f" It has: {', '.join(names)}." if names else ""


async def results_with_details(
    source: Source, client: SourceClient, results: list[object]
) -> list[object]:
    """Ask for each result, and leave out those that fail unless all of them do."""
    return await fetch_each(
        client, [source.details_url(_id_of(result)) for result in results]
    )


def read_result(source: Source, result: object) -> SourceResult:
    """Read a result by the mapping. What is missing or of no use stays empty."""
    fields = source.fields
    if source.id == CLEVELAND_ID:
        result = with_plain_artists(result)

    def line(mapping: str, limit: int) -> str | None:
        texts = (clean_line(text) for text in texts_for(result, mapping))
        return shortened(next(filter(None, texts), ""), limit) or None

    def address(mapping: str) -> str | None:
        texts = texts_for(result, mapping)
        return web_address(texts[0]) if texts else None

    years = map(parse_year, map(clean_line, texts_for(result, fields.year)))
    descriptions = map(clean_text, texts_for(result, fields.description))
    tags: dict[str, str] = {}
    for text in texts_for(result, fields.tags):
        tag = clean_line(text)
        if tag and len(tag) <= MAX_LENGTHS["tags"] and len(tags) < MAX_TAGS:
            tags.setdefault(name_key(tag), tag)
    picture = address(fields.picture)
    return SourceResult(
        title=line(fields.title, MAX_LENGTHS["title"]),
        artist=line(fields.artist, MAX_LENGTHS["artist"]),
        year=next(filter(None, years), None),
        style=line(fields.style, MAX_LENGTHS["style"]),
        description=shortened(
            next(filter(None, descriptions), ""), MAX_LENGTHS["description"]
        )
        or None,
        tags=tuple(tags.values()),
        picture=picture,
        link=address(fields.link),
        picture_not_shared=picture is None and _keeps_picture(source, result),
    )


def _keeps_picture(source: Source, result: object) -> bool:
    """Tell whether the source says that it may not share the picture of a work.

    The Met only gives the pictures of works in the public domain. Its page shows the
    others too, checked on 2026-12-23. https://metmuseum.github.io/
    """
    return (
        source.id == THE_MET_ID
        and isinstance(result, dict)
        and result.get("isPublicDomain") is False
    )
