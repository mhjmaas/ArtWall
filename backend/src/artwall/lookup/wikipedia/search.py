"""Searching Wikipedia for works of art by words, in three requests at most, and in four
for a language other than English.

1. The full-text search finds articles, with their introductions.
2. Wikidata has the facts of what they are about, and tells which are works of art.
   Most articles that a search finds are not: artists, towns, songs.
3. One more has the names of the artists and the other things those refer to.

The English Wikipedia is always searched, because it has the most articles about art.
That of the language that somebody writes in goes before it.
"""

from __future__ import annotations

import logging
from typing import Any
from urllib.parse import quote

from artwall.languages.offered import ENGLISH
from artwall.lookup.exceptions import SourceError
from artwall.lookup.sources.source import WikidataSites
from artwall.lookup.wikidata.asking import (
    Fetch,
    answered,
    api_address,
    unexpected,
    value_at,
)
from artwall.lookup.wikidata.search import MAX_WORKS, works_of

_log = logging.getLogger(__name__)

MAX_ARTICLES = 10
"""More than are returned, because many are not about a work of art."""


def site_of(sites: WikidataSites, language: str) -> str:
    """Return the address of the Wikipedia in a language."""
    return sites.wikipedia.replace("{language}", language)


def article_link(sites: WikidataSites, language: str, title: str) -> str:
    """Return the address of an article, for people."""
    return f"{site_of(sites, language)}/wiki/{quote(title.replace(' ', '_'), safe='')}"


async def search_wikipedia(
    fetch: Fetch, sites: WikidataSites, words: str, language: str = ENGLISH
) -> list[dict[str, Any]]:
    """Return up to five works of art with an article that has the words, in the
    order of Wikipedia, and before them as many with one in another language, if given.
    The facts are from Wikidata, and the description is the introduction of the article.
    When only the other language fails, the English ones are returned."""
    # By item. One with an article in both has the one in the language.
    articles: dict[str, tuple[str, dict[str, Any]]] = {}
    failed: SourceError | None = None
    for one in dict.fromkeys((language, ENGLISH)):
        try:
            found_in_one = await _articles_with(fetch, sites, words, one)
        except SourceError as error:
            if one == ENGLISH:
                raise
            _log.warning("The Wikipedia in %r could not be searched: %s", one, error)
            failed = error
            continue
        for item, page in found_in_one:
            articles.setdefault(item, (one, page))
    if failed and not articles:
        raise failed
    works = await works_of(fetch, sites, list(articles))
    found: dict[str, list[dict[str, Any]]] = {}
    for work in works:
        one, page = articles[work["id"]]
        link = article_link(sites, one, str(page.get("title")))
        read = {**work, **_introduction(page, one), "link": link}
        found.setdefault(one, []).append(read)
    return [work for in_one in found.values() for work in in_one[:MAX_WORKS]]


async def _articles_with(
    fetch: Fetch, sites: WikidataSites, words: str, language: str
) -> list[tuple[str, dict[str, Any]]]:
    """Return the articles in a language that have the words, each after the item in
    Wikidata that it is about."""
    found = await fetch(
        api_address(
            f"{site_of(sites, language)}/w/api.php",
            action="query",
            generator="search",
            gsrsearch=words,
            gsrnamespace=0,
            gsrlimit=MAX_ARTICLES,
            prop="extracts|pageprops",
            ppprop="wikibase_item",
            exintro=1,
            explaintext=1,
            exlimit=MAX_ARTICLES,
        ),
        "search",
        usable=answered,
    )
    if not answered(found):
        raise unexpected("Wikipedia")
    # The pages come in another order than that of the search.
    pages = sorted(pages_of(found), key=_place)
    items = ((value_at(one, "pageprops", "wikibase_item"), one) for one in pages)
    return [(item, page) for item, page in items if isinstance(item, str)]


def pages_of(answer: object) -> list[dict[str, Any]]:
    """Return the pages of an answer, which has none when nothing was found."""
    pages = value_at(answer, "query", "pages")
    if not isinstance(pages, list):
        return []
    return [page for page in pages if isinstance(page, dict)]


def _introduction(page: dict[str, Any], language: str) -> dict[str, Any]:
    text = page.get("extract")
    told = {language: text} if isinstance(text, str) else {}
    return {"description": text, "descriptions": told}


def _place(page: dict[str, Any]) -> int:
    index = page.get("index")
    return index if isinstance(index, int) else MAX_ARTICLES
