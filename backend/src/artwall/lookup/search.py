"""Searching one source, which manual lookup and the Curator both do."""

from __future__ import annotations

import asyncio
from collections.abc import Sequence
from dataclasses import dataclass, replace
from typing import Any

from artwall.artworks.search_text import name_key
from artwall.catalog.edit import MAX_LENGTHS
from artwall.lookup.cleveland import with_plain_artists
from artwall.lookup.client import SourceBusyError, SourceClient, SourceError
from artwall.lookup.courtesy import Courtesy
from artwall.lookup.found_text import (
    clean_line,
    clean_text,
    parse_year,
    shortened,
    web_address,
)
from artwall.lookup.mapping import scalar_text, texts_for, values_at
from artwall.lookup.pace import Priority
from artwall.lookup.source import (
    CLEVELAND_ID,
    THE_MET_ID,
    WIKIART_ID,
    WIKIDATA_ID,
    WIKIPEDIA_ID,
    Source,
)
from artwall.lookup.wikiart.client import WikiArtClient
from artwall.lookup.wikiart.search import search_wikiart, wikiart_details
from artwall.lookup.wikidata import search_wikidata
from artwall.lookup.wikipedia.search import search_wikipedia

MAX_RESULTS = 10
MAX_TAGS = 50


@dataclass(frozen=True)
class SourceResult:
    """What a source tells about an artwork that may be the right one."""

    title: str | None
    artist: str | None
    year: int | None
    style: str | None
    description: str | None
    tags: tuple[str, ...]
    picture: str | None
    """The address of a picture to recognize it by."""
    link: str | None
    """The page about it, for people."""
    names: tuple[str, ...] = ()
    """Its titles in every language, when the source tells them."""
    details_id: str | None = None
    """What to ask its other details by, when the search did not ask for them."""
    wikidata_id: str | None = None
    """The item of the work in Wikidata, when the source tells it."""
    picture_not_shared: bool = False
    """Whether the source keeps the picture to its own page, because of its rights."""


async def search(
    source: Source,
    words: str,
    courtesy: Courtesy,
    *,
    priority: Priority = Priority.BY_HAND,
    fresh: bool = False,
) -> list[SourceResult]:
    """Return up to ten results in the source's order, five of Wikidata
    and Wikipedia.

    Raises SourceError. Manual lookup searches by hand, and the Curator with its own
    priority.

    A source also answers with works that do not match, so none is a match by itself.
    What the source answered before is used again, unless the search is fresh.
    """
    if source.has_place_for_key and not source.key:
        raise SourceError("key", "The address has a place for an API key. Enter one.")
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
            works = await search_wikipedia(client.fetch, courtesy.wikidata, words)
            return [read_from_wikidata(source, work) for work in works]
        answer = await client.fetch(source.search_url(words), "search")
        results = listed_results(source, answer)
        if source.details_address:
            results = await results_with_details(source, client, results[:MAX_RESULTS])
    found = [read_result(source, result) for result in results[:MAX_RESULTS]]
    if found and not source.built_in and not any(one.title for one in found):
        raise SourceError(
            "mapping",
            "The fields did not work: no result has a title at "
            f"“{source.fields.title}”. {_names_in(results[0])}",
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
    names = tuple(filter(None, map(clean_line, result["names"])))
    return replace(read_result(source, result), names=names, wikidata_id=result["id"])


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
        where = f"at “{path}”" if path else "in the answer itself"
        raise SourceError(
            "results",
            f"The result list did not work: there is no list {where}. "
            f"{_names_in(answer)}",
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
        raise SourceError(
            "results",
            f"The result list did not work: the results at “{source.results_path}” "
            + (
                "have no ID for the details address."
                if source.details_address
                else "are not complete. If they are IDs, enter a details address."
            ),
        )
    return usable


def _id_of(result: object) -> str:
    return scalar_text(result.get("id") if isinstance(result, dict) else result)


def _names_in(value: object) -> str:
    """Help to find the right name, by telling those that are there."""
    names = [clean_line(name)[:40] for name in value] if isinstance(value, dict) else []
    return f"It has: {', '.join(names[:30])}." if names else ""


async def results_with_details(
    source: Source, client: SourceClient, results: list[object]
) -> list[object]:
    """Ask for each result, and leave out those that fail unless all of them do.

    They wait for their turns, as many at the same time as the source takes.
    """

    async def details(result: object) -> object:
        try:
            return await client.fetch(source.details_url(_id_of(result)), "details")
        except SourceError as error:
            return error

    answers = await asyncio.gather(*map(details, results))
    for answer in answers:
        # Fewer results without a word would look like all there is.
        if isinstance(answer, SourceBusyError):
            raise answer
    usable = [answer for answer in answers if isinstance(answer, dict)]
    if answers and not usable:
        for answer in answers:
            if isinstance(answer, SourceError):
                raise answer
        raise SourceError(
            "address", "The details address did not work: it does not lead to a result."
        )
    return usable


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
